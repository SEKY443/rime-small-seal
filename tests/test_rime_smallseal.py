"""Tests for the dictionary builder and the schemas. Run: python3 -m unittest discover tests"""

import importlib.util
import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_dict", ROOT / "scripts" / "build_dict.py")
build_dict = importlib.util.module_from_spec(spec)
sys.modules["build_dict"] = build_dict
spec.loader.exec_module(build_dict)

SEAL_FIRST, SEAL_LAST = 0x3D000, 0x3FC3F


def load_dict_entries():
    entries = []
    in_body = False
    for line in (ROOT / "rime" / "small_seal.dict.yaml").read_text(encoding="utf-8").splitlines():
        if line == "...":
            in_body = True
        elif in_body and line:
            entries.append(line.split("\t"))
    return entries


class NormalizeSyllable(unittest.TestCase):
    def test_tones_and_umlaut(self):
        cases = {
            "zhōng": "zhong1", "le": "le5", "lǜ": "lv4", "nǚ": "nv3", "lüè": "lve4",
            "xíng": "xing2", "yuè": "yue4", "ér": "er2", "jū": "ju1", "wǒ": "wo3",
        }
        for text, expected in cases.items():
            self.assertEqual(build_dict.normalize_syllable(text), expected, text)

    def test_rejects_non_pinyin(self):
        for text in ["ê", "ḿ", "ǹg", "hm", "", "abc", "ế"]:
            self.assertIsNone(build_dict.normalize_syllable(text), text)

    def test_split_readings(self):
        self.assertEqual(build_dict.split_readings("10028.100:zhōng,zhòng"), ["zhōng", "zhòng"])
        self.assertEqual(build_dict.split_readings("223.010,223.020:liǎo 212.080:le"), ["liǎo", "le"])


class Corpus(unittest.TestCase):
    def test_load_corpus(self):
        import json
        import tempfile
        suffix = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"
        lines = ["天下之者。", "天下之者。", "天下大亂。", "之者而不。"]       # the first one twice
        lines += ["天下有道" + c + "。" for c in suffix[:5]] + ["而不能之" + c + "。" for c in suffix[:5]]
        lines += ["不可之者" + c + "。" for c in suffix[:2]]
        lines += ["之乎" + c + "。" for c in suffix] + ["者也" + c + "。" for c in suffix]   # 之 and 者 are common everywhere
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "corpus.jsonl"
            path.write_text("\n".join(json.dumps({"语料文本": t}, ensure_ascii=False) for t in lines), encoding="utf-8")
            chars, words = build_dict.load_corpus(path)
        self.assertEqual(chars["天"], 7)           # the duplicated sentence is counted once
        self.assertIn("天下", words)
        self.assertNotIn("之者", words)            # frequent but not cohesive: 之 is everywhere
        self.assertNotIn("不可", words)            # below the minimum count


class Dictionary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = load_dict_entries()

    def test_entries_are_well_formed(self):
        seen = set()
        for entry in self.entries:
            self.assertEqual(len(entry), 3, entry)
            seal, code, weight = entry
            self.assertEqual(len(seal), 1, entry)
            self.assertTrue(SEAL_FIRST <= ord(seal) <= SEAL_LAST, entry)
            self.assertRegex(code, r"^[a-z]+[1-5]$")
            self.assertGreaterEqual(int(weight), 1)
            self.assertNotIn((seal, code), seen, "duplicate entry")
            seen.add((seal, code))

    def test_known_characters(self):
        entries = {(seal, code) for seal, code, _ in self.entries}
        # 之's seal is listed under a transcribed form; 行 and 女 have several readings or ü.
        index = build_dict.SealIndex()
        for char, code in [("中", "zhong1"), ("之", "zhi1"), ("行", "xing2"), ("行", "hang2"), ("女", "nv3"), ("略", "lve4")]:
            seals, _ = index.lookup(char)
            self.assertIn((chr(seals[0]), code), entries, char)

    def test_phrases_are_seal_strings(self):
        with (ROOT / "rime" / "small_seal_essay.txt").open(encoding="utf-8") as f:
            for n, line in enumerate(f):
                word, weight = line.rstrip("\n").split("\t")
                self.assertGreaterEqual(len(word), 2)
                self.assertTrue(all(SEAL_FIRST <= ord(c) <= SEAL_LAST for c in word), line)
                self.assertGreaterEqual(int(weight), build_dict.MIN_PHRASE_WEIGHT)
                if n > 20000:
                    break

    def test_modern_hint_table(self):
        for line in (ROOT / "rime" / "opencc" / "small_seal_modern.txt").read_text(encoding="utf-8").splitlines():
            seal, modern = line.split("\t")
            self.assertTrue(SEAL_FIRST <= ord(seal) <= SEAL_LAST, line)
            self.assertFalse(SEAL_FIRST <= ord(modern) <= SEAL_LAST, line)


