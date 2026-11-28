# rime-small-seal 小篆輸入方案

用拼音或註音，輸入 Unicode 18.0 的小篆字符（U+3D000–U+3FC3F）。
Type Small Seal characters (Unicode 18.0) with pinyin or bopomofo, as Rime schemas.

| 方案 | id | 輸入 |
|---|---|---|
| 小篆拼音 | `SmallSeal_Pinyin` | 漢語拼音，聲調可省略；`nv`、`lve` 打 ü；`'` 斷音；`zg` 可出「中國」 |
| 小篆註音 | `SmallSeal_Bopomofo` | 注音符號，大千鍵盤；空格、6、3、4、7 為一至五聲，可省略；Shift+A…J 選字 |

字形選擇與 [OpenSmallSealConverter](https://seky443.github.io/OpenSmallSealConverter/) 一致。
字典收 10,431 個小篆字，約 18 萬條詞組（含先秦語料的古漢語詞）。
每個候選旁的 〔 〕 是對應的今字，可用「今字提示」開關關閉。

## 安裝 Install

```sh
./install.sh        # 複製到 ~/Library/Rime（Squirrel）
```

在 `default.custom.yaml` 加入方案，再按 Squirrel 選單的「重新部署」：

```yaml
patch:
  "schema_list/+":
    - schema: SmallSeal_Pinyin
    - schema: SmallSeal_Bopomofo
```

用 Control+` 或 F4 切換方案。

### 手動安裝 Manual install

不用 `install.sh` 時，把 [`rime/`](rime/) 資料夾裡的這 6 個檔案複製到 Rime 的使用者資料夾（`opencc` 是子資料夾）：

| 檔案 | 放到 |
|---|---|
| `SmallSeal_Pinyin.schema.yaml` | 使用者資料夾 |
| `SmallSeal_Bopomofo.schema.yaml` | 使用者資料夾 |
| `small_seal.dict.yaml` | 使用者資料夾 |
| `small_seal_essay.txt` | 使用者資料夾（和字典同一層） |
| `opencc/small_seal_modern.json` | 使用者資料夾的 `opencc/` |
| `opencc/small_seal_modern.txt` | 使用者資料夾的 `opencc/` |

Rime 的使用者資料夾：

| 輸入法 | 位置 |
|---|---|
| macOS 鼠鬚管 Squirrel | `~/Library/Rime` |
| Windows 小狼毫 Weasel | `%APPDATA%\Rime` |
| Linux ibus-rime | `~/.config/ibus/rime` |
| Linux fcitx5-rime | `~/.local/share/fcitx5/rime` |
| Android 同文 Trime | `/sdcard/rime` |

複製後照上面加入 `schema_list`，再重新部署。`install.sh` 也可以指定資料夾：`./install.sh ~/.config/ibus/rime`。

## 看不到小篆字？

多數系統還沒有小篆區的字體，候選窗裡的小篆字會是方框，但輸出的文字是正確的。
用 `tools/seal-preview.html` 測試：在輸入框打字，預覽區會用崇羲篆體畫出來
（開不了字體時改用 `python3 -m http.server -d tools 8000`）。

## 更多

開發、重建字典、測試：見 [DEVELOPMENT.md](DEVELOPMENT.md)。資料來源與授權：見 [NOTICE](NOTICE)。

## 授權 License

程式碼與方案檔為 [MIT](LICENSE)。字典 `small_seal.dict.yaml` 與詞組檔 `small_seal_essay.txt` 衍生自 rime-essay，為 LGPL-3.0。資料與字體沿用各自的授權，見 [NOTICE](NOTICE)。
