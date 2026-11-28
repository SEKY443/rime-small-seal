#!/usr/bin/env python3
"""Build tools/seal-preview.html: a test page that shows seal characters with the Chong Xi font.

The font has no glyphs in the Small Seal block; it draws seal shapes for modern characters.
So for every seal code point the page needs a modern character that the font covers. The
choice, best first: the character people type for it (rime/opencc/small_seal_modern.txt),
kSEAL_MCJK, then any other typeable character that maps to the seal.

Needs fontTools (pip install fonttools) to read the font's character map.
"""

import importlib.util
import json
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_dict", ROOT / "scripts" / "build_dict.py")
build_dict = importlib.util.module_from_spec(spec)
sys.modules["build_dict"] = build_dict
spec.loader.exec_module(build_dict)


def main() -> int:
    cmap = TTFont(ROOT / "tools" / "fonts" / "chongxi.otf", lazy=True).getBestCmap()
    index = build_dict.SealIndex()
    candidates: dict[int, list[int]] = {}
    for line in (ROOT / "rime" / "opencc" / "small_seal_modern.txt").read_text(encoding="utf-8").splitlines():
        seal, modern = line.split("\t")
        candidates.setdefault(ord(seal), []).append(ord(modern))
    for i, modern in enumerate(index.mcjk):
        if modern:
            candidates.setdefault(index.first + i, []).append(modern)
    for char in index.typeable():
        found = index.lookup(char)
        if found and not found[1]:
            for seal in found[0]:
                candidates.setdefault(seal, []).append(ord(char))

    table = []
    for i in range(len(index.mcjk)):
        table.append(next((c for c in candidates.get(index.first + i, []) if c in cmap), 0))
    template = (ROOT / "tools" / "seal-preview.template.html").read_text(encoding="utf-8")
    html = template.replace("/*MAP*/[]", json.dumps(table, separators=(",", ":")), 1)
    (ROOT / "tools" / "seal-preview.html").write_text(html, encoding="utf-8")
    has = sum(1 for i, m in enumerate(index.mcjk) if m)
    shown = sum(1 for i, m in enumerate(index.mcjk) if m and table[i])
    print("seal characters with a modern equivalent: %d, drawable with Chong Xi: %d" % (has, shown))
    return 0


if __name__ == "__main__":
    sys.exit(main())
