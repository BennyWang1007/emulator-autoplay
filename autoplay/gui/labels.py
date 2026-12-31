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
    "wrong team": "隊伍不符，已停止，沒有進關。請在遊戲裡換好隊伍，再按「開始」。",
    "reached max potions": "藥水用到上限，已停止。",
    "co-leader not found": "找不到指定的戰友，已停止。",
}

# ---- Thunder Fighter ----
THUNDER_STAGES = {"enter": "進關", "battle": "戰鬥", "result": "結算"}

THUNDER_RULES = {
    "open stage": ("enter", "點選關卡"),
    "start battle": ("enter", "出擊"),
    "accept low power": ("enter", "戰力不足，仍要出擊"),
    "battle": ("battle", "戰鬥中"),
    "leave results": ("result", "離開結算"),
}

THUNDER_STOPS = {
    "The battle did not start, probably out of stamina":
        "按了「出擊」但沒有進關，多半是體力用完了，已停止。遊戲可能正在問要不要補充體力，程式沒有按，請自己決定。",
    "The battle does not start": "按了好幾次「出擊」都沒有進關，已停止。",
    "The battle does not end": "這一場打太久還沒結束，已停止。",
    "Unknown screen": "認不得現在的畫面，已停止，沒有亂按。請回到關卡地圖，再按「開始」。",
}

THUNDER_NOTES = (
    "先把遊戲停在關卡地圖，畫面上要看得到關卡的數字。",
    "場數上限填 0，會一直刷到沒體力。",
    "戰機會停在畫面中間最下面；遇到「戰力不足」會照樣出擊。",
    "不會按補充體力或花鑽石的按鈕。",
)
