#!/usr/bin/env python3
"""Verify Doubao IME OimeEngineResources.bundle dictionaries and string obfuscation.

Supports:
- Built-in 30-entry obfuscated filename mapping verification.
- GeneralTrie 48-byte header, section bounds, monotonicity, and value-node checks.
- Record-level structural verification for DecryptChar16-obfuscated dicts
  (sys_big_dict.dat, field.dat, extension.dat) and ID-indexed sys.dat.
- Round-trip self-test for OimeEngine's 8-bit, 16-bit, and 32-bit rotate+XOR helpers.
- Single-file inspection via --file (e.g. local EngineUserIndependent/sensitive_word.dat).

Uses Python standard library only.
"""

from __future__ import annotations

import argparse
import array
from datetime import date
import hashlib
import json
from pathlib import Path
import struct
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
INVENTORY_PATH = Path(__file__).resolve().parent / "bundled-lexicon-inventory.json"
DEFAULT_BUNDLE_DIR = Path(
    "/Library/Input Methods/DoubaoIme.app/Contents/Frameworks/"
    "OimeEngine.framework/Versions/A/Resources/OimeEngineResources.bundle"
)

# OimeEngine ARM64 bitwise rotate+XOR string obfuscation constants (1.2.1):
#   EncryptChar   @ 0x1fde00: ror8(c ^ 0xA5, 3)
#   DecryptChar   @ 0x1fde18: rol8(c, 3) ^ 0xA5
#   EncryptChar16 @ 0x1fdf98: ror16(u ^ 0x65C9, 7)
#   DecryptChar16 @ 0x1fdfb0: rol16(u, 7) ^ 0x65C9
#   EncryptChar32 @ 0x1fdfc8: ror32(u ^ 0x4B273E1C, 4)
#   DecryptChar32 @ 0x1fdfdc: rol32(u, 4) ^ 0x4B273E1C
CHAR8_KEY = 0xA5
CHAR8_ROT = 3
CHAR16_KEY = 0x65C9
CHAR16_ROT = 7
CHAR32_KEY = 0x4B273E1C
CHAR32_ROT = 4

_ENC8_LUT = bytes(
    (((c ^ CHAR8_KEY) >> CHAR8_ROT) | ((c ^ CHAR8_KEY) << (8 - CHAR8_ROT))) & 0xFF
    for c in range(256)
)
_DEC8_LUT = bytes(
    (((c << CHAR8_ROT) | (c >> (8 - CHAR8_ROT))) & 0xFF) ^ CHAR8_KEY
    for c in range(256)
)
_ENC16_LUT = array.array(
    "H",
    [
        (
            ((u ^ CHAR16_KEY) >> CHAR16_ROT)
            | ((u ^ CHAR16_KEY) << (16 - CHAR16_ROT))
        )
        & 0xFFFF
        for u in range(65536)
    ],
)
_DEC16_LUT = array.array(
    "H",
    [
        (((u << CHAR16_ROT) | (u >> (16 - CHAR16_ROT))) & 0xFFFF) ^ CHAR16_KEY
        for u in range(65536)
    ],
)

