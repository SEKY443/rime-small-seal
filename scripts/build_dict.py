#!/usr/bin/env python3
"""Build the Small Seal dictionary for the Rime schemas in rime/.

Inputs
  data/seal-map.json, seal-variants.json, original-forms.json
      Character -> seal mapping, copied from OpenSmallSealConverter (https://seky443.github.io/OpenSmallSealConverter/)
      (src/convert.ts decides which seal a character gets; this script
      mirrors that logic so that typing a character's pinyin yields the same
      seal the web converter would output).
  Unihan_Readings.txt, Unihan_Variants.txt (Unicode 18.0, --unihan DIR)
                       Mandarin readings; rare forms borrow the reading of a variant.
  essay.txt            (rime-essay, --essay)      character and word frequencies.
  corpus.jsonl         (optional, --corpus)       classical sentences: extra words, and a
                       frequency boost for characters that occur in old texts.

Outputs (into rime/)
  small_seal.dict.yaml          single characters: <seal> <pinyin+tone digit> <weight>
  small_seal_essay.txt          phrases, written in seal characters (preset vocabulary)
  opencc/small_seal_modern.*    seal -> modern character, shown as candidate comment

Standard library only.
"""

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "rime"

# Reading shares used when kHanyuPinlu gives no usage counts.
PRIMARY_SHARE, SECOND_SHARE, REST_SHARE = 1.0, 0.35, 0.1
# Weight multipliers.
SUBSTITUTE_FACTOR = 0.5    # typed character has no seal, a Shuowen headword's seal is used
EXTRA_VARIANT_FACTOR = 0.05  # second and later seal forms of the same character
MIN_PHRASE_WEIGHT = 30     # essay words lighter than this are left out
MAX_PHRASE_LEN = 8
# Classical corpus (tongjiazi-resources corpus.jsonl): counts are scaled into essay's weight range.
CORPUS_CHAR_SCALE = 30     # a character seen n times in the corpus gains 30*n weight
CORPUS_PHRASE_SCALE = 100  # a word seen n times gains 100*n weight
CORPUS_MIN_COUNT = {2: 4, 3: 3, 4: 3}   # minimum occurrences of a 2/3/4-character word
CORPUS_COHESION = 0.3      # each adjacent pair must make up this share of the rarer character's uses
HAN_RUN = re.compile("[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]+")

TONE_MARKS = {"̄": "1", "́": "2", "̌": "3", "̀": "4"}
INITIALS = "b p m f d t n l g k h j q x zh ch sh r z c s y w".split()
FINALS = (
    "a o e ai ei ao ou an en ang eng ong er i ia ie iao iu ian in iang ing iong "
    "u ue ua uo uai ui uan un uang ueng v ve van vn"
).split()
SYLLABLE = re.compile(
    r"^(?:%s|)(?:%s)$" % ("|".join(sorted(INITIALS, key=len, reverse=True)), "|".join(sorted(FINALS, key=len, reverse=True)))
)


def normalize_syllable(text: str) -> str | None:
    """'zhōng' -> 'zhong1', 'lǜ' -> 'lv4', 'le' -> 'le5'. None if it is not a plain syllable."""
    tone = "5"
    letters = []
    for ch in unicodedata.normalize("NFD", text.strip().lower()):
        if ch in TONE_MARKS:
            tone = TONE_MARKS[ch]
        elif ch == "̈":  # diaeresis: u -> v
            if not letters or letters[-1] != "u":
                return None
            letters[-1] = "v"
        elif "a" <= ch <= "z":
            letters.append(ch)
        else:
            return None  # ê, ɡ and other non-pinyin letters
    syllable = "".join(letters)
    # Unihan writes ü after j/q/x/y as u; nü/lü keep the diaeresis.
    if not syllable or not SYLLABLE.match(syllable):
        return None
    return syllable + tone


def split_readings(value: str) -> list[str]:
    """Readings out of a Unihan field value (kMandarin, kXHC1983, kHanyuPinyin, kTGHZ2013)."""
    out = []
    for token in value.split():
        token = token.rsplit(":", 1)[-1]
        out.extend(token.split(","))
    return out


