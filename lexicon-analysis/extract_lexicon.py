#!/usr/bin/env python3
"""Decode and extract GeneralTrie dictionaries from Doubao IME OimeEngineResources.bundle.

Mirrors model-analysis/extract_model.py:
- Restores obfuscated 12-hex filenames to logical names via verify_lexicon.FILENAME_MAP.
- Decodes DecryptChar16-obfuscated payloads (sys_big_dict.dat, field.dat, extension.dat),
  char-ID-indexed sys.dat, and key-indexed plaintext GeneralTrie dicts into UTF-8 files
  under .local-data/extracted-lexicon/ (ignored by Git).
- Supports --verify-only to compare decoded outputs against an existing extraction directory
  without writing to disk.

Uses Python standard library only.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import struct
import sys

from verify_lexicon import (
    DEFAULT_BUNDLE_DIR,
    FILENAME_MAP,
    GENERAL_TRIE_TYPE_META,
    decrypt_u16_str,
    format_path,
    hash_bytes,
    iter_trie_value_slices,
    parse_general_trie_header,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = REPO_ROOT / ".local-data" / "extracted-lexicon"

# Supported GeneralTrie decoders: type_id -> (output filename, decoder function)
# Decoder takes (raw_bytes, header) and yields UTF-8 text lines (without trailing '\n').
def _iter_trie_keys(data: bytes, hdr: dict[str, int | str], key_mode: str):
    tnodes = int(hdr["trie_nodes"])
    toff = int(hdr["trie_offset"])
    nw = int(hdr["node_width"])
    vsz = int(hdr["value_bytes"])
    voff = int(hdr["value_offset"])
    val_sec = memoryview(data)[voff : voff + vsz]
    struct_fmt = "<BII" if nw == 9 else ("<HII" if nw == 10 else "<IIII")
    unpack = struct.Struct(struct_fmt).unpack_from

    if tnodes == 0:
        return
    stack: list[tuple[int, list[int]]] = [(0, [])]
    while stack:
        idx, prefix = stack.pop()
        rec = unpack(data, toff + idx * nw)
        key_unit = rec[0]
        c0 = rec[-2]
        v0 = rec[-1]
        if idx + 1 < tnodes:
            rec_next = unpack(data, toff + (idx + 1) * nw)
            c1 = rec_next[-2]
            v1 = rec_next[-1]
        else:
            c1 = tnodes
            v1 = vsz
        if c1 < c0 or v1 < v0 or v1 > vsz:
            raise ValueError(f"Non-monotonic or out-of-range trie node at index {idx}")
        cur = prefix if idx == 0 else prefix + [key_unit]
        if v1 > v0:
            if key_mode == "ascii":
                key_str = bytes(cur).decode("ascii")
            elif key_mode == "utf8":
                key_str = bytes(cur).decode("utf-8", errors="replace")
            elif key_mode == "raw_utf16le":
                key_str = bytes(cur).decode("utf-16le", errors="replace")
            elif key_mode == "codepoint":
                key_str = "".join(chr(cp) for cp in cur)
            elif key_mode == "syllables":
                key_str = ",".join(str(cp) for cp in cur)
            else:
                raise ValueError(f"Unknown key_mode: {key_mode}")
            yield key_str, val_sec[v0:v1]
        end_c = min(c1, tnodes)
        start_c = min(c0, tnodes)
        for ch_idx in range(end_c - 1, start_c - 1, -1):
            stack.append((ch_idx, cur))


def _decode_obfuscated_word_dict(data: bytes, hdr: dict[str, int | str], has_flag: bool):
    hdr_unpack = struct.Struct("<HHH" if has_flag else "<HH").unpack_from
    u16_one = struct.Struct("<H").unpack_from
    hdr_len = 6 if has_flag else 4
    for sl in iter_trie_value_slices(data, hdr):
        pos = 0
        end = len(sl)
        while pos < end:
            parsed = hdr_unpack(sl, pos)
            if has_flag:
                freq, flag, slen = parsed
            else:
                freq, slen = parsed
                flag = None
            pos += hdr_len
            syls = struct.unpack_from(f"<{slen // 2}H", sl, pos)
            pos += slen
            (wlen,) = u16_one(sl, pos)
            pos += 2
            word = decrypt_u16_str(bytes(sl[pos : pos + wlen]))
            pos += wlen
            syl_str = ",".join(str(s) for s in syls)
            if has_flag:
                yield f"{word}\t{freq}\t{flag}\t{syl_str}"
            else:
                yield f"{word}\t{freq}\t{syl_str}"


def _decode_sys_dict(data: bytes, hdr: dict[str, int | str]):
    eoff = int(hdr["extend_offset"])
    c2id_count, c2id_off = struct.unpack_from("<II", data, eoff + 48)
    c2id = struct.unpack_from(f"<{c2id_count}I", data, eoff + c2id_off)
    hdr_unpack = struct.Struct("<HIH").unpack_from
    for sl in iter_trie_value_slices(data, hdr):
        pos = 0
        end = len(sl)
        while pos < end:
            freq, meta_u32, slen = hdr_unpack(sl, pos)
            pos += 8
            ids = struct.unpack_from(f"<{slen // 2}H", sl, pos)
            pos += slen
            word = "".join(chr(c2id[i] & 0xFFFF) for i in ids)
            syls = ",".join(str(c2id[i] >> 16) for i in ids)
            yield f"{word}\t{freq}\t0x{meta_u32:08x}\t{syls}"


def _decode_keys_only(data: bytes, hdr: dict[str, int | str], key_mode: str):
    for key_str, _ in _iter_trie_keys(data, hdr, key_mode):
        yield key_str


def _decode_asr_char_error(data: bytes, hdr: dict[str, int | str]):
    u16_one = struct.Struct("<H").unpack_from
    for key_str, sl in _iter_trie_keys(data, hdr, "codepoint"):
        pos = 0
        end = len(sl)
        while pos < end:
            (wlen,) = u16_one(sl, pos)
            pos += 2
            if wlen % 2 or pos + wlen + 2 > end:
                raise ValueError(f"Malformed asr_char_error_dict value for key {key_str!r}")
            repl = bytes(sl[pos : pos + wlen]).decode("utf-16le")
            pos += wlen
            (score,) = u16_one(sl, pos)
            pos += 2
            yield f"{key_str}\t{repl}\t{score}"


def _decode_incorrect_syllable(data: bytes, hdr: dict[str, int | str]):
    u16_two = struct.Struct("<HH").unpack_from
    u16_one = struct.Struct("<H").unpack_from
    for key_str, sl in _iter_trie_keys(data, hdr, "syllables"):
        pos = 0
        end = len(sl)
        while pos < end:
            freq, wlen = u16_two(sl, pos)
            pos += 4
            if wlen % 2 or pos + wlen + 2 > end:
                raise ValueError(f"Malformed incorrect_syllable value for key {key_str!r}")
            word = bytes(sl[pos : pos + wlen]).decode("utf-16le")
            pos += wlen
            (slen,) = u16_one(sl, pos)
            pos += 2
            if slen % 2 or pos + slen > end:
                raise ValueError(f"Malformed incorrect_syllable syllable bytes for key {key_str!r}")
            syls = struct.unpack_from(f"<{slen // 2}H", sl, pos)
            pos += slen
            yield f"{key_str}\t{word}\t{freq}\t{','.join(str(s) for s in syls)}"


DecoderFn = Callable[[bytes, dict[str, int | str]], object]

DECODERS: dict[int, tuple[str, DecoderFn]] = {
    11002: ("sys.tsv", _decode_sys_dict),
    11006: ("extension.tsv", lambda d, h: _decode_obfuscated_word_dict(d, h, has_flag=False)),
    11010: ("sys_poem_gram.txt", lambda d, h: _decode_keys_only(d, h, "raw_utf16le")),
    12012: ("sensitive_word.txt", lambda d, h: _decode_keys_only(d, h, "codepoint")),
    12017: ("quantifier.txt", lambda d, h: _decode_keys_only(d, h, "codepoint")),
    12029: ("asr_char_error_dict.tsv", _decode_asr_char_error),
    12031: ("field.tsv", lambda d, h: _decode_obfuscated_word_dict(d, h, has_flag=True)),
    12032: ("asr_ngram_dict.txt", lambda d, h: _decode_keys_only(d, h, "utf8")),
    12034: ("incorrect_syllable.tsv", _decode_incorrect_syllable),
    12035: ("sys_big_dict.tsv", lambda d, h: _decode_obfuscated_word_dict(d, h, has_flag=False)),
    12037: ("follow_dict.txt", lambda d, h: _decode_keys_only(d, h, "codepoint")),
    12048: ("asr_modify_exempt_word.txt", lambda d, h: _decode_keys_only(d, h, "codepoint")),
    21001: ("english_sys.txt", lambda d, h: _decode_keys_only(d, h, "ascii")),
    41001: ("sys_url.txt", lambda d, h: _decode_keys_only(d, h, "ascii")),
    41002: ("sys_emailaddress.txt", lambda d, h: _decode_keys_only(d, h, "ascii")),
}


def extract_one(
    source_path: Path,
    source_label: str,
    output_dir: Path,
    verify_only: bool,
) -> dict[str, object]:
    data = source_path.read_bytes()
    src_md5, src_sha256 = hash_bytes(data)
    hdr = parse_general_trie_header(data)
    type_id = int(hdr["type_id"])
    if type_id not in DECODERS:
        raise ValueError(f"No decoder registered for GeneralTrie type_id={type_id} ({source_label})")

    out_name, decoder = DECODERS[type_id]
    meta = GENERAL_TRIE_TYPE_META[type_id]
    target = output_dir / out_name

    if verify_only and not target.is_file():
        raise FileNotFoundError(f"Extracted file missing for --verify-only: {target}")

    sha256 = hashlib.sha256()
    out_bytes = 0
    lines = 0

    with nullcontext(None) if verify_only else target.open("wb") as dst:
        for line in decoder(data, hdr):
            encoded = (line + "\n").encode("utf-8")
            sha256.update(encoded)
            out_bytes += len(encoded)
            lines += 1
            if dst is not None:
                dst.write(encoded)

    digest = sha256.hexdigest()
    if verify_only:
        actual = target.read_bytes()
        actual_sha = hashlib.sha256(actual).hexdigest()
        if actual_sha != digest or len(actual) != out_bytes:
            raise ValueError(
                f"Output mismatch for {out_name}: expected {out_bytes} B / {digest}, "
                f"got {len(actual)} B / {actual_sha}"
            )

    return {
        "source_path": source_label,
        "logical_name": meta["logical_name"],
        "type_id": type_id,
        "encoding": meta["encoding"],
        "source_bytes": len(data),
        "source_md5": src_md5,
        "source_sha256": src_sha256,
        "output_file": out_name,
        "output_bytes": out_bytes,
        "output_sha256": digest,
        "records": lines,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Decode GeneralTrie dictionaries from Doubao IME OimeEngineResources.bundle."
    )
    parser.add_argument(
        "--bundle",
        type=Path,
        default=DEFAULT_BUNDLE_DIR,
        help="Path to OimeEngineResources.bundle directory.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help="Decode a single GeneralTrie .dat file instead of the full bundle.",
    )
    parser.add_argument(
        "--only",
        type=str,
        default=None,
        help="Comma-separated logical names to decode (e.g. sys_big_dict.dat,field.dat,extension.dat).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory (default: .local-data/extracted-lexicon).",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Re-decode in memory and verify existing output files match byte-for-byte.",
    )
    args = parser.parse_args()

    try:
        output_dir = args.output.expanduser().resolve()
        if not args.verify_only:
            output_dir.mkdir(parents=True, exist_ok=True)
        elif not output_dir.is_dir():
            raise FileNotFoundError(f"Output directory does not exist: {output_dir}")

        only_set = (
            {item.strip() for item in args.only.split(",") if item.strip()}
            if args.only
            else None
        )

        targets: list[tuple[Path, str]] = []
        if args.file is not None:
            single = args.file.expanduser().resolve()
            targets.append((single, format_path(single)))
        else:
            bundle_dir = args.bundle.expanduser().resolve()
            if not bundle_dir.is_dir():
                raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")
            for rel, logical in sorted(FILENAME_MAP.items()):
                candidate = bundle_dir / rel
                if not candidate.is_file():
                    continue
                if only_set is not None and logical not in only_set:
                    continue
                with candidate.open("rb") as fh:
                    prefix = fh.read(4)
                if len(prefix) < 4:
                    continue
                raw_type = struct.unpack("<I", prefix)[0]
                if raw_type in DECODERS:
                    targets.append((candidate, rel))

        if not targets:
            raise ValueError("No supported GeneralTrie dictionaries matched the selection")

        extracted = [
            extract_one(src, label, output_dir, args.verify_only)
            for src, label in targets
        ]

        if not args.verify_only:
            report = {
                "bundle_path": format_path(args.file if args.file else args.bundle),
                "output_dir": format_path(output_dir),
                "file_count": len(extracted),
                "total_records": sum(int(item["records"]) for item in extracted),
                "files": extracted,
            }
            (output_dir / "extraction-report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        action = "Verified" if args.verify_only else "Extracted"
        total_recs = sum(int(item["records"]) for item in extracted)
        print(
            f"{action} {len(extracted)} GeneralTrie dictionaries "
            f"({total_recs} records) in {format_path(output_dir)}."
        )
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
