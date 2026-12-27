# TODO

## 1. 每個遊戲都統計 template 命中次數

目的：長時間執行後，找出過時或錯誤的 template。

現有的 `candy_crush_adb.log` 只記「命中幾次」，有三個不足：

- 沒命中過的 template 根本不會出現在檔案裡，看不到「0」。
- 規則由上往下比對，前面命中後，後面就不會檢查。**「檢查 0 次」和「檢查 5 萬次、命中 0 次」意義不同**，只有後者代表可能過時。
- 換圖後次數還會累加在舊圖上。

做法：

- [ ] 在 `Vision.find_template_from_screen` 統一記錄，所有遊戲自動適用。
- [ ] 每個 template 記錄：檢查次數、命中次數、歷來最高分數、最後命中時間、圖檔雜湊值（換圖就重新計算）。
- [ ] 最高分數可區分原因：0.80 左右多半是圖稍微過時或位置偏移；0.3 是畫面從沒出現過。
- [ ] 存成 `stats/<遊戲>/<設定檔>.json`（不進 git）。定時存檔並先寫暫存檔再取代，避免當掉時遺失。
- [ ] 加入 `python -m autoplay stats <遊戲>`，列出：
  - 可能過時：檢查很多次、命中 0 次
  - 接近門檻：最高分 0.70–0.85，建議重新截圖
  - 從未檢查：被前面的規則擋住，或該畫面沒出現
- [ ] 匯入 `candy_crush_adb.log` 的舊數字後停用該檔。

## 2. 提速

目標是把「每一輪的程式額外耗時」降到原本的 1/10～1/100。**每小時能打幾場**則受遊戲動畫和伺服器限制，不會等比例提升。

2026-12-27 在這台電腦離線量測（截圖一列來自 `刷關_terry` 實跑）：

| 項目 | 耗時 | 可改成 |
|---|---|---|
| 固定等待 `sleep` | 每次 500–10000 ms | 見 2a |
| 截圖 `adb screencap -p` | 模擬器實跑約 300–650 ms（三星手機的舊註解記載約 2100 ms） | 見 2b |
| 解碼 PNG | 14 ms | 原始像素轉換 0.6 ms |
| 啟動一次 adb（每次點擊） | 34 ms，另加裝置端 `input` 的時間 | 見 2c |
| Candy Crush 找圖，89 張全螢幕 | 323 ms | 見 2d |
| 神魔找圖，34 張限定範圍 | 共 6 ms | 已足夠快 |
| 神魔找圖，7 張全螢幕 | 25 ms | 見 2d |
| 載入全部 5317 張卡片圖 | 0.9 s，舊腳本會載入兩次 | 只載入需要的卡 |

依效益排序：

- [ ] **先量測**：在 `GameRunner` 記錄每輪的截圖、比對、點擊、等待時間，並用模擬器跑出基準。
- [ ] **2a. 用「等畫面變化」取代固定 `sleep`**：點擊後持續截圖，直到按鈕消失或下一個畫面出現，並設逾時上限。目前等待時間佔最多，但要先完成 2b 才划算。
- [ ] **2b. 換截圖方式**，依序嘗試，介面都只要「回傳一張 BGR 圖」，換掉 `DeviceShell.screencap` 即可：
  1. `adb exec-out screencap`（不加 `-p`）：改動最小，省去 PNG 壓縮與解碼，實體手機也能用。先當作保底。
  2. LDPlayer 內建的 `ldopengl64.dll`：直接讀模擬器畫面，不經過 adb。已確認本機的 9.5.31 版有匯出 `CreateScreenShotInstance`，但官方文件查不到參數，需要實測。只支援雷電。
  3. scrcpy 影像串流：實體手機也快，但畫面有壓縮失真，可能要調低比對門檻，且多一個相依套件。
  - 不建議擷取 Windows 視窗：視窗縮放、遮住或最小化都會影響結果。
- [ ] **2c. 點擊改用常駐連線**：保持一個 `adb shell`，或用 minitouch／scrcpy 控制通道，不必每次啟動程式。
- [ ] **2d. 縮小搜尋範圍**：同一顆按鈕的範圍搜尋比全螢幕快約 20 倍（0.18 ms 對 3.5 ms）。可用第 1 項的統計記錄命中位置，再填入 `templates.toml`。
- [ ] **2e. 其他**：畫面沒變就跳過比對；上次命中的規則後面通常接哪一條，就先檢查那一條。

## 3. 搬移