# 30-entry OimeEngine filename obfuscation map (obfuscated path -> logical name).
# Note: .micro entries also ship companion .x64 files in the macOS universal bundle.
FILENAME_MAP: dict[str, str] = {
    "0327c67597fd": "syllable.dat",
    "09aee556b1a0": "sys_bihua.dat",
    "203edb1b31cc": "sys_url.dat",
    "3aa2ea70d0b2.micro": "mlp_for_cloud",
    "56b00eaaf9b6": "correct.dat",
    "5a272508274f": "emotion_pic_dict.dat",
    "636f49ed508e": "sim_trad_phrases.dat",
    "642794bb90df": "wubi86_sys.dat",
    "66c18d5eaa2e": "incorrect_syllable.dat",
    "6ee457976f14": "english_sys.dat",
    "789fc26272bd": "sys_custom_phrase.dat",
    "7cbf0cdb728e": "sys_big_dict.dat",
    "84ac6a563f50": "follow_dict.dat",
    "8bf1ace21a9c": "sys_emailaddress.dat",
    "8ce02a28dedf": "sys_poem_gram.dat",
    "945d832b70b0": "trad_sim_characters.dat",
    "991bca749d55": "sys.dat",
    "9f9ec5e462c2": "sys_bigram.dat",
    "a35866d14c43": "sim_trad_characters.dat",
    "ac5ee95964d3": "quantifier.dat",
    "asr/281be8420195": "asr_char_error_dict.dat",
    "asr/2c57d1948fe3": "asr_modify_exempt_word.dat",
    "asr/90afacc4f089": "asr_ngram_dict.dat",
    "b2de1ebe3b18": "handwriting_dict.dat",
    "c48352298dbd": "field.dat",
    "ca0f31c7f384": "sensitive_word.dat",
    "d28f090e48f3": "trad_sim_phrases.dat",
    "d9cce8a55257.micro": "mlp_local",
    "d9fb456e30c0": "extension.dat",
    "dca5c4868208": "crnn_model_vocab.txt",
}

GENERAL_TRIE_TYPE_META: dict[int, dict[str, object]] = {
    11002: {"logical_name": "sys.dat", "encoding": "plaintext_id_table"},
    11006: {"logical_name": "extension.dat", "encoding": "decrypt_char16_utf16le"},
    11010: {"logical_name": "sys_poem_gram.dat", "encoding": "plaintext_utf16le"},
    12012: {"logical_name": "sensitive_word.dat", "encoding": "plaintext_utf32_ac_trie"},
    12017: {"logical_name": "quantifier.dat", "encoding": "plaintext_utf16le"},
    12029: {"logical_name": "asr_char_error_dict.dat", "encoding": "plaintext_utf16le"},
    12031: {"logical_name": "field.dat", "encoding": "decrypt_char16_utf16le"},
    12032: {"logical_name": "asr_ngram_dict.dat", "encoding": "plaintext_utf8_trie"},
    12034: {"logical_name": "incorrect_syllable.dat", "encoding": "plaintext_utf16le"},
    12035: {"logical_name": "sys_big_dict.dat", "encoding": "decrypt_char16_utf16le"},
    12037: {"logical_name": "follow_dict.dat", "encoding": "plaintext_utf16le"},
    12048: {"logical_name": "asr_modify_exempt_word.dat", "encoding": "plaintext_utf32_ac_trie"},
    21001: {"logical_name": "english_sys.dat", "encoding": "plaintext_ascii"},
    41001: {"logical_name": "sys_url.dat", "encoding": "plaintext_ascii"},
    41002: {"logical_name": "sys_emailaddress.dat", "encoding": "plaintext_ascii"},
}

CUSTOM_HEADER_SIZES: dict[int, int] = {
    11001: 64,   # syllable.dat
    11003: 108,  # sys_bigram.dat
    11004: 80,   # correct.dat
    11009: 224,  # sys_bihua.dat
    12041: 36,   # emotion_pic_dict.dat
    31001: 28,   # wubi86_sys.dat (multi-section; first section header is 28 B)
}

OPENCC_MAGIC = b"OPENCC_MARISA_0.2.5"


def format_path(path: Path) -> str:
    resolved = path.expanduser().resolve()
    try:
        return "~/" + str(resolved.relative_to(Path.home().resolve()))
    except ValueError:
        return str(resolved)


def encrypt_char(value: int) -> int:
    return _ENC8_LUT[value & 0xFF]


def decrypt_char(value: int) -> int:
    return _DEC8_LUT[value & 0xFF]


def encrypt_char8_bytes(data: bytes) -> bytes:
    return data.translate(_ENC8_LUT)


def decrypt_char8_bytes(data: bytes) -> bytes:
    return data.translate(_DEC8_LUT)


def encrypt_char16(value: int) -> int:
    return _ENC16_LUT[value & 0xFFFF]


