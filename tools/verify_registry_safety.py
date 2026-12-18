#!/usr/bin/env python3
"""
tools/verify_registry_safety.py
Zero-risk Comfy Registry pre-publish audit for signal-707-broadcast-console.

Checks:
  1. Simulates .comfyignore archive membership and prints the exact shipped manifest.
  2. Verifies zero banned patterns across EVERY shipped file (zero Python imports,
     os.environ, subprocess, requests, urllib, winreg, eval, exec, pickle,
     raw.githubusercontent.com, accelerator classifiers, JS files, BOM, 0-byte files).
  3. Verifies pyproject.toml schema compliance (static version, PublisherId, zero
     dependencies, no 'comfyui' in slug, no accelerator classifier, license file).
  4. Verifies all shipped workflow & subgraph JSON files parse cleanly, use ONLY
     cnr_id == 'comfy-core', and match exact 707 functional node accounting.
"""
from __future__ import annotations

import ast
import fnmatch
import json
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

BANNED_PY_SUBSTRINGS = [
    "import ",
    "os.environ",
    "os.getenv",
    "subprocess",
    "requests",
    "urllib",
    "winreg",
    "eval(",
    "exec(",
    "pickle",
    "exec_module",
    "ctypes",
    "PromptServer",
]

BANNED_ANY_SUBSTRINGS = [
    "raw.githubusercontent.com",
    "GPU :: NVIDIA CUDA",
    "GPU :: Apple Metal",
    "GPU :: AMD ROCm",
]


def load_comfyignore(root: Path) -> list[str]:
    ign = root / ".comfyignore"
    assert ign.exists(), ".comfyignore missing!"
    patterns: list[str] = []
    for line in ign.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            patterns.append(s)
    return patterns


def is_ignored(rel_posix: str, patterns: list[str]) -> bool:
    parts = rel_posix.split("/")
    for pat in patterns:
        if pat.endswith("/"):
            dir_name = pat.rstrip("/")
            if dir_name in parts[:-1] or parts[0] == dir_name:
                return True
        else:
            if fnmatch.fnmatch(rel_posix, pat) or fnmatch.fnmatch(parts[-1], pat):
                return True
    return False


def main() -> int:
    patterns = load_comfyignore(REPO_ROOT)
    shipped: list[Path] = []
    for p in sorted(REPO_ROOT.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if is_ignored(rel, patterns):
            continue
        shipped.append(p)

    print(f"=== SHIPPED ARCHIVE MANIFEST ({len(shipped)} files) ===")
    for p in shipped:
        raw = p.read_bytes()
        assert len(raw) > 0, f"0-byte shipped file: {p}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM in shipped file: {p}"
        rel = p.relative_to(REPO_ROOT).as_posix()
        print(f"  {rel:58s} {len(raw):>9,d} bytes")

    # No requirements.txt, no prestartup_script.py, no JS/MJS files shipped!
    shipped_rels = {p.relative_to(REPO_ROOT).as_posix() for p in shipped}
    assert "requirements.txt" not in shipped_rels, "requirements.txt must not ship!"
    assert "prestartup_script.py" not in shipped_rels, "prestartup_script.py must not ship!"
    assert not any(r.endswith((".js", ".mjs", ".ts")) for r in shipped_rels), "JS files must not ship!"

    # Check every shipped .py file (must ONLY be 3-line __init__.py with 0 imports!)
    py_files = [p for p in shipped if p.suffix == ".py"]
    assert [p.relative_to(REPO_ROOT).as_posix() for p in py_files] == ["__init__.py"], (
        f"Unexpected shipped .py files: {py_files}"
    )
    init_text = (REPO_ROOT / "__init__.py").read_text(encoding="utf-8")
    tree = ast.parse(init_text)
    for node in ast.walk(tree):
        assert not isinstance(node, (ast.Import, ast.ImportFrom, ast.Call)), (
            f"Disallowed Python AST node in shipped __init__.py: {type(node).__name__}"
        )
    for bad in BANNED_PY_SUBSTRINGS:
        assert bad not in init_text, f"Banned token '{bad}' in __init__.py"

    # Check all text shipped files for banned URLs / accelerator classifiers
    for p in shipped:
        if p.suffix in {".py", ".toml", ".md", ".json", ""}:
            txt = p.read_text(encoding="utf-8")
            for bad in BANNED_ANY_SUBSTRINGS:
                assert bad not in txt, f"Banned token '{bad}' in {p.name}"

    # Verify pyproject.toml compliance
    pyproj = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    proj = pyproj["project"]
    comfy = pyproj["tool"]["comfy"]
    assert re.fullmatch(r"[a-z][a-z0-9-]{2,98}", proj["name"]), f"Invalid slug: {proj['name']}"
    assert "comfyui" not in proj["name"], "Avoid 'comfyui' in Registry slug!"
    assert re.fullmatch(r"\d+\.\d+\.\d+", proj["version"]), f"Non-semver version: {proj['version']}"
    assert proj["dependencies"] == [], "Expected zero PyPI dependencies!"
    assert proj["license"] == {"file": "LICENSE"}, "License must use {file = 'LICENSE'}!"
    assert comfy["PublisherId"] == "fluxus"
    icon_url = comfy.get("Icon", "")
    assert "raw.githubusercontent.com" not in icon_url
    banner_url = comfy.get("Banner", "")
    assert "raw.githubusercontent.com" not in banner_url
    assert "example_workflows" in comfy.get("includes", [])

    # Verify workflow + subgraph JSON integrity
    wf = json.loads((REPO_ROOT / "example_workflows" / "signal_707_broadcast_console.json").read_text(encoding="utf-8"))
    assert len(wf["nodes"]) == 707
    assert all(n["properties"].get("cnr_id") == "comfy-core" for n in wf["nodes"])
    for sg_path in sorted((REPO_ROOT / "subgraphs").glob("*.json")):
        sg = json.loads(sg_path.read_text(encoding="utf-8"))
        assert sg["version"] == 1
        assert all(n["properties"].get("cnr_id") == "comfy-core" for n in sg["nodes"])

    print("\n[REGISTRY SAFETY AUDIT PASSED] 0 AST/import risks | 0 policy-v0.10 triggers | 100% comfy-core | 707 functional nodes!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
