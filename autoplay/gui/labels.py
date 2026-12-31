"""What the page calls the rules of each farm, which part of a play they belong to, and why a farm stopped."""

# ---- Tower of Saviors ----

STAGES = {"enter": "進關", "prepare": "備戰", "battle": "戰鬥", "result": "結算", "window": "視窗"}

# Name of the rule: stage and label
RULES = {
    "retry connection": ("window", "重試連線"),
    "continue unfinished battle": ("window", "繼續尚未結束的戰鬥"),
    "raid lost": ("result", "討伐戰失敗，退出"),
    "game over": ("result", "隊伍戰死"),
    "close popup": ("window", "關閉提示"),
    "login_new_information": ("window", "換日：新情報"),
    "login_reward": ("window", "換日：登入獎賞"),
    "login_sign_in_reward": ("window", "換日：簽到獎賞"),
    "login_event_notice": ("window", "換日：活動公告"),
    "login_event_list": ("window", "換日：活動列表"),
    "login_monthly_pack": ("window", "換日：月禮包"),
    "login_bonus_stage": ("window", "換日：BONUS STAGE"),
    "move runes": ("battle", "轉珠"),
    "move chrono": ("battle", "移動時計符石"),
    "skill: tap runes": ("battle", "技能-點擊符石"),
    "skill: element circle": ("battle", "技能-元素法陣"),
    "unlock skills": ("battle", "解除技能束縛"),
    "use skill": ("battle", "使用技能"),
    "no skill ready": ("battle", "沒有可用的技能"),
    "wait for raid": ("enter", "等待討伐戰開放"),
    "refresh raids": ("enter", "刷新討伐戰"),
    "unfinished raid": ("enter", "進入未完成的討伐戰"),
    "bag full": ("enter", "背包已滿"),
    "go to rewards": ("enter", "前往領獎"),
    "rewards received": ("enter", "獲得獎賞"),
    "leave rewards": ("enter", "離開領獎頁"),
    "claim all rewards": ("enter", "一鍵領取"),
    "enter level": ("enter", "進入關卡"),
    "confirm co-leader": ("prepare", "確認戰友"),
    "wrong team": ("prepare", "隊伍不符"),
    "empty co-leader": ("prepare", "打開戰友清單"),
    "start battle": ("prepare", "開始戰鬥"),
    "choose co-leader": ("prepare", "選擇戰友"),
    "set co-leader filter": ("prepare", "設定戰友篩選"),
    "search co-leader": ("prepare", "尋找戰友"),
    "use potion": ("prepare", "使用藥水"),
    "play again": ("result", "再次挑戰"),
    "back to menu": ("result", "返回選單"),
    "go to ruins": ("enter", "主畫面 → 遺跡"),
    "go to events": ("enter", "遺跡 → 大型活動"),
    "go to raids": ("enter", "活動 → 討伐戰"),
}

# How the reason begins, and what to tell the user. Reaching the number of plays needs no message
STOPS = {
    "wrong team": "隊伍不符，請換好隊伍再開始。",
    "reached max potions": "藥水用到上限。",
    "co-leader not found": "找不到指定的戰友。",
}

# ---- Thunder Fighter ----
THUNDER_STAGES = {"enter": "進關", "battle": "戰鬥", "result": "結算"}

THUNDER_RULES = {
    "open stage": ("enter", "在地圖上找關卡"),
    "refill stamina": ("enter", "恢復體力"),
    "no attempts left": ("enter", "今天的次數用完了"),
    "start battle": ("enter", "出擊"),
    "close other stage": ("enter", "關掉別的關卡"),
    "accept low power": ("enter", "戰力不足，仍要出擊"),
    "battle": ("battle", "戰鬥中"),
    "leave results": ("result", "離開結算"),
}

THUNDER_STOPS = {
    "out of stamina": "體力用完了。",
    "no attempts left": "這一關今天的次數用完了（只有奇數關不限次數）。",
    "The stage was not found": "在地圖上找不到這一關，可能還沒解鎖。",
    "Another stage opens": "一直打開別的關卡。",
    "The battle does not start": "無法進關，可能體力和今天的恢復次數都用完了。",
    "The battle does not end": "戰鬥超時。",
    "The refill did not work": "恢復體力失敗。",
    "The refill window does not close": "體力視窗關不掉。",
    "Unknown screen": "認不得畫面，請回到關卡地圖再開始。",
}

# Settings to tick
THUNDER_OPTIONS = {"use_ads": "廣告", "use_diamonds": "鑽石（每次 50）"}
