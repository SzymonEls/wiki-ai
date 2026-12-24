#!/usr/bin/env python3
"""
Pakuje pliki .md ze skillami do .skill (zip z <nazwa>/SKILL.md) w bieżącym folderze.

    skills/md2skill.py skills/*.md
"""
import sys
import zipfile
from pathlib import Path

for f in map(Path, sys.argv[1:]):
    with zipfile.ZipFile(f"{f.stem}.skill", "w", zipfile.ZIP_DEFLATED) as z:
        z.write(f, f"{f.stem}/SKILL.md")
