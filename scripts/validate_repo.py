#!/usr/bin/env python3
"""Deterministic repository consistency, privacy, and artifact validation gate.

Checks:
1. All tracked JSON files parse cleanly.
2. FILE_INDEX.md matches `git ls-files` exactly (including reported file counts).
3. All relative Markdown links resolve to existing files.
4. Privacy & hygiene: no `/Users/<name>` leaks, no forbidden model/dict/binary artifacts tracked.
5. Cross-file version, SHA-256, and architecture diagram PNG dimensions stay in sync.
6. Optional `--verify-local`: verifies `model-config/` against `.local-data/extracted-*`,
   runs `model-analysis/verify_container.py`, and runs `lexicon-analysis/verify_lexicon.py`.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_EXTENSIONS = {
    ".model",
    ".packed",
    ".pthlite",
    ".mnn",
    ".weight",
    ".onnx",
    ".safetensors",
    ".dylib",
    ".zip",
    ".dat",
}
FORBIDDEN_PREFIXES = (".local-data/", ".local-tools/", ".audit/", "lulu-backups/")
TEXT_SCAN_EXTENSIONS = {".md", ".json", ".yaml", ".yml", ".py", ".dot", ".conf", ".txt", ".tsv", ".utf8"}
USER_PATH_RE = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")
USER_PATH_PLACEHOLDERS = {
    "/Users/<user>/",
    "/Users/<username>/",
    "/home/<user>/",
    "/home/<username>/",
}


def git_ls_files() -> list[str]:
    out = subprocess.check_output(["git", "ls-files"], cwd=REPO_ROOT).decode("utf-8")
    return sorted(line for line in out.splitlines() if line)


def read_png_dimensions(path: Path) -> tuple[int, int]:
    header = path.read_bytes()[:24]
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Not a valid PNG file: {path}")
    return struct.unpack(">II", header[16:24])


def check_json_files(tracked: list[str], errors: list[str]) -> dict[str, object]:
    loaded = {}
    for rel in tracked:
        if not rel.endswith(".json"):
            continue
        path = REPO_ROOT / rel
        try:
            loaded[rel] = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {rel}: {exc}")
    return loaded


def check_file_index(tracked: list[str], errors: list[str]) -> None:
    fi_path = REPO_ROOT / "FILE_INDEX.md"
    if not fi_path.is_file():
        errors.append("Missing FILE_INDEX.md")
        return

    fi_text = fi_path.read_text(encoding="utf-8")
    tracked_set = set(tracked)
    listed = {
        href
        for _, href in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", fi_text)
        if not href.startswith(("#", "http://", "https://"))
    }
    missing = sorted(tracked_set - listed)
    extra = sorted(listed - tracked_set)
    if missing:
        errors.append(f"FILE_INDEX.md missing tracked files: {missing}")
    if extra:
        errors.append(f"FILE_INDEX.md lists non-tracked files: {extra}")

    m = re.search(r"共包含\s+\*\*(\d+)\s+个文件\*\*", fi_text)
    if m and int(m.group(1)) != len(tracked):
        errors.append(
            f"FILE_INDEX.md claims {m.group(1)} files, but git tracks {len(tracked)}"
        )


def check_markdown_links(tracked: list[str], errors: list[str]) -> None:
    for rel in tracked:
        if not rel.endswith(".md"):
            continue
        md_path = REPO_ROOT / rel
        text = md_path.read_text(encoding="utf-8")
        for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
            href = m.group(1).strip()
            if href.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = href.split("#", 1)[0]
            if not target:
                continue
            resolved = (md_path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"Broken relative link in {rel}: {href}")


def check_privacy_and_hygiene(tracked: list[str], errors: list[str], warnings: list[str]) -> None:
    for rel in tracked:
        if rel.startswith(FORBIDDEN_PREFIXES):
            errors.append(f"Forbidden local path tracked in git: {rel}")
        path = REPO_ROOT / rel
        if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
            errors.append(f"Forbidden binary/model artifact tracked in git: {rel}")
        if path.suffix.lower() in TEXT_SCAN_EXTENSIONS:
            text = path.read_text(encoding="utf-8", errors="ignore")
            for hit in USER_PATH_RE.findall(text):
                if hit in USER_PATH_PLACEHOLDERS:
                    continue
                errors.append(f"Absolute home directory path leaked in {rel}: {hit}")

    try:
        name = subprocess.check_output(["git", "config", "user.name"], cwd=REPO_ROOT).decode().strip()
        email = subprocess.check_output(["git", "config", "user.email"], cwd=REPO_ROOT).decode().strip()
        if (name, email) != ("Anonymous", "anonymous@invalid"):
            warnings.append(
                f"Git author is {name!r} <{email}>; PRIVACY.md expects 'Anonymous <anonymous@invalid>'"
            )
    except subprocess.CalledProcessError:
        warnings.append("Git user.name / user.email not configured")


def check_cross_file_consistency(loaded_json: dict[str, object], errors: list[str]) -> None:
    env = loaded_json.get("environment.json")
    if not isinstance(env, dict):
        return
    app = env.get("application")
    if not isinstance(app, dict):
        errors.append("environment.json application must be a JSON object")
        return
    app_ver = app.get("version")
    app_sha = app.get("binary_sha256")
    wave_ver = app.get("wave_build_version")
    build_num = app.get("build_number")

    if not app_ver or not app_sha:
        errors.append("environment.json missing application.version or application.binary_sha256")
        return

    raw_models = env.get("models")
    if "models" in env and not isinstance(raw_models, dict):
        errors.append("environment.json models must be a JSON object")
    models: dict[str, object] = raw_models if isinstance(raw_models, dict) else {}

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for label, expected in (
        ("version", f"macOS `{app_ver}`"),
        ("binary_sha256", app_sha),
        ("wave_build_version", f"Wave `{wave_ver}`"),
        ("build_number", f"Build Number `{build_num}`"),
    ):
        if expected not in readme:
            errors.append(f"README.md missing expected {label} from environment.json: {expected}")

    doc_version_markers = (
        ("FILE_INDEX.md", f"macOS `{app_ver}`"),
        ("MODEL_HISTORY.md", f"`{app_ver}`"),
        ("OFFLINE_MODEL_DOWNLOAD.md", f"# {app_ver} "),
        ("model-analysis/CONTAINER_AND_DECRYPTION.md", f"# {app_ver} "),
        ("lexicon-analysis/LEXICON_ANALYSIS.md", f"# {app_ver} "),
        ("lexicon-analysis/samples/README.md", f"`{app_ver}`"),
        ("comparison/ARCHITECTURE_COMPARISON.md", f"# {app_ver} "),
        ("diagrams/README.md", f"`{app_ver}`"),
    )
    for rel, expected in doc_version_markers:
        doc_path = REPO_ROOT / rel
        if doc_path.is_file() and expected not in doc_path.read_text(encoding="utf-8"):
            errors.append(f"{rel} missing expected version marker from environment.json: {expected}")

    history_path = REPO_ROOT / "MODEL_HISTORY.md"
    if history_path.is_file():
        history_text = history_path.read_text(encoding="utf-8")
        if "MODEL_HISTORY.md" not in readme:
            errors.append("README.md missing link to MODEL_HISTORY.md")
        if app_sha[:12] not in history_text:
            errors.append(
                f"MODEL_HISTORY.md missing current binary_sha256 prefix ({app_sha[:12]})"
            )
        for variant, em in models.items():
            if isinstance(em, dict) and em.get("md5") and em["md5"] not in history_text:
                errors.append(
                    f"MODEL_HISTORY.md missing current {variant} model MD5 ({em['md5']})"
                )

    rm = loaded_json.get("comparison/runtime-markers.json")
    if isinstance(rm, dict):
        if rm.get("app_version") != app_ver:
            errors.append(
                f"comparison/runtime-markers.json app_version={rm.get('app_version')!r} != {app_ver!r}"
            )
        if rm.get("binary_sha256") != app_sha:
            errors.append(
                "comparison/runtime-markers.json binary_sha256 differs from environment.json"
            )

    mm = loaded_json.get("comparison/packed-mnn-layers.json")
    if isinstance(mm, list):
        for item in mm:
            if not isinstance(item, dict):
                errors.append("comparison/packed-mnn-layers.json contains a non-object entry")
                continue
            if item.get("app_version") != app_ver:
                errors.append(
                    f"comparison/packed-mnn-layers.json entry {item.get('file')!r} has "
                    f"app_version={item.get('app_version')!r} != {app_ver!r}"
                )

    lex = loaded_json.get("lexicon-analysis/bundled-lexicon-inventory.json")
    if isinstance(lex, dict):
        if lex.get("app_version") != app_ver:
            errors.append(
                f"lexicon-analysis/bundled-lexicon-inventory.json app_version={lex.get('app_version')!r} != {app_ver!r}"
            )
        if lex.get("build_number") != build_num:
            errors.append(
                f"lexicon-analysis/bundled-lexicon-inventory.json build_number={lex.get('build_number')!r} != {build_num!r}"
            )
        obf = lex.get("string_obfuscation")
        if not isinstance(obf, dict) or not {"char8", "char16", "char32"}.issubset(obf):
            errors.append(
                "lexicon-analysis/bundled-lexicon-inventory.json missing string_obfuscation entries (char8/char16/char32)"
            )
        bundle = lex.get("oime_engine_resources_bundle")
        if isinstance(bundle, dict) and isinstance(bundle.get("files"), list):
            missing_enc = [
                f.get("bundle_path")
                for f in bundle["files"]
                if isinstance(f, dict) and not f.get("encoding")
            ]
            if missing_enc:
                errors.append(
                    f"bundled-lexicon-inventory.json entries missing encoding: {missing_enc}"
                )

    for variant, cfg_rel in (
        ("pro", "model-config/pro-config.yaml"),
        ("general", "model-config/general-config.yaml"),
    ):
        em = models.get(variant)
        vrep = loaded_json.get(f"model-analysis/container-verify-{variant}.json")
        erep = loaded_json.get(f"model-analysis/extraction-report-{variant}.json")
        if isinstance(em, dict) and isinstance(vrep, dict):
            if vrep.get("model_bytes") != em.get("bytes"):
                errors.append(f"container-verify-{variant}.json model_bytes differs from environment.json")
            if vrep.get("model_version") != em.get("version"):
                errors.append(f"container-verify-{variant}.json model_version differs from environment.json")
        if isinstance(em, dict) and isinstance(erep, dict):
            if erep.get("source_bytes") != em.get("bytes") or erep.get("source_md5") != em.get("md5"):
                errors.append(f"extraction-report-{variant}.json source metadata differs from environment.json")
            files = erep.get("files")
            if not isinstance(files, list):
                errors.append(f"extraction-report-{variant}.json files must be a JSON array")
                files = []
            by_path = {}
            for f in files:
                if isinstance(f, dict):
                    by_path[f.get("path")] = f
                else:
                    errors.append(
                        f"extraction-report-{variant}.json files contains a non-object entry"
                    )
            for repo_rel, internal_path in (
                (cfg_rel, "config.yaml"),
                ("model-config/asr/feature_extractor/fbank.conf", "asr/feature_extractor/fbank.conf"),
            ):
                rec = by_path.get(internal_path)
                cfg_path = REPO_ROOT / repo_rel
                if rec and cfg_path.is_file():
                    raw = cfg_path.read_bytes()
                    if len(raw) != rec.get("size") or hashlib.sha256(raw).hexdigest() != rec.get("sha256"):
                        errors.append(f"{repo_rel} differs from {internal_path} hash in extraction-report-{variant}.json")

    dot_text = (REPO_ROOT / "diagrams/doubao-asr-architecture.dot").read_text(encoding="utf-8")
    if f"豆包输入法 {app_ver}" not in dot_text:
        errors.append(
            f"diagrams/doubao-asr-architecture.dot label does not mention '豆包输入法 {app_ver}'"
        )

    png_path = REPO_ROOT / "diagrams/doubao-asr-architecture.png"
    diag_readme = (REPO_ROOT / "diagrams/README.md").read_text(encoding="utf-8")
    if png_path.is_file():
        w, h = read_png_dimensions(png_path)
        expected_dim = f"{w} × {h}"
        if expected_dim not in diag_readme:
            errors.append(
                f"diagrams/README.md does not match actual PNG size ({expected_dim})"
            )


def check_local_models(errors: list[str], warnings: list[str]) -> None:
    support = Path.home() / "Library/Application Support/DoubaoIme/ASRModel/versions"
    if not support.is_dir():
        warnings.append("Local DoubaoIme ASRModel directory not found; skipped local model checks")
    else:
        models = sorted(support.rglob("asr_model.model"))
        if not models:
            warnings.append("No local asr_model.model found; skipped verify_container.py")
        for model in models:
            res = subprocess.run(
                [sys.executable, str(REPO_ROOT / "model-analysis/verify_container.py"), "--model", str(model)],
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                errors.append(f"verify_container.py failed for {model.name}: {res.stderr.strip()}")

        config_pairs = [
            ("model-config/pro-config.yaml", ".local-data/extracted-pro/config.yaml"),
            ("model-config/general-config.yaml", ".local-data/extracted-general/config.yaml"),
            (
                "model-config/asr/feature_extractor/fbank.conf",
                ".local-data/extracted-pro/asr/feature_extractor/fbank.conf",
            ),
        ]
        for repo_rel, local_rel in config_pairs:
            local_path = REPO_ROOT / local_rel
            if local_path.is_file() and (REPO_ROOT / repo_rel).read_bytes() != local_path.read_bytes():
                errors.append(f"{repo_rel} differs from local extracted {local_rel}")

    lex_script = REPO_ROOT / "lexicon-analysis/verify_lexicon.py"
    if lex_script.is_file():
        st = subprocess.run(
            [sys.executable, str(lex_script), "--self-test"],
            capture_output=True,
            text=True,
        )
        if st.returncode != 0:
            errors.append(f"verify_lexicon.py --self-test failed: {st.stderr.strip()}")
        bundle = Path(
            "/Library/Input Methods/DoubaoIme.app/Contents/Frameworks/"
            "OimeEngine.framework/Versions/A/Resources/OimeEngineResources.bundle"
        )
        if bundle.is_dir():
            res = subprocess.run(
                [sys.executable, str(lex_script), "--bundle", str(bundle)],
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                errors.append(f"verify_lexicon.py failed for local bundle: {res.stderr.strip()}")
        else:
            warnings.append("Local OimeEngineResources.bundle not found; skipped bundle verification")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate repository JSON, links, privacy hygiene, and version consistency."
    )
    parser.add_argument(
        "--verify-local",
        action="store_true",
        help="Also run local ASR/lexicon verification and compare extracted configs against model-config/",
    )
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []

    tracked = git_ls_files()
    loaded_json = check_json_files(tracked, errors)
    check_file_index(tracked, errors)
    check_markdown_links(tracked, errors)
    check_privacy_and_hygiene(tracked, errors, warnings)
    check_cross_file_consistency(loaded_json, errors)
    if args.verify_local:
        check_local_models(errors, warnings)

    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        return 1

    print(
        f"[OK] Validated {len(tracked)} tracked files, {len(loaded_json)} JSON files, "
        f"links, privacy hygiene, and cross-file consistency."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