def decrypt_char16(value: int) -> int:
    return _DEC16_LUT[value & 0xFFFF]


def encrypt_char16_bytes(data: bytes) -> bytes:
    if len(data) % 2:
        raise ValueError(f"UTF-16LE buffer length must be even, got {len(data)}")
    src = array.array("H")
    src.frombytes(data)
    if sys.byteorder != "little":
        src.byteswap()
    dst = array.array("H", (_ENC16_LUT[x] for x in src))
    if sys.byteorder != "little":
        dst.byteswap()
    return dst.tobytes()


def decrypt_char16_bytes(data: bytes) -> bytes:
    if len(data) % 2:
        raise ValueError(f"UTF-16LE buffer length must be even, got {len(data)}")
    src = array.array("H")
    src.frombytes(data)
    if sys.byteorder != "little":
        src.byteswap()
    dst = array.array("H", (_DEC16_LUT[x] for x in src))
    if sys.byteorder != "little":
        dst.byteswap()
    return dst.tobytes()


def decrypt_u16_str(data: bytes) -> str:
    return decrypt_char16_bytes(data).decode("utf-16le")


def encrypt_char32(value: int) -> int:
    x = (value ^ CHAR32_KEY) & 0xFFFFFFFF
    return ((x >> CHAR32_ROT) | (x << (32 - CHAR32_ROT))) & 0xFFFFFFFF


def decrypt_char32(value: int) -> int:
    x = value & 0xFFFFFFFF
    rot = ((x << CHAR32_ROT) | (x >> (32 - CHAR32_ROT))) & 0xFFFFFFFF
    return rot ^ CHAR32_KEY


def run_self_test() -> dict[str, object]:
    sample_u8 = b"doubao_ime_lexicon_2026"
    sample_u16 = "豆包输入法 · A星 / C位 / 阿安".encode("utf-16le")
    sample_u32 = [0, 0x41, 0x4E2D, 0x56FD, 0x2B730, 0xFFFFFFFF]

    char8_ok = decrypt_char8_bytes(encrypt_char8_bytes(sample_u8)) == sample_u8
    char8_exhaustive = all(decrypt_char(encrypt_char(i)) == i for i in range(256))
    char16_ok = decrypt_char16_bytes(encrypt_char16_bytes(sample_u16)) == sample_u16
    char16_exhaustive = all(decrypt_char16(encrypt_char16(i)) == i for i in range(65536))
    char32_ok = all(decrypt_char32(encrypt_char32(v)) == v for v in sample_u32)

    # Known vector directly from sys_big_dict.dat / field.dat / extension.dat
    known_vector_ok = (
        decrypt_u16_str(bytes.fromhex("e7ed7c80")) == "阿安"
        and decrypt_u16_str(bytes.fromhex("cb10cb18")) == "AE"
        and decrypt_u16_str(bytes.fromhex("cb1007ac")) == "A星"
    )
    ok = char8_ok and char8_exhaustive and char16_ok and char16_exhaustive and char32_ok and known_vector_ok
    return {
        "self_test_passed": ok,
        "char8": {"key": f"0x{CHAR8_KEY:02X}", "rol_bits": CHAR8_ROT, "roundtrip_ok": char8_ok and char8_exhaustive},
        "char16": {"key": f"0x{CHAR16_KEY:04X}", "rol_bits": CHAR16_ROT, "roundtrip_ok": char16_ok and char16_exhaustive},
        "char32": {"key": f"0x{CHAR32_KEY:08X}", "rol_bits": CHAR32_ROT, "roundtrip_ok": char32_ok},
        "known_vectors_ok": known_vector_ok,
    }


