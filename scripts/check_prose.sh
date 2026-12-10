#!/usr/bin/env bash
# Adapted from scripts/check_prose.sh of firmware-hardening-census-showcase v1.0.1,
# Copyright 2026 Can Yazıcıoğlu, licensed under the Apache License, Version 2.0.
#
# Style check for prose. No em dashes, no en dashes and no semicolons in
# Markdown text (outside fenced code blocks and inline code), in code comments
# (Python, shell, YAML, C and TLA+) and in Python docstrings. Code itself may
# use semicolons. With --commits it also checks the messages of all commits.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -I - "$@" <<'EOF'
import ast
import pathlib
import re
import subprocess
import sys

EM, EN = chr(0x2014), chr(0x2013)
SKIP = ("third_party", "tools", "build", ".git", ".ruff_cache", ".venv")
bad = []


def check_text(where, text):
    if EM in text or EN in text or ";" in text:
        bad.append(f"{where}: {text.strip()[:90]}")


for p in sorted(pathlib.Path(".").rglob("*")):
    if not p.is_file() or p.parts[0] in SKIP or "__pycache__" in p.parts:
        continue
    if p.suffix == ".md":
        fenced = False
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            text = re.sub(r"`[^`]*`", "", line)          # drop inline code
            text = re.sub(r"https?://\S+", "", text)     # drop URLs
            check_text(f"{p}:{n}", text)
    elif p.suffix in (".py", ".sh", ".yml", ".yaml", ".toml", ".cfg", ".tsv") or p.name == "Makefile":
        text_all = p.read_text(encoding="utf-8")
        for n, line in enumerate(text_all.splitlines(), 1):
            if EM in line or EN in line:
                bad.append(f"{p}:{n}: dash character")
            stripped = line.strip()
            if stripped.startswith("#") and not stripped.startswith("#!") and ";" in stripped:
                bad.append(f"{p}:{n}: semicolon in comment")
            elif "  # " in line:
                code, comment = line.split("  # ", 1)
                # a real trailing comment starts outside any string: the code before it has balanced quotes
                if code.count(chr(34)) % 2 == 0 and code.count(chr(39)) % 2 == 0 and ";" in comment:
                    bad.append(f"{p}:{n}: semicolon in a trailing comment")
        if p.suffix == ".py":
            # docstrings are prose too: module, class and function docstrings of the file
            for node in ast.walk(ast.parse(text_all)):
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                    doc = ast.get_docstring(node, clean=False)
                    if doc and (";" in re.sub(r"`[^`]*`", "", doc) or EM in doc or EN in doc):
                        bad.append(f"{p}: semicolon or dash in the docstring of {getattr(node, 'name', 'the module')}")
    elif p.suffix in (".c", ".h"):
        text_all = p.read_text(encoding="utf-8")
        for m in re.finditer(r"/\*.*?\*/|//[^\n]*", text_all, re.S):
            n = text_all.count("\n", 0, m.start()) + 1
            check_text(f"{p}:{n}", m.group(0))
    elif p.suffix == ".tla":
        text_all = p.read_text(encoding="utf-8")
        for m in re.finditer(r"\(\*.*?\*\)|\\\*[^\n]*", text_all, re.S):
            n = text_all.count("\n", 0, m.start()) + 1
            check_text(f"{p}:{n}", m.group(0))

if "--commits" in sys.argv[1:]:
    log = subprocess.run(["git", "log", "--format=%H%x00%B%x01"], capture_output=True, text=True, check=False).stdout
    for entry in log.split("\x01"):
        if "\x00" not in entry:
            continue
        sha, msg = entry.strip().split("\x00", 1)
        for line in msg.splitlines():
            if EM in line or EN in line or ";" in line:
                bad.append(f"commit {sha[:10]}: {line.strip()[:90]}")

if bad:
    print("\n".join(bad))
    print(f"FAIL prose style: {len(bad)} hit(s)")
    sys.exit(1)
print("PASS prose style: no em dash, en dash or semicolon in prose")
EOF
