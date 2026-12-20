"""游戏内置难度模式（对应存档里的 Difficulty 枚举）。

存档只保存选中的难度枚举，具体倍率来自游戏 DifficultyManager 的内置配置。
枚举顺序与游戏一致：0=简单、1=普通、2=困难、3=沙盒。
"""

DIFFICULTY_KEY = "Difficulty"
DIFFICULTY_TYPE = "DifficultyManager+Difficulty,Assembly-CSharp"

DIFFICULTIES = (
    {
        "value": 0, "key": "easy", "name": "简单", "english": "Easy",
        "tagline": "低压力经营",
        "description": "利率与物价更低，关闭通胀，员工耐受更高，突袭准备时间更长。",
        "params": "利率系数 0 · 物价 0.8× · 通胀 关闭 · 耐受 1.5× · 突袭计时 2.0",
    },
    {
        "value": 1, "key": "normal", "name": "普通", "english": "Normal",
        "tagline": "标准经营",
        "description": "标准物价与员工消耗，开启通胀，适合首次游玩。",
        "params": "利率系数 1.0 · 物价 1.0× · 通胀 1.5× · 耐受 1.0× · 突袭计时 1.0",
    },
    {
        "value": 2, "key": "hard", "name": "困难", "english": "Hard",
        "tagline": "高压力经营",
        "description": "利率与物价更高，通胀更快，员工耐受更低，突袭间隔更短。",
        "params": "利率系数 2.0 · 物价 1.2× · 通胀 2.0× · 耐受 0.7× · 突袭计时 0.5",
    },
    {
        "value": 3, "key": "sandbox", "name": "沙盒", "english": "Sandbox",
        "tagline": "自由沙盒",
        "description": "关闭利率、通胀、物价与生存压力，开启沙盒模式。",
        "params": "利率系数 0 · 物价 0× · 通胀 关闭 · 耐受 999× · 沙盒开启",
    },
)

BY_VALUE = {item["value"]: item for item in DIFFICULTIES}


def get_difficulty(data):
    """返回存档中的有效难度枚举；缺失或超出 0–3 时返回 None。"""
    node = data.get(DIFFICULTY_KEY) if isinstance(data, dict) else None
    if not isinstance(node, dict):
        return None
    value = node.get("value")
    if isinstance(value, bool) or not isinstance(value, int) or value not in BY_VALUE:
        return None
    return value


def set_difficulty(data, value):
    """写入 Difficulty 枚举，保留 ES3 类型节点所需的 __type。"""
    if isinstance(value, bool) or not isinstance(value, int) or value not in BY_VALUE:
        raise ValueError("游戏难度必须是 0–3 的整数")
    node = data.get(DIFFICULTY_KEY)
    if isinstance(node, dict):
        node["__type"] = DIFFICULTY_TYPE
        node["value"] = value
    else:
        data[DIFFICULTY_KEY] = {"__type": DIFFICULTY_TYPE, "value": value}
    return value


def difficulty_name(value):
    mode = BY_VALUE.get(value)
    return mode["name"] if mode else "未设置" if value is None else f"未知（{value}）"


def describe_difficulty(data):
    """用于摘要展示：区分未设置与无法识别的非法值。"""
    node = data.get(DIFFICULTY_KEY) if isinstance(data, dict) else None
    if not isinstance(node, dict) or "value" not in node or node.get("value") is None:
        return "未设置"
    value = get_difficulty(data)
    return difficulty_name(value if value is not None else node.get("value"))