def load_readings(path: Path) -> dict[str, dict[str, float]]:
    """character -> {syllable+tone: share}, shares sum to 1."""
    fields: dict[str, dict[str, str]] = defaultdict(dict)
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            code, field, value = line.rstrip("\n").split("\t", 2)
            if field in ("kMandarin", "kHanyuPinlu", "kXHC1983", "kTGHZ2013", "kHanyuPinyin"):
                fields[chr(int(code[2:], 16))][field] = value

    result: dict[str, dict[str, float]] = {}
    for char, f in fields.items():
        shares: dict[str, float] = {}

        def add(reading: str, share: float) -> None:
            r = normalize_syllable(reading)
            if r:
                shares[r] = max(shares.get(r, 0.0), share)

        pinlu = {}
        for token in f.get("kHanyuPinlu", "").split():
            m = re.match(r"^(.+)\((\d+)\)$", token)
            if m:
                pinlu[m.group(1)] = int(m.group(2))
        if pinlu:
            total = sum(pinlu.values())
            for reading, count in pinlu.items():
                add(reading, 0.95 * count / total)
            for field in ("kMandarin", "kXHC1983", "kTGHZ2013", "kHanyuPinyin"):
                for reading in split_readings(f.get(field, "")):
                    add(reading, 0.01)
        else:
            primary = f.get("kMandarin", "").split()
            for i, reading in enumerate(primary):
                add(reading, PRIMARY_SHARE if i == 0 else SECOND_SHARE)
            for field in ("kXHC1983", "kTGHZ2013", "kHanyuPinyin"):
                for reading in split_readings(f.get(field, "")):
                    add(reading, REST_SHARE if shares else PRIMARY_SHARE)
        total = sum(shares.values())
        if total:
            result[char] = {r: s / total for r, s in shares.items()}
    return result


def load_variants(path: Path) -> dict[str, list[str]]:
    """character -> same-word variants (kZVariant, kTraditionalVariant, kSimplifiedVariant)."""
    result: dict[str, list[str]] = defaultdict(list)
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            code, field, value = line.rstrip("\n").split("\t", 2)
            if field not in ("kZVariant", "kTraditionalVariant", "kSimplifiedVariant"):
                continue
            for token in value.split():
                other = token.split("<")[0]
                if other.startswith("U+"):
                    result[chr(int(code[2:], 16))].append(chr(int(other[2:], 16)))
    return result


def load_corpus(path: Path) -> tuple[dict[str, int], dict[str, int]]:
    """Classical sentences -> (character counts, counts of cohesive 2-4 character words).

    There is no word segmentation for classical Chinese, so words are n-grams that occur often
    enough and whose every adjacent pair is cohesive (the pair is a large share of the uses of
    the rarer of its two characters). That keeps 天下 and 諸侯 and drops 之者.
    """
    seen: set[str] = set()
    chars: dict[str, int] = defaultdict(int)
    runs: list[str] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            text = json.loads(line).get("语料文本", "")
            if not text or text in seen:
                continue
            seen.add(text)
            for run in HAN_RUN.findall(text):
                runs.append(run)
                for c in run:
                    chars[c] += 1
    grams: dict[int, dict[str, int]] = {n: defaultdict(int) for n in (2, 3, 4)}
    for run in runs:
        for n in grams:
            for i in range(len(run) - n + 1):
                grams[n][run[i:i + n]] += 1
    words: dict[str, int] = {}
    for n, counts in grams.items():
        for gram, count in counts.items():
            if count < CORPUS_MIN_COUNT[n]:
                continue
            if all(grams[2][gram[i:i + 2]] / min(chars[gram[i]], chars[gram[i + 1]]) >= CORPUS_COHESION
                   for i in range(n - 1)):
                words[gram] = count
    return dict(chars), words


