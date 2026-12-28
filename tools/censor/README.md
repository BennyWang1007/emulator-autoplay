# 測試截圖的遮蔽流程

`tests/fixtures/tos/` 只放遮蔽過的圖。原圖留在 `screenshots/originals/tos/`，不進 git；之後要辨識金幣等數字時，可以直接用原圖。

## 新增一張截圖

1. 原圖（900×1600）放進 `screenshots/originals/tos/`，檔名就是測試要用的檔名。
2. 在 [censor.py](censor.py) 的 `IMAGES` 加一行，列出它的標籤，例如 `"raid_new.png": ["profile", "stamina"]`。不用遮就寫 `[]`。
3. 執行 `python tools/censor/censor.py`，再看 `output/censor/preview/`，右上角標有用到的標籤。
4. 沒問題就執行 `python tools/censor/censor.py --apply`，只覆蓋有變的測試圖片。PNG 會用無損的最高壓縮存檔。
5. 跑測試，再 commit。

步驟 3 會用 Windows 內建的文字辨識找殘留的名稱、UID、金幣和日期，找到就停下，不會覆蓋。它可能漏看，所以還是要用眼睛確認。

## 標籤

範圍都寫在 `censor.py` 的 `RULES`。

| 標籤 | 用在 |
|---|---|
| `profile` | 最上方有個資的畫面，包含彈窗後面的模糊背景 |
| `stamina` | 下方有體力的畫面 |
| `battle` | 戰鬥中 |
| `team` | 備戰頁；舊版面用 `team_2026_09`、`team_2025` |
| `friend_list`、`friend` | 戰友清單、單一戰友的視窗 |
| `raid_*` | 討伐戰畫面裡的玩家名稱 |
| `bag`、`stock` | 背包格數、魔法石與藥水庫存 |

沒有適合的標籤，或版面改了位置，就在 `RULES` 加一個新的。

## 注意

- 要找的玩家名稱一行一個，寫在 `screenshots/originals/names.txt`。這份檔案也是個資，不進 git。
- `tests/test_censor.py` 會擋下沒登記標籤，或還沒遮的圖。
- 遮蔽前的圖一旦 commit，只覆蓋檔案沒有用，歷史裡還看得到，要改寫歷史才能清掉。
