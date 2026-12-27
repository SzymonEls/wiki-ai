#!/usr/bin/env python3
"""
Pakuje foldery skilli do .skill (zip z <nazwa>/SKILL.md i resztą plików) w bieżącym folderze.

    skills/md2skill.py                                       # wszystkie
    skills/md2skill.py plugins/moje-skille/skills/sesja-matter  # wybrane
"""
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
folders = [Path(a).resolve() for a in sys.argv[1:]] or sorted(
    p.parent for p in REPO.glob("plugins/*/skills/*/SKILL.md")
)

for d in folders:
    if not (d / "SKILL.md").is_file():
        sys.exit(f"Brak SKILL.md w {d}")
    with zipfile.ZipFile(f"{d.name}.skill", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(d.rglob("*")):
            if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts:
                z.write(f, Path(d.name) / f.relative_to(d))
    print(f"{d.name}.skill")
