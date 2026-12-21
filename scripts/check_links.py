#!/usr/bin/env python3
"""Check that relative Markdown links point to existing local files."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^]]*\]\(([^)]+)\)")
SKIPPED_DIRECTORIES = {".git", "node_modules", ".venv", ".venv-check", "venv", "dist", "build", "__pycache__"}


def main() -> int:
    missing = []
    documents = [
        path
        for path in ROOT.rglob("*.md")
        if not SKIPPED_DIRECTORIES.intersection(path.relative_to(ROOT).parts)
    ]

    for document in documents:
        text = document.read_text(encoding="utf-8")
        for match in LINK.finditer(text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            target = target.strip("<>")
            if not (document.parent / target).exists():
                relative = document.relative_to(ROOT)
                missing.append(f"{relative}: {target}")

    if missing:
        print("Missing local link targets:", file=sys.stderr)
        print("\n".join(missing), file=sys.stderr)
        return 1

    print(f"All local Markdown links resolve ({len(documents)} documents checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