BOPOMOFO = dict(zip("bpmfdtnlgkhjqxZCSrzcsiuvaoeEAIOUMNKGR", "ㄅㄆㄇㄈㄉㄊㄋㄌㄍㄎㄏㄐㄑㄒㄓㄔㄕㄖㄗㄘㄙㄧㄨㄩㄚㄛㄜㄝㄞㄟㄠㄡㄢㄣㄤㄥㄦ"))
# Standard (Dachen) keyboard: bopomofo symbol -> key.
DACHEN = dict(zip("ㄅㄆㄇㄈㄉㄊㄋㄌㄍㄎㄏㄐㄑㄒㄓㄔㄕㄖㄗㄘㄙㄧㄨㄩㄚㄛㄜㄝㄞㄟㄠㄡㄢㄣㄤㄥㄦ",
                  "1qaz2wsxedcrfv5tgbyhnujm8ik,9ol.0p;/-"))
TONE_KEYS = {"1": " ", "2": "6", "3": "3", "4": "4", "5": "7"}

EXPECTED_ZHUYIN = {
    "zhi": "ㄓ", "chi": "ㄔ", "shi": "ㄕ", "ri": "ㄖ", "zi": "ㄗ", "ci": "ㄘ", "si": "ㄙ",
    "yi": "ㄧ", "wu": "ㄨ", "yu": "ㄩ", "a": "ㄚ", "o": "ㄛ", "e": "ㄜ", "ai": "ㄞ", "ei": "ㄟ",
    "ao": "ㄠ", "ou": "ㄡ", "an": "ㄢ", "en": "ㄣ", "ang": "ㄤ", "eng": "ㄥ", "er": "ㄦ",
    "ya": "ㄧㄚ", "ye": "ㄧㄝ", "yao": "ㄧㄠ", "you": "ㄧㄡ", "yan": "ㄧㄢ", "yin": "ㄧㄣ",
    "yang": "ㄧㄤ", "ying": "ㄧㄥ", "yong": "ㄩㄥ", "wa": "ㄨㄚ", "wo": "ㄨㄛ", "wai": "ㄨㄞ",
    "wei": "ㄨㄟ", "wan": "ㄨㄢ", "wen": "ㄨㄣ", "wang": "ㄨㄤ", "weng": "ㄨㄥ", "yue": "ㄩㄝ",
    "yuan": "ㄩㄢ", "yun": "ㄩㄣ", "ju": "ㄐㄩ", "qu": "ㄑㄩ", "xu": "ㄒㄩ", "jue": "ㄐㄩㄝ",
    "juan": "ㄐㄩㄢ", "jun": "ㄐㄩㄣ", "liu": "ㄌㄧㄡ", "gui": "ㄍㄨㄟ", "dun": "ㄉㄨㄣ",
    "zhong": "ㄓㄨㄥ", "xiong": "ㄒㄩㄥ", "lve": "ㄌㄩㄝ", "nv": "ㄋㄩ", "bo": "ㄅㄛ",
    "lian": "ㄌㄧㄢ", "shuang": "ㄕㄨㄤ", "zhuo": "ㄓㄨㄛ", "xin": "ㄒㄧㄣ", "ding": "ㄉㄧㄥ",
    "ni": "ㄋㄧ", "mei": "ㄇㄟ", "hui": "ㄏㄨㄟ", "tuan": "ㄊㄨㄢ", "cun": "ㄘㄨㄣ", "diu": "ㄉㄧㄡ",
}


def zhuyin_rules():
    schema = yaml.safe_load((ROOT / "rime" / "SmallSeal_Bopomofo.schema.yaml").read_text(encoding="utf-8"))
    return schema["speller"]["algebra"]