def format_build_date(raw: int) -> str | None:
    y, m, d = raw // 10000, (raw // 100) % 100, raw % 100
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def parse_general_trie_header(data: bytes) -> dict[str, int | str]:
    if len(data) < 48:
        raise ValueError(f"File too short for GeneralTrie header: {len(data)} B")
    (
        type_id,
        build_date_raw,
        header_bytes,
        file_bytes,
        trie_nodes,
        trie_offset,
        trie_bytes,
        data_count,
        value_offset,
        value_bytes,
        extend_offset,
        extend_bytes,
    ) = struct.unpack_from("<12I", data, 0)
    if header_bytes != 48:
        raise ValueError(f"Unexpected GeneralTrie header_bytes={header_bytes}")
    if file_bytes != len(data):
        raise ValueError(f"Header file_bytes={file_bytes} != actual {len(data)}")
    if trie_nodes == 0 or trie_bytes % trie_nodes != 0:
        raise ValueError(f"Invalid trie geometry: nodes={trie_nodes}, bytes={trie_bytes}")
    node_width = trie_bytes // trie_nodes
    if node_width not in (9, 10, 16):
        raise ValueError(f"Unsupported trie node width: {node_width}")
    if trie_offset != 48:
        raise ValueError(f"Unexpected trie_offset={trie_offset}")
    if value_offset != trie_offset + trie_bytes:
        raise ValueError(f"Unexpected value_offset={value_offset}")
    if extend_offset != value_offset + value_bytes:
        raise ValueError(f"Unexpected extend_offset={extend_offset}")
    if extend_offset + extend_bytes != file_bytes:
        raise ValueError("Section sizes do not sum to file_bytes")
    bdate = format_build_date(build_date_raw)
    if bdate is None:
        raise ValueError(f"Invalid build_date integer: {build_date_raw}")
    return {
        "type_id": type_id,
        "build_date": bdate,
        "header_bytes": header_bytes,
        "file_bytes": file_bytes,
        "trie_nodes": trie_nodes,
        "trie_offset": trie_offset,
        "trie_bytes": trie_bytes,
        "node_width": node_width,
        "data_count": data_count,
        "value_offset": value_offset,
        "value_bytes": value_bytes,
        "extend_offset": extend_offset,
        "extend_bytes": extend_bytes,
    }


def iter_trie_value_slices(data: bytes, hdr: dict[str, int | str]):
    tnodes = int(hdr["trie_nodes"])
    toff = int(hdr["trie_offset"])
    nw = int(hdr["node_width"])
    voff = int(hdr["value_offset"])
    vsz = int(hdr["value_bytes"])
    struct_fmt = "<BII" if nw == 9 else ("<HII" if nw == 10 else "<IIII")
    unpack = struct.Struct(struct_fmt).unpack_from

    prev_c = -1
    prev_v = -1
    nodes_w2: list[int] = []
    for i in range(tnodes):
        rec = unpack(data, toff + i * nw)
        c_idx = rec[-2]
        v_idx = rec[-1]
        if c_idx < prev_c or v_idx < prev_v or v_idx > vsz:
            raise ValueError(f"Non-monotonic or out-of-range trie node at index {i}")
        prev_c = c_idx
        prev_v = v_idx
        nodes_w2.append(v_idx)

    val_sec = memoryview(data)[voff : voff + vsz]
    for i in range(tnodes):
        v0 = nodes_w2[i]
        v1 = nodes_w2[i + 1] if i + 1 < tnodes else vsz
        if v1 > v0:
            yield val_sec[v0:v1]


