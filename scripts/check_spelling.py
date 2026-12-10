"""British spelling check for the prose of this repository.

Flags common American spellings in Markdown text (outside code) and in comments
of Python, shell, C and TLA+ files. Identifiers in backticks and code are not
checked, so upstream names keep their own spelling. Typos are left to codespell.

Usage: python3 scripts/check_spelling.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = ("third_party", "tools", "build", ".git", ".ruff_cache", ".venv")

AMERICAN = {
    "behavior": "behaviour", "behaviors": "behaviours", "behavioral": "behavioural",
    "modeling": "modelling", "modeled": "modelled", "modeler": "modeller",
    "labeled": "labelled", "labeling": "labelling", "canceled": "cancelled",
    "signaling": "signalling", "traveled": "travelled", "color": "colour",
    "center": "centre", "favor": "favour", "honor": "honour", "gray": "grey",
    "defense": "defence", "catalog": "catalogue", "artifact": "artefact",
    "artifacts": "artefacts", "fulfill": "fulfil", "analyze": "analyse",
    "analyzed": "analysed", "analyzes": "analyses", "analyzing": "analysing",
    "initialize": "initialise", "initialized": "initialised", "normalize": "normalise",
    "normalized": "normalised", "normalization": "normalisation", "optimize": "optimise",
    "recognize": "recognise", "organize": "organise", "summarize": "summarise",
    "minimize": "minimise", "maximize": "maximise", "prioritize": "prioritise",
    "serialize": "serialise", "utilize": "utilise", "characterize": "characterise",
    "parallelize": "parallelise", "emphasize": "emphasise", "visualize": "visualise",
}
WORD = re.compile(r"[A-Za-z]+")


def prose_lines(p):
    text = p.read_text(encoding="utf-8")
    if p.suffix == ".md":
        fenced = False
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if not fenced:
                yield n, re.sub(r"https?://\S+", "", re.sub(r"`[^`]*`", "", line))
    elif p.suffix in (".py", ".sh", ".yml", ".yaml"):
        for n, line in enumerate(text.splitlines(), 1):
            if "#" in line:
                yield n, line.split("#", 1)[1]
    elif p.suffix in (".c", ".h"):
        for m in re.finditer(r"/\*.*?\*/|//[^\n]*", text, re.S):
            yield text.count("\n", 0, m.start()) + 1, m.group(0)
    elif p.suffix == ".tla":
        for m in re.finditer(r"\(\*.*?\*\)|\\\*[^\n]*", text, re.S):
            yield text.count("\n", 0, m.start()) + 1, m.group(0)


def main():
    bad = []
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or rel.parts[0] in SKIP or "__pycache__" in rel.parts:
            continue
        for n, line in prose_lines(p):
            for w in WORD.findall(line):
                if w.lower() in AMERICAN:
                    bad.append(f"{rel}:{n}: {w} (British: {AMERICAN[w.lower()]})")
    if bad:
        print("\n".join(bad))
        print(f"FAIL British spelling: {len(bad)} hit(s)")
        return 1
    print("PASS British spelling")
    return 0


if __name__ == "__main__":
    sys.exit(main())