def apply_rules(rules, spelling):
    """Minimal simulation of Rime's xform/derive/xlit on one spelling; returns all resulting forms."""
    forms = [spelling]
    for rule in rules:
        if rule.startswith("xlit"):
            sep = rule[4]
            _, src, dst, _ = rule.split(sep)
            table = dict(zip(src, dst))
            forms = ["".join(table.get(c, c) for c in f) for f in forms]
            continue
        kind, pattern, repl, _ = rule.split("/")
        repl = re.sub(r"\$(\d)", r"\\\1", repl)
        if kind == "xform":
            forms = [re.sub(pattern, repl, f) for f in forms]
        elif kind == "derive":
            forms = forms + [re.sub(pattern, repl, f) for f in forms if re.search(pattern, f)]
        elif kind == "abbrev":
            forms = forms + [re.sub(pattern, repl, f) for f in forms if re.search(pattern, f)]
    return forms


class ZhuyinSchema(unittest.TestCase):
    def test_dachen_keyboard(self):
        rules = zhuyin_rules()
        xlit = rules[-1]
        sep = xlit[4]
        _, src, dst, _ = xlit.split(sep)
        table = dict(zip(src, dst))
        for letter, symbol in BOPOMOFO.items():
            self.assertEqual(table[letter], DACHEN[symbol], symbol)
        for tone, key in TONE_KEYS.items():
            self.assertEqual(table[tone], key, tone)

    def test_known_syllables(self):
        rules = zhuyin_rules()
        for pinyin, expected in EXPECTED_ZHUYIN.items():
            keys = "".join(DACHEN[s] for s in expected)
            forms = apply_rules(rules, pinyin + "1")
            self.assertIn(keys + " ", forms, pinyin)      # with tone 1 (space)
            self.assertIn(keys, forms, pinyin)            # toneless
            forms4 = apply_rules(rules, pinyin + "4")
            self.assertIn(keys + "4", forms4, pinyin)

    def test_every_dictionary_syllable_is_valid_bopomofo(self):
        rules = zhuyin_rules()[:-1]  # stop before the key mapping, keep letters
        syllables = {code for _, code, _ in load_dict_entries()}
        shape = re.compile(r"^(?:[bpmfdtnlgkhjqxZCSrzcs])?[iuv]?[aoeEAIOUMNKGR]?\d$")
        for code in syllables:
            letters = apply_rules(rules, code)[0]
            self.assertRegex(letters, shape, code)
            self.assertTrue(re.sub(r"\d", "", letters), code)


class PinyinSchema(unittest.TestCase):
    def test_algebra_spellings(self):
        schema = yaml.safe_load((ROOT / "rime" / "SmallSeal_Pinyin.schema.yaml").read_text(encoding="utf-8"))
        forms = apply_rules(schema["speller"]["algebra"], "lve4")
        for expected in ("lve", "lue", "l"):
            self.assertIn(expected, forms)
        self.assertIn("jv", apply_rules(schema["speller"]["algebra"], "ju1"))
        self.assertIn("zh", apply_rules(schema["speller"]["algebra"], "zhong1"))

    def test_prisms_differ(self):
        prisms = set()
        for name in ("Pinyin", "Bopomofo"):
            schema = yaml.safe_load((ROOT / "rime" / f"SmallSeal_{name}.schema.yaml").read_text(encoding="utf-8"))
            self.assertEqual(schema["schema"]["schema_id"], f"SmallSeal_{name}")
            self.assertEqual(schema["translator"]["dictionary"], "small_seal")
            prisms.add(schema["translator"]["prism"])
        self.assertEqual(len(prisms), 2)


class PreviewPage(unittest.TestCase):
    def test_map_covers_most_seals(self):
        html = (ROOT / "tools" / "seal-preview.html").read_text(encoding="utf-8")
        match = re.search(r"const MAP = (\[[0-9,]*\]);", html)
        self.assertIsNotNone(match)
        table = __import__("json").loads(match.group(1))
        index = build_dict.SealIndex()
        self.assertEqual(len(table), len(index.mcjk))
        self.assertGreater(sum(1 for m in table if m), 10000)
        for i, m in enumerate(table):
            if m:
                self.assertFalse(SEAL_FIRST <= m <= SEAL_LAST)
                self.assertTrue(index.mcjk[i], "mapped a code point that has no kSEAL_MCJK")


if __name__ == "__main__":
    unittest.main()