def verify_record_stream(
    data: bytes,
    hdr: dict[str, int | str],
    type_id: int,
) -> dict[str, object]:
    val_nodes = 0
    record_count = 0
    sample_decode_ok = True

    if type_id in (12035, 12031, 11006):
        has_flag = type_id == 12031
        u16_hdr = struct.Struct("<HHH" if has_flag else "<HH").unpack_from
        u16_one = struct.Struct("<H").unpack_from
        hdr_len = 6 if has_flag else 4
        for sl in iter_trie_value_slices(data, hdr):
            val_nodes += 1
            pos = 0
            end = len(sl)
            while pos < end:
                if pos + hdr_len > end:
                    raise ValueError(f"Truncated record header in type_id={type_id}")
                parsed = u16_hdr(sl, pos)
                slen = parsed[-1]
                pos += hdr_len
                if slen % 2 or pos + slen + 2 > end:
                    raise ValueError(f"Invalid syllable length {slen} in type_id={type_id}")
                pos += slen
                (wlen,) = u16_one(sl, pos)
                pos += 2
                if wlen % 2 or pos + wlen > end:
                    raise ValueError(f"Invalid word length {wlen} in type_id={type_id}")
                if record_count < 32:
                    raw = bytes(sl[pos : pos + wlen])
                    try:
                        text = decrypt_u16_str(raw)
                        if not text:
                            sample_decode_ok = False
                    except UnicodeDecodeError:
                        sample_decode_ok = False
                pos += wlen
                record_count += 1
        if val_nodes != int(hdr["data_count"]):
            raise ValueError(f"val_nodes={val_nodes} != data_count={hdr['data_count']}")
        return {
            "val_nodes": val_nodes,
            "record_count": record_count,
            "sample_decode_ok": sample_decode_ok,
        }

    if type_id == 11002:
        # sys.dat: validate c2id table in extend section and by-node records
        eoff = int(hdr["extend_offset"])
        esz = int(hdr["extend_bytes"])
        if esz < 56:
            raise ValueError("sys.dat extend section truncated")
        c2id_count, c2id_off = struct.unpack_from("<II", data, eoff + 48)
        if c2id_off + c2id_count * 4 > esz:
            raise ValueError("sys.dat c2id table exceeds extend section")
        hdr_unpack = struct.Struct("<HIH").unpack_from
        for sl in iter_trie_value_slices(data, hdr):
            val_nodes += 1
            pos = 0
            end = len(sl)
            while pos < end:
                if pos + 8 > end:
                    raise ValueError("Truncated record header in sys.dat")
                _, _, slen = hdr_unpack(sl, pos)
                pos += 8
                if slen % 2 or pos + slen > end:
                    raise ValueError(f"Invalid char-ID length {slen} in sys.dat")
                if record_count < 32:
                    ids = struct.unpack_from(f"<{slen // 2}H", sl, pos)
                    if any(idx >= c2id_count for idx in ids):
                        sample_decode_ok = False
                pos += slen
                record_count += 1
        if val_nodes != int(hdr["data_count"]):
            raise ValueError(f"val_nodes={val_nodes} != data_count={hdr['data_count']}")
        return {
            "val_nodes": val_nodes,
            "record_count": record_count,
            "c2id_entries": c2id_count,
            "sample_decode_ok": sample_decode_ok,
        }

    for _ in iter_trie_value_slices(data, hdr):
        val_nodes += 1
    if val_nodes != int(hdr["data_count"]):
        raise ValueError(f"val_nodes={val_nodes} != data_count={hdr['data_count']}")
    return {"val_nodes": val_nodes}


def hash_bytes(data: bytes) -> tuple[str, str]:
    return hashlib.md5(data).hexdigest(), hashlib.sha256(data).hexdigest()


