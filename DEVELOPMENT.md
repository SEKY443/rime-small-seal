# Development

Notes for rebuilding and testing rime-small-seal. For installing and using it, see README.md.

## Test page (see the seal shapes now)

`tools/seal-preview.html` is a local page for trying the input method without a seal font.
Open it, switch to a seal schema and type into the box: each seal character is replaced by its
modern equivalent and drawn with the Chong Xi font in the preview (horizontal or vertical),
with buttons to copy the seal text or the modern text. About 92% of the seal characters
(10,375 of 11,328) have a drawable stand-in; the rest are marked with a red box.

```sh
open tools/seal-preview.html          # if the font does not load from file://, serve it:
python3 -m http.server -d tools 8000  # then open http://127.0.0.1:8000/seal-preview.html
python3 scripts/build_preview.py      # regenerate the page (needs: pip install fonttools)
```

## Fonts

Few systems have a font for the Small Seal block yet, so the seal characters themselves may show
as boxes in the candidate window and in documents; the text is still correct. The modern
character in the comment always shows. To see the comment in a seal style, install the Chong Xi
Small Seal font (崇羲篆體, which maps modern characters to seal glyphs; see the
[OpenSmallSealConverter](https://seky443.github.io/OpenSmallSealConverter/) README for the license) and add to `squirrel.custom.yaml`:

```yaml
patch:
  style/comment_font_face: "ChongXiSmallSeal"
```

## Rebuild the dictionary

```sh
curl -O https://www.unicode.org/Public/18.0.0/ucd/Unihan.zip && unzip Unihan.zip -d unihan
python3 scripts/build_dict.py --unihan unihan --essay path/to/essay.txt \
  --corpus path/to/corpus.jsonl --report coverage.txt
```

`--corpus` is optional: the classical sentences of
[tongjiazi-resources](https://github.com/frederick-wang/tongjiazi-resources) (12,000 unique
sentences; `corpus/tongjiazi_corpus.zip`, the password is in that README). Words that recur in them
(天下, 諸侯, 謂之, 陛下 …) are added to the phrases, and characters that occur in old texts rank
higher, so 于, 乎, 兮 come up early for `yu`, `hu`, `xi`.

Unreachable seals (897 of 11,328 with a modern equivalent) are rare forms for which Unihan lists no
Mandarin reading; `--report` lists them.

## Tests

```sh
python3 -m unittest discover tests          # builder, dictionary, algebra of both schemas
scripts/probe.sh SmallSeal_Pinyin zhongguo # compile in a temp dir, query real librime
scripts/probe.sh SmallSeal_Bopomofo '5j/ eji6'
```

`probe.sh` needs Squirrel.app (it uses its `rime_deployer` and librime) and a C compiler.

## Layout

- `rime/` the files to install (generated dictionary, two schemas, `opencc/` hint table)
- `tools/` the test page and the Chong Xi font (unmodified, see NOTICE)
- `data/` seal mapping copied from [OpenSmallSealConverter](https://seky443.github.io/OpenSmallSealConverter/); `scripts/` builders and probe; `tests/`
