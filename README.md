# emulator-autoplay

用截圖辨識自動遊玩模擬器中的手機遊戲。

```powershell
python -m pip install -e ".[dev]"                  # 安裝套件；用 uv 的話是 uv sync --extra dev
python main.py                                     # 從這裡開始：開視窗，左上角的三橫線選遊戲（神魔、雷霆戰機）；先安裝：pip install -e ".[gui]"，加 gui --browser 則用瀏覽器
python -m autoplay.games.tos.sync_assets           # 從模擬器更新神魔卡圖，只處理新檔
python -m autoplay.games.tos.card_names            # 從遊戲資源更新角色名稱與 id 的對應表 card_names.json
python -m autoplay tos                             # 列出神魔的設定檔
python -m autoplay tos 刷關_terry --max-plays 50   # F8 暫停／繼續，F9 結束
python -m autoplay tos 討伐戰_天空龍_20261227 --max-plays 64 --max-potions 8
python -m autoplay tos --team                      # 顯示戰鬥中隊伍的角色 id、名稱、技能能不能用
python -m autoplay cats battle                      # 貓戰自動出貓，F7 開關出貓；F10 開關喵力達A（預設開，加 --no-use-catamin 就不用）
python -m autoplay cats expedition                  # 加碼多多探險隊
python -m autoplay cats team                        # 顯示目前隊伍的角色、等階、價格
python -m autoplay thunder --stage 39 --max-plays 25  # 雷霆戰機：重複刷同一關（1–72），會自己捲動地圖找到那一關，--max-plays 0 刷到沒體力；--use-ads、--use-diamonds 沒體力時用廣告、鑽石恢復
python -m autoplay candy play                       # Candy Crush 自動過關
python -m autoplay candy board                      # 顯示目前盤面與下一步
python -m pytest                                   # 離線測試，不需要模擬器
```

- `autoplay/core/`：所有遊戲共用的截圖、辨識、點擊與主迴圈
- `autoplay.exe`：不用裝 Python 套件的視窗版，要放在專案根目錄（會讀這裡的卡圖與設定檔），也需要 `adb`。程式碼或圖片有改就要重建，只改 `profiles/` 不用：

  ```powershell
  python -m pip install -e ".[gui,exe]"
  python -m PyInstaller autoplay.spec --distpath . --workpath output/exe/build
  ```

- `autoplay/gui/`：神魔與雷霆戰機的操作頁面，要加遊戲就寫在 `games.py`，只有這台電腦連得到；「存下畫面」會存到 `screenshots/captures/`，每次執行的場次與時長自動存到 `output/runs/`
- `autoplay/games/<遊戲>/`：各遊戲的規則、圖片（`assets/templates.toml`）與設定檔（`profiles/`）
- 設定檔命名：`<關卡類型>_<隊伍>.toml`，同關卡同隊伍有多個版本時才加日期
- 技能設定：`choose` 是點頭像後要選的方塊，直接發動的技能不用填。遊戲設定的「技能確認」要**關閉**，不然只有一個技能的卡也會跳出確認選單（目前不支援）

  | 選單 | `"top"` | `"middle"` | `"bottom"` |
  |---|---|---|---|
  | 兩個技能 | 技能一 | – | 技能二 |
  | 組合技 + 一個技能 | 組合技 | – | 技能一 |
  | 組合技 + 兩個技能 | 組合技 | 技能一 | 技能二 |

- 組合技會插在原有技能的最上方，所以同一張卡的技能一可能是 `"top"`，也可能是 `"middle"`，要看當下組合技有沒有出現
- 技能發動後還要選符石時，依後面接的畫面填其中一個，依序填要選的符石，可以重複：
  - **技能-點擊符石**（點盤面上的符石）：`tap_runes = [[0, 0], [5, 4]]`，填 `[欄, 列]`，左上角是 `[0, 0]`
  - **技能-元素法陣**（六種符石圍成一圈）：`element_circle = ["water", "fire", "earth", "light", "dark", "heart"]`
  - 要選幾顆以畫面為準：填太少會重複最後一顆，填太多會提早停，兩種都會顯示警告
  - 其他要點的位置用 `taps = [[450, 670]]`，填螢幕座標
- 開技能後會換卡圖的角色，新圖是另一個 id（60000 以上），要加進 `CardScreenAnalyzer.OTHER_LOOKS` 才認得出是同一位
- 名詞：**組合技**是選單多出一個技能；**合體**是開技能後兩個角色合成一張卡；**吞併**是開技能後吃掉右方的角色，數量固定或用滑動決定。合體、吞併後佔多格的卡認得出來；吞併要手動滑動選數量的還不支援。設定檔用合體後那張卡的名稱，位置以最左邊那格為準

- 不填 `slot` 會自動找隊員位置；同一張卡有多張時用 `copy` 指定由左數來第幾張
- 技能之間要空轉一次時，加一個只有 `move = [[0, 0], [0, 1]]` 的 `[[skills]]`
- `coleader_filter = ["dark", "dragon"]`：清單上找不到戰友時，用這些屬性、種族篩選，再往下滑找
- `leader`：進關前會核對隊長、技能要用的卡和戰友，不符就停止，不會進關
- `[unlock]`：技能被敵人束縛（鎖鍊）時，一直點這張卡直到解開；鎖住時認不出卡片，所以一定要填 `slot`
- 卡圖放在 `tos_assets/`、截圖放在 `screenshots/`；要改位置就複製 `config.example.toml` 為 `config.local.toml` 再修改
- 測試截圖要先遮蔽個資才能放進 `tests/fixtures/`，流程見 [tools/censor/README.md](tools/censor/README.md)
- 舊腳本封存在 `archive/`，待辦事項見 [TODO.md](TODO.md)