- [ ] 神魔：下次打討伐戰時實跑 `討伐戰_阿賴耶識`、`討伐戰_莫里亞蒂`（舊腳本已封存）。
- [x] 神魔：實跑驗證空轉（符石有移動、敵人 CD 減 1）與盜賊基斯解除技能束縛。
- [x] 神魔：天空龍的「隊長技能 2 → 空轉 → 鋼多拉技能 1」實戰觸發兩次，都過關。
- [x] 神魔：「戰鬥尚未結束」按「繼續」→ 打完 → 換日的一連串畫面 → 走回討伐戰 → 再打 2 場，全程實跑通過。換日的畫面在接續的戰鬥結束後也會出現。
- [ ] 神魔：簽到獎賞、BONUS STAGE 只用截圖測過，等真正換日時才會出現。
- [ ] 神魔：公會任務、刷關還不會從主畫面自己走回關卡（討伐戰會）。
- [ ] 神魔：自動篩選戰友還沒在實戰觸發過；任務進不去時的等待與刷新各自實測過，但每 10 秒刷新、滿 10 分鐘暫停還沒觸發過。
- [ ] 神魔：戰死的規則還沒在實戰觸發過（2026-12-28 連跑 23 場都過關）。一般戰鬥停住等使用者；討伐戰退出、等待後再挑戰，連續輸 3 次才停住。只看過超時的失敗畫面，血量歸零的可能不同。
- [ ] 神魔：合體技選單還沒有截圖，遇到時存一張加進測試。
- [ ] 神魔：把 `CardScreenAnalyzer.test_*` 改名，避免和測試混淆。
- [x] 貓戰：`cats battle` 實跑過關 4 場，並在戰敗時擋下花貓罐頭的視窗。
- [x] 貓戰：`cats expedition` 連跑 4 輪；點擊改為按住 100 毫秒，並忽略被視窗擋住的按鈕。
- [ ] 貓戰：`cats battle` 改成按住後實跑過關 1 場；出貓的漏點率還沒量過（便宜的貓約 2 秒就冷卻完，要點完立刻截圖才量得到）。
- [x] 貓戰：實跑 F10 開啟喵力達A，用掉 1 個後繼續下一關；再按 F10 關閉後會暫停。
- [x] 貓戰：體力不足時用的是首領旗，不是貓罐頭，會自動按「是」（已補截圖測試）。
- [ ] 貓戰：優先順序改成可以填角色名稱，換隊伍就不用重新數格子。
- [x] Candy Crush 搬到 `autoplay/games/candy_crush/`，並移除 `script_kit.py`、`utils.py`、`core/legacy.py`。
- [ ] Candy Crush：`candy play` 實跑一次，同時收集新的截圖來補測試。

## 4. 確認單技能是否真的發動

現況（`Farm._use_skill`）：沒有選單的技能，點到卡片不再是可用狀態為止。因此**可以連開很多次的技能會被一直點**，例如能開 12 次就會點 12 次。目前的隊伍都不會遇到，不急。

`toggle = true` 看的是卡片右上角的雙劍，只代表「開著、再點會關掉」的技能，和敵人左側的增益列無關。

沒有單一可靠的訊號：增益列不一定會變多，有些技能沒有增益，有些反而會清掉增益。所以分層判斷，**任一項有變化就算成功**：

1. 增益列**有任何改變**（變多、變少、換圖都算），不要只看變多。
2. 6×5 盤面的符石改變（轉珠類）。
3. 卡片從可用變成不可用（目前的做法）。

- [ ] 點之前先確認畫面靜止（連續兩張截圖的盤面相同），否則動畫也會被當成改變。
- [ ] 以上都沒變化時無法分辨「沒點到」和「發動了但看不出來」，用設定檔的 `max_taps` 當保底，最多點幾次就往下走。
- [ ] 失敗時多開一次的代價，和少開一次的代價不同，由設定檔決定，預設寧可多點。

## 5. 轉珠（tos_auto_play）

[tos_auto_play](https://github.com/BennyWang1007/tos_auto_play) 可以辨識盤面並自動轉珠。目前沒有腳本需要它。

在 tos_auto_play 那邊：

- [ ] 筆電 `D:\project\tos_auto_play` 和 GitHub 同步，未 commit 的只有註解掉一行 import 和空的 `__init__.py`。但有些原始碼被 `.gitignore` 排除，只存在筆電：`util/animation.py`、`c++/main.cpp`、`c++/bench_mark.cpp`、`test_*.py`，要留的先加進版控。
- [ ] repo 名維持 `tos_auto_play`，套件改用 src 結構並取名 `tos_solver`（它做的是解盤面，也不會和這邊的 `autoplay` 混淆）：

  | 現在 | 改成 |
  |---|---|
  | `tosgame/`（`TosGame`、`Runes`、`MoveDir`） | `src/tos_solver/game/` |
  | `util/read_board.py`、`effect/` | `src/tos_solver/vision/` |
  | `routing/route_planning_c.py` | `src/tos_solver/solver.py` |
  | `util/utils.py`、`util/events.py` 的 adb 部分 | `src/tos_solver/device.py`，只有自己的指令會用到 |
  | `main/play_once.py`、`auto_play.py` | `src/tos_solver/__main__.py` |
  | `templates/`、`config.ini` | `src/tos_solver/data/`，用套件路徑讀取，不依賴目前資料夾 |

- [ ] 公開介面只要這些，輸入輸出都不碰 adb，才能用截圖測試：

  ```python
  from tos_solver import read_board, solve, is_available

  board = read_board(screen, top_left=(0, 770), rune_size=150)   # 有不認得的符石時回傳 None
  route = solve(board, effort="mid")                             # [(欄, 列), ...]，和現有的 grid_to_coords 相同
  is_available()                                                 # get_route 執行檔是否已編譯
  ```

- [ ] 加 `pyproject.toml`、指令 `tos-solver`；編譯改成 `python -m tos_solver.build`，找不到執行檔時要說明怎麼編譯。
- [ ] 選一個授權（目前沒有 LICENSE 檔）。

在這邊：

- [ ] `git submodule add https://github.com/BennyWang1007/tos_auto_play third_party/tos_auto_play`，再 `pip install -e third_party/tos_auto_play`。
- [ ] `pyproject.toml` 加選用套件 `solver`；`farm.py` 只在設定檔有 `solve_board = true` 時才 import，其他人不裝也能用。
- [ ] 拖曳沿用現有的 `ScriptTool.move_route`。
