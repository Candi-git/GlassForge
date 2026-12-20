"""识别存档中的设施与员工数据。

诈骗园区模拟器的真实结构：
- Workers：员工列表，属性在 npcDataRole 里（含 abilities 数组）
- PlaceItems：设施列表（位置、工位数量、库存等）
- Items：地上的物品（不在这里处理）
"""

from .item_names import item_name

EMPLOYEE_KEYS = ("Workers", "Worker", "Employees", "Employee", "Staff")
FACILITY_KEYS = ("PlaceItems", "PlaceItem", "Facilities", "Facility")

# 员工可编辑字段（abilities 另外动态加入）
EMPLOYEE_FIELDS = ("npcDataRole.money", "sanityValue", "starveValue",
                   "thirstValue", "sickValue", "tameProgress", "isTamed",
                   "isDead")
# 设施可编辑字段
FACILITY_FIELDS = ("itemDataId", "position.x", "position.y", "position.z",
                   "workerNum", "currentNpcCount", "stockStationTimeInterval",
                   "stockStationStockLimit")

LABELS = {
    "npcDataRole.money": "金钱",
    "sanityValue": "理智", "starveValue": "饥饿", "thirstValue": "口渴",
    "sickValue": "患病", "tameProgress": "驯化进度", "isTamed": "已驯服",
    "isDead": "已死亡",
    "itemDataId": "设施ID", "position.x": "位置X", "position.y": "位置Y",
    "position.z": "位置Z", "workerNum": "工位数量",
    "currentNpcCount": "当前人数", "stockStationTimeInterval": "补货间隔",
    "stockStationStockLimit": "库存上限",
    "intelligence": "智力", "strength": "力量", "focus": "专注",
    "health": "健康", "sanity": "理智", "hunger": "饥饿", "thirst": "口渴",
    "salary": "工资", "mood": "心情", "loyalty": "忠诚", "energy": "体力",
    "stamina": "耐力", "durability": "耐久", "efficiency": "效率",
    "name": "名称", "level": "等级", "exp": "经验", "id": "ID",
}

EMPLOYEE_FIELD_TESTS = ("npcDataRole", "sanityValue", "starveValue")


def _unwrap(node):
    if isinstance(node, dict) and "value" in node and "__type" in node:
        return node["value"]
    return node


def label(key):
    if key.startswith("ability."):
        parts = key.split(".")
        name = parts[1] if len(parts) > 1 else key
        return LABELS.get(name.lower(), name)
    return LABELS.get(key, LABELS.get(key.split(".")[-1].lower(), key))


def _matches(item, tests):
    return isinstance(item, dict) and any(t in item for t in tests)


def _find_list(data, keys, tests):
    """优先按已知键名取列表，找不到时按字段特征兜底。"""
    if isinstance(data, dict):
        for key in keys:
            for real, node in data.items():
                if str(real).lower() == key.lower():
                    val = _unwrap(node)
                    if isinstance(val, list):
                        return str(real), val
        for key, node in data.items():
            val = _unwrap(node)
            if isinstance(val, list) and any(_matches(x, tests) for x in val[:20]):
                return str(key), val
    return None, []


def _collections(data):
    out = []

    def visit(path, node):
        val = _unwrap(node)
        if isinstance(val, list):
            dicts = [x for x in val if isinstance(x, dict)]
            if dicts:
                out.append((path, dicts))
        elif isinstance(val, dict):
            for k, v in val.items():
                visit(f"{path}.{k}" if path else str(k), v)

    if isinstance(data, dict):
        for k, v in data.items():
            visit(str(k), v)
    return out


def _get(node, key):
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _find_ability(raw, name):
    role = raw.get("npcDataRole") if isinstance(raw, dict) else None
    abilities = role.get("abilities") if isinstance(role, dict) else None
    if not isinstance(abilities, list):
        return None
    for ab in abilities:
        if isinstance(ab, dict) and str(ab.get("abilityName")) == str(name):
            return ab
    return None


def get_value(raw, key):
    if key.startswith("ability."):
        parts = key.split(".")
        if len(parts) == 3:
            ab = _find_ability(raw, parts[1])
            return ab.get(parts[2]) if ab else None
        return None
    return _get(raw, key)


def set_value(raw, key, value):
    if key.startswith("ability."):
        parts = key.split(".")
        if len(parts) != 3:
            return False
        ab = _find_ability(raw, parts[1])
        if ab is None:
            return False
        ab[parts[2]] = value
        if parts[2] == "value" and isinstance(value, (int, float)) and not isinstance(value, bool):
            # 让改动后的数值落在游戏允许的 min/max 范围内
            for bound, better in (("maxValue", lambda a, b: a > b),
                                  ("minValue", lambda a, b: a < b)):
                old = ab.get(bound)
                if isinstance(old, (int, float)) and not isinstance(old, bool) and better(value, old):
                    ab[bound] = value
        return True
    parts = key.split(".")
    node = raw
    for part in parts[:-1]:
        if not isinstance(node, dict) or not isinstance(node.get(part), dict):
            return False
        node = node[part]
    if not isinstance(node, dict):
        return False
    node[parts[-1]] = value
    return True


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _employee_rows(items):
    rows = []
    ability_names = []
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            continue
        role = raw.get("npcDataRole") if isinstance(raw.get("npcDataRole"), dict) else {}
        name = role.get("npcName") or f"员工{raw.get('npcId', i + 1)}"
        flat = {}
        for f in EMPLOYEE_FIELDS:
            v = get_value(raw, f)
            if isinstance(v, (int, float, bool)):
                flat[f] = v
        abilities = role.get("abilities")
        if isinstance(abilities, list):
            for ab in abilities:
                if not isinstance(ab, dict) or not ab.get("abilityName"):
                    continue
                an = str(ab["abilityName"])
                if an not in ability_names:
                    ability_names.append(an)
                if _num(ab.get("value")):
                    flat[f"ability.{an}.value"] = ab["value"]
        rows.append({"raw": raw, "flat": flat, "name": str(name)})
    fields = list(EMPLOYEE_FIELDS)
    fields[1:1] = [f"ability.{an}.value" for an in ability_names]
    return rows, fields


def _facility_rows(items):
    rows = []
    for i, raw in enumerate(items):
        if not isinstance(raw, dict):
            continue
        uid = str(raw.get("id") or "")
        iid = raw.get("itemDataId")
        name = item_name(iid) if isinstance(iid, int) else f"设施{iid}"
        if uid:
            name += f" · {uid[:8]}"
        flat = {}
        for f in FACILITY_FIELDS:
            v = get_value(raw, f)
            if isinstance(v, (int, float, bool)):
                flat[f] = v
        rows.append({"raw": raw, "flat": flat, "name": name})
    return rows, list(FACILITY_FIELDS)


def analyze(data):
    emp_key, emp_items = _find_list(data, EMPLOYEE_KEYS, EMPLOYEE_FIELD_TESTS)
    fac_key, fac_items = _find_list(data, FACILITY_KEYS, ("itemDataId", "workerNum"))

    result = {"collections": [(k, len(v)) for k, v in _collections(data)]}
    if emp_key is not None:
        rows, fields = _employee_rows(emp_items)
        result["employees"] = {"key": emp_key, "rows": rows, "fields": fields}
    else:
        result["employees"] = None
    if fac_key is not None:
        rows, fields = _facility_rows(fac_items)
        result["facilities"] = {"key": fac_key, "rows": rows, "fields": fields}
    else:
        result["facilities"] = None
    return result