def verify_single_file(path: Path, expected: dict[str, object] | None = None) -> dict[str, object]:
    data = path.read_bytes()
    md5, sha256 = hash_bytes(data)
    rel_name = path.name
    logical_name = None
    if expected is not None:
        rel_name = str(expected["bundle_path"])
        logical_name = expected.get("logical_name")
    else:
        logical_name = FILENAME_MAP.get(path.name)

    result: dict[str, object] = {
        "file": rel_name,
        "logical_name": logical_name,
        "bytes": len(data),
        "md5": md5,
        "sha256": sha256,
        "verified": True,
    }

    if expected is not None:
        hash_ok = (
            len(data) == expected["bytes"]
            and md5 == expected["md5"]
            and sha256 == expected["sha256"]
        )
        result["inventory_hash_match"] = hash_ok
        if not hash_ok:
            result["verified"] = False

    if data.startswith(OPENCC_MAGIC):
        result["format"] = "opencc_marisa_0.2.5"
        result["encoding"] = "plaintext_marisa_trie"
        return result

    if path.name.endswith((".micro", ".micro.x64", ".micro.bin", ".micro.x64.bin")):
        result["format"] = "micro_model"
        result["encoding"] = "model_weights"
        return result

    if len(data) >= 48:
        type_id = struct.unpack_from("<I", data, 0)[0]
        if type_id in GENERAL_TRIE_TYPE_META:
            hdr = parse_general_trie_header(data)
            meta = GENERAL_TRIE_TYPE_META[type_id]
            result["logical_name"] = logical_name or meta["logical_name"]
            result["format"] = "general_trie"
            result["encoding"] = meta["encoding"]
            result["header"] = hdr
            stream = verify_record_stream(data, hdr, type_id)
            result.update(stream)
            if stream.get("sample_decode_ok") is False:
                result["verified"] = False
            return result
        if type_id in CUSTOM_HEADER_SIZES:
            hsz_expected = CUSTOM_HEADER_SIZES[type_id]
            bdate_raw, hsz, sec_bytes = struct.unpack_from("<III", data, 4)
            bdate = format_build_date(bdate_raw)
            header_ok = (
                hsz == hsz_expected
                and bdate is not None
                and (sec_bytes == len(data) if type_id != 31001 else sec_bytes <= len(data))
            )
            result["format"] = "custom_binary_trie"
            result["encoding"] = "custom_binary"
            result["header"] = {
                "type_id": type_id,
                "build_date": bdate,
                "header_bytes": hsz,
                "header_file_bytes": sec_bytes,
            }
            if not header_ok:
                result["verified"] = False
            return result

    result["format"] = "unknown"
    result["verified"] = False
    return result


def verify_bundle(bundle_dir: Path, inventory_path: Path | None) -> dict[str, object]:
    if not bundle_dir.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_dir}")

    inv_files: dict[str, dict[str, object]] = {}
    if inventory_path and inventory_path.is_file():
        inv = json.loads(inventory_path.read_text(encoding="utf-8"))
        for rec in inv["oime_engine_resources_bundle"]["files"]:
            inv_files[rec["bundle_path"]] = rec

    actual_files = sorted(
        str(p.relative_to(bundle_dir).as_posix())
        for p in bundle_dir.rglob("*")
        if p.is_file()
    )

    results = []
    missing = sorted(set(inv_files) - set(actual_files)) if inv_files else []
    extra = sorted(set(actual_files) - set(inv_files)) if inv_files else []
    obfuscated_count = 0
    total_bytes = 0

    for rel in actual_files:
        rec = verify_single_file(bundle_dir / rel, inv_files.get(rel))
        total_bytes += int(rec["bytes"])
        if rec.get("encoding") == "decrypt_char16_utf16le":
            obfuscated_count += 1
        results.append(rec)

    all_ok = (
        not missing
        and not extra
        and all(bool(r["verified"]) for r in results)
    )
    return {
        "bundle_path": format_path(bundle_dir),
        "inventory_checked": bool(inv_files),
        "file_count": len(results),
        "total_bytes": total_bytes,
        "mapping_table_entries": len(FILENAME_MAP),
        "decrypt_char16_files": obfuscated_count,
        "missing_files": missing,
        "extra_files": extra,
        "all_verified": all_ok,
        "files": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Doubao IME OimeEngineResources.bundle dicts and string obfuscation."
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
        help="Verify a single dictionary file instead of the full bundle.",
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        default=INVENTORY_PATH,
        help="Optional bundled-lexicon-inventory.json path for hash comparison.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run round-trip self-tests for DecryptChar, DecryptChar16, and DecryptChar32.",
    )
    args = parser.parse_args()

    try:
        if args.self_test:
            report = run_self_test()
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["self_test_passed"] else 1

        if args.file is not None:
            report = verify_single_file(args.file.expanduser())
            report["file"] = format_path(args.file)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["verified"] else 1

        report = verify_bundle(args.bundle.expanduser(), args.inventory)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["all_verified"] else 1
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