def load_essay(path: Path) -> tuple[dict[str, int], list[tuple[str, int]]]:
    chars: dict[str, int] = {}
    words: list[tuple[str, int]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 2 or not parts[1].isdigit():
                continue
            text, weight = parts[0], int(parts[1])
            if len(text) == 1:
                chars[text] = weight
            else:
                words.append((text, weight))
    return chars, words


class SealIndex:
    """Same lookup rules as createIndex()/tokenize() in OpenSmallSealConverter's convert.ts."""

    def __init__(self) -> None:
        seal_map = json.loads((DATA / "seal-map.json").read_text(encoding="utf-8"))
        variants = json.loads((DATA / "seal-variants.json").read_text(encoding="utf-8"))["map"]
        forms = json.loads((DATA / "original-forms.json").read_text(encoding="utf-8"))
        self.first: int = seal_map["first"]
        self.mcjk: list[int] = seal_map["mcjk"]
        last = self.first + len(self.mcjk) - 1

        self.seals: dict[str, list[int]] = defaultdict(list)
        for i, modern in enumerate(self.mcjk):
            if modern:
                self.seals[chr(modern)].append(self.first + i)
        # kSEAL_MCJK stays authoritative when it already covers the character.
        for char, seals in variants.items():
            valid = [s for s in seals if self.first <= s <= last and self.mcjk[s - self.first]]
            if valid and char not in self.seals:
                self.seals[char] = valid

        # Shuowen headwords for characters without a seal; "original" wins over "simplified".
        self.substitutes: dict[str, list[str]] = {}
        for kind in ("original", "simplified"):
            for char, headwords in forms.get(kind, {}).items():
                if char not in self.substitutes:
                    self.substitutes[char] = [h for h in headwords if len(h) == 1 and h != char]

    def lookup(self, char: str) -> tuple[list[int], bool] | None:
        """(seal code points, via_substitute) or None."""
        if char in self.seals:
            return self.seals[char], False
        for candidate in self.substitutes.get(char, []):
            if candidate in self.seals:
                return self.seals[candidate], True
        return None

    def typeable(self) -> list[str]:
        return sorted((c for c in set(self.seals) | set(self.substitutes) if len(c) == 1), key=ord)

    def first_seal(self, char: str) -> str | None:
        found = self.lookup(char)
        return chr(found[0][0]) if found else None


def build(args: argparse.Namespace) -> int:
    index = SealIndex()
    unihan_dir = Path(args.unihan)
    readings = load_readings(unihan_dir / "Unihan_Readings.txt")
    variants = load_variants(unihan_dir / "Unihan_Variants.txt")
    borrowed: set[str] = set()

    def readings_of(char: str) -> dict[str, float] | None:
        """Own readings, else those of a same-word variant (rare forms such as 𠄞)."""
        if char in readings:
            return readings[char]
        for other in variants.get(char, []):
            if other in readings:
                borrowed.add(char)
                return readings[other]
        return None

    essay_chars, essay_words = load_essay(Path(args.essay))
    corpus_chars, corpus_words = load_corpus(Path(args.corpus)) if args.corpus else ({}, {})

    # (seal, syllable) -> weight, and seal -> best (score, modern char) for the candidate hint
    entries: dict[tuple[str, str], float] = defaultdict(float)
    hint: dict[str, tuple[tuple, str]] = {}
    no_reading: list[str] = []

    for char in index.typeable():
        found = index.lookup(char)
        if not found:
            continue
        seals, via_substitute = found
        freq = essay_chars.get(char, 0) + CORPUS_CHAR_SCALE * corpus_chars.get(char, 0)
        for rank, seal_cp in enumerate(seals):
            seal = chr(seal_cp)
            score = (0 if not via_substitute else 1, rank, -freq, ord(char))
            if seal not in hint or score < hint[seal][0]:
                hint[seal] = (score, char)
        shares = readings_of(char)
        if not shares:
            if not via_substitute:
                no_reading.append(char)
            continue
        base = max(freq, 1) * (SUBSTITUTE_FACTOR if via_substitute else 1.0)
        for rank, seal_cp in enumerate(seals):
            factor = 1.0 if rank == 0 else EXTRA_VARIANT_FACTOR
            for syllable, share in shares.items():
                entries[(chr(seal_cp), syllable)] += base * share * factor

    # Seals whose modern equivalent is the only way to reach them still get a hint.
    for i, modern in enumerate(index.mcjk):
        seal = chr(index.first + i)
        if modern and seal not in hint:
            hint[seal] = ((2,), chr(modern))

    reachable = {seal for seal, _ in entries}
    all_seals = {chr(index.first + i) for i, m in enumerate(index.mcjk) if m}
    unreachable = sorted(all_seals - reachable)

    OUT.mkdir(exist_ok=True)
    (OUT / "opencc").mkdir(exist_ok=True)

    # ---- dictionary
    lines = [
        "# Rime dictionary: Small Seal (小篆), Unicode 18.0 block U+3D000-U+3FC3F",
        "# encoding: utf-8",
        "#",
        "# Generated by scripts/build_dict.py, do not edit by hand.",
        "# Weights derive from rime-essay (LGPL-3.0, https://github.com/rime/rime-essay):",
        "# this file is distributed under the LGPL-3.0, see NOTICE.",
        "# Codes are pinyin with a tone digit (5 = neutral); the schemas derive toneless",
        "# pinyin and bopomofo from them. Phrases come from small_seal_essay.txt.",
        "",
        "---",
        "name: small_seal",
        'version: "%s"' % args.version,
        "sort: by_weight",
        "use_preset_vocabulary: true",
        "vocabulary: small_seal_essay",
        "max_phrase_length: %d" % MAX_PHRASE_LEN,
        "min_phrase_weight: %d" % MIN_PHRASE_WEIGHT,
        "...",
        "",
    ]
    for (seal, syllable), weight in sorted(entries.items(), key=lambda kv: (ord(kv[0][0]), kv[0][1])):
        lines.append("%s\t%s\t%d" % (seal, syllable, max(1, round(weight))))
    (OUT / "small_seal.dict.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- phrases (preset vocabulary), converted to seal characters
    phrases = 0
    with (OUT / "small_seal_essay.txt").open("w", encoding="utf-8") as f:
        merged = {w: x for w, x in essay_words if x >= MIN_PHRASE_WEIGHT and len(w) <= MAX_PHRASE_LEN}
        for word, count in corpus_words.items():
            merged[word] = merged.get(word, 0) + CORPUS_PHRASE_SCALE * count
        for word, weight in merged.items():
            seals = []
            for char in word:
                s = index.first_seal(char)
                if s is None or readings_of(char) is None:
                    break
                seals.append(s)
            else:
                f.write("%s\t%d\n" % ("".join(seals), weight))
                phrases += 1

    # ---- seal -> modern character, for the candidate comment
    with (OUT / "opencc" / "small_seal_modern.txt").open("w", encoding="utf-8") as f:
        for seal in sorted(hint, key=ord):
            if hint[seal][1] != seal:
                f.write("%s\t%s\n" % (seal, hint[seal][1]))
    (OUT / "opencc" / "small_seal_modern.json").write_text(
        json.dumps(
            {
                "name": "Small Seal to modern character",
                "segmentation": {"type": "mmseg", "dict": {"type": "text", "file": "small_seal_modern.txt"}},
                "conversion_chain": [{"dict": {"type": "text", "file": "small_seal_modern.txt"}}],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print("typeable characters: %d (%d borrow a variant's reading, %d have none)" % (len(index.typeable()), len(borrowed), len(no_reading)))
    print("dictionary entries : %d, distinct seals %d of %d with a modern equivalent" % (len(entries), len(reachable), len(all_seals)))
    print("unreachable seals  : %d (no typeable character has a reading)" % len(unreachable))
    print("phrases            : %d" % phrases)
    if args.report:
        Path(args.report).write_text(
            "no reading:\n" + "".join(no_reading) + "\n\nunreachable seals (seal=modern):\n"
            + "\n".join("%s=%s U+%X" % (s, chr(index.mcjk[ord(s) - index.first]), ord(s)) for s in unreachable) + "\n",
            encoding="utf-8",
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--unihan", required=True, help="directory with Unihan_Readings.txt and Unihan_Variants.txt (Unicode 18.0)")
    parser.add_argument("--essay", required=True, help="path to rime-essay's essay.txt")
    parser.add_argument("--corpus", help="classical corpus.jsonl (tongjiazi-resources, MIT): adds old words, favours old characters")
    parser.add_argument("--version", default="0.2.0")
    parser.add_argument("--report", help="write a coverage report to this file")
    return build(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
