# 封存

不再維護的舊腳本，只供參考，不能直接執行。

| 檔案 | 不能執行的原因 | 取代它的設定檔 |
|---|---|---|
| `神魔terry.py` | template `terry`、`use_max_potion`、`confirm_card_clicked` 不存在；座標是三星手機的 | `刷關_terry` |
| `神魔公會任務.py` | template `coleader_moriarty`、`use_max_potion`、`confirm_card_clicked`、`terry_activated` 不存在 | 無（莫里亞蒂隊） |
| `terry_auto_play.py` | 2026-12-27 `刷關_terry` 實跑 2 場通過後封存；搬到這裡後 import 路徑已失效 | `刷關_terry` |
| `terry_auto_play_2.py` | 寫法與現在的 `Template` 不相容 | `刷關_terry` |
| `terry_auto_play_samsung.py` | 缺 `for_samsung/` 圖檔 | `刷關_terry` |
| `terry_公會任務_0905.py`、`terry_公會任務_1225.py` | 缺 `for_samsung/` 圖檔 | `公會任務_terry` |
| `terry_公會任務_20251227_simulator.py`、`terry_公會任務_20260313_simulator.py` | 認不出 2026 年 9 月改版後的戰友空格 | `公會任務_terry` |
| `terry_公會任務_20251005_simulator.py` | 同上；愛蜜莉雅隊，技能要選第二個（`choose = "bottom"`） | 無 |
| `terry_auto_play_simulator_20260301.py` | 同上 | `刷關_terry` |
| `討伐戰_阿賴耶識_20261025.py` | 改用設定檔；搬到這裡後 import 路徑已失效 | `討伐戰_阿賴耶識` |
| `討伐戰_莫里亞蒂_20251031.py`、`討伐戰_莫里亞蒂_20251031_simple.py` | 同上 | `討伐戰_莫里亞蒂` |
| `auto_cat.py`、`battle_cat.py` | 搬到 `autoplay/games/battle_cats/`，圖片也一起搬走了 | `cats battle` |
| `加碼多多.py` | 同上 | `cats expedition` |
| `tos_toolkit_old.py` | 已由 `autoplay/games/tos/analyzer.py` 取代 | |
| `candy_crush.py` | 搬到 `autoplay/games/candy_crush/`，圖片也一起搬走了；抓電腦畫面的 `pyautogui` 模式沒有搬 | `candy play` |
