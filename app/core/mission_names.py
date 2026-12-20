"""主线任务 ID → (中文名, 英文原名, 目标进度, 解锁所需次数)。

数据从本机游戏资源提取：MissionManager 内的任务定义 + 简体中文本地化表。
Mission.targetProgress 是当前进度目标；Mission.unlockRequired 是解锁阈值。
"""

MISSIONS = {
    0: ('解锁扫帚', 'Unlock broom', 1, 1),
    1: ('用扫帚扫去灰尘', 'Sweep the dust with a broom', 3, 1),
    2: ('扔垃圾', 'Throw 3 garbage', 3, 1),
    3: ('开始新的一天', 'Let the day begin', 1, 1),
    4: ('完成第一天的工作', 'Finish work', 1, 1),
    5: ('绑架并驯服一名访客', 'Kidnap and tame a visitor', 1, 2),
    6: ('购买网络钓鱼工作站', 'Purchase a Phishing Workstation', 1, 1),
    7: ('检查您的银行账户', 'Check your bank account', 1, 1),
    8: ('从手提箱里取出现金', 'Collect the Cash from the Suitcase', 1, 1),
    9: ('成功发送10封钓鱼邮件', 'Send a phishing email', 10, 1),
    10: ('放置笼子', 'Place a Cage', 1, 1),
    11: ('放置一张床', 'Place a Bed', 1, 1),
    12: ('偿还债务', 'Pay debt', 1, 1),
    13: ('赚取 $200', 'Earn $200', 200, 1),
    14: ('购买手摇发电机', 'Purchase Hand Crank Generator', 1, 1),
    15: ('放置食品储藏柜', 'Place Food Shelf', 1, 1),
    16: ('放置小型餐桌', 'Place Dining Table', 1, 1),
    17: ('放置饮水机', 'Place Water Dispenser', 1, 1),
    18: ('解锁手推车', 'Upgrade Trolley', 1, 1),
    19: ('购买3次广告', 'Purchase ads', 3, 1),
    20: ('接取一名访客', 'Pickup visitor at airport', 1, 1),
    21: ('赚取$100', 'Earn $100', 100, 1),
    22: ('解锁武器', 'Upgrade weapon', 1, 1),
    23: ('通过卖垃圾赚取 $50', 'Sell $50 worth of garbages', 50, 1),
    24: ('通过偷窃获得 $50', 'Steal $50', 50, 1),
    25: ('绑架并驯服 3 名访客', 'Tame 3 visitors', 3, 2),
    26: ('扩展你的房间以增加容量', 'Expand Your Room', 1, 1),
    27: ('产生 5 点电力', 'Generate 5 electricity', 5, 1),
    28: ('会见市长', 'Find Mayor', 1, 1),
    29: ('上床睡觉，结束这一天', 'Go to bed', 1, 1),
    30: ('去门口', 'Go to door', 1, 1),
    31: ('购买绞肉机并生产食物', 'Purchase Grinder', 1, 1),
    32: ('放置风扇', 'Place a fan', 1, 2),
    33: ('放置人力仓鼠轮', 'Place a human hamster', 1, 1),
    34: ('放置大型笼子', 'Place Cage Large', 1, 1),
    35: ('购买2台2级钓鱼工作站', 'Place 2 workstation tier 2', 2, 1),
    36: ('放置一个恋爱诈骗工作站', 'Place a dating workstation', 1, 1),
    37: ('放置35个设施', 'Place 35 facilities', 35, 1),
    38: ('扩展房间', 'Expand room', 1, 1),
    39: ('拥有12名工人', 'Reach 12 total workers', 12, 1),
    40: ('前往人口贩卖市场', 'Go to human market', 1, 1),
    41: ('购买一名工人', 'Purcahse a worker', 1, 1),
    42: ('去门口', 'Go to Door', 1, 1),
    43: ('拥有10名工人', 'Having 10 workers', 10, 1),
    44: ('升级到20级', 'Level Up To 20', 20, 2),
    45: ('还清债务2', 'Play Debt 2', 1, 1),
    46: ('去门口', 'Go to door', 1, 1),
    47: ('还清债务3', 'Pay Debt 3', 1, 1),
    48: ('解锁后院', 'Unlock Backyard', 1, 1),
    49: ('放置脚踏发电机', 'Place Bicycle Power Generator', 1, 2),
    50: ('放置二十一点赌桌', 'Place casino', 1, 2),
    51: ('放置70个设施', 'Place 70 facilities', 70, 1),
    52: ('前往邪教', 'Cult', 1, 1),
    53: ('献祭一具骷髅', 'Sacrifice a skeleton', 1, 1),
    54: ('找到15种不同角色', 'Find 15 different role', 15, 1),
    55: ('拥有18名工人', 'Having 20 worker', 18, 1),
    56: ('升级到30级', 'Level up to 30', 30, 2),
    57: ('用罐头喂食一名工人', 'Feed worker a can', 1, 1),
    58: ('给一名工人一瓶水', 'Feed worker a water', 1, 1),
    59: ('去门口', 'Go to Door', 1, 1),
    60: ('还清债务4', 'Pay Debt 4', 1, 1),
    61: ('去门口', 'Unlock basement', 1, 1),
    62: ('放置一个黑客终端', 'Place hack station', 1, 2),
    63: ('放置一块太阳能板', 'Place solar panel', 1, 2),
    64: ('放置一台风力发电机', 'Place wind turbine', 1, 2),
    65: ('放置150个设施', 'Place 150 facilities', 150, 2),
    66: ('找到20种不同职业', 'Find 15 different role', 20, 2),
    67: ('去门口', 'Find 15 different role', 1, 1),
    68: ('去门口', 'Find 15 different role', 1, 1),
    69: ('去门口', 'Having 40 workers', 40, 1),
    70: ('升级到40级', 'Level up to 40', 40, 1),
    71: ('去门口', 'Go to door', 1, 1),
    72: ('购买3张2级床铺', 'Purchase 5 bed lv2', 3, 1),
    73: ('找到6种不同职业', 'Find 6 occupation', 6, 1),
    74: ('购买4台3级钓鱼工作站', 'Purchase 5 workstation lv3', 4, 2),
    75: ('购买5张3级床铺', 'Purchase 5 bed lv3', 5, 2),
    76: ('购买10台4级钓鱼工作站', 'Purchase 10 phishing workstation lv4', 10, 1),
    77: ('购买10张4级床铺', 'Purchase 10 bed lv4', 10, 1),
    78: ('拥有5名工人', 'Having 5 workers', 5, 1),
    79: ('解锁撬棍', 'Unlock crowbar', 1, 1),
    80: ('驯服一名杂技员', 'Tame a acrobat', 1, 1),
    81: ('驯服一名服务员', 'Tame a Waitor', 1, 1),
    82: ('驯服一名补货员', 'Tame a Stocker', 1, 1),
    83: ('放置网络钓鱼工作站', 'Place a phishing email', 1, 1),
    84: ('放置手摇发电机', 'Place a hand crank ', 1, 1),
    85: ('解锁诈骗广告贴纸', 'Unlock printer', 1, 1),
    86: ('在门上贴诈骗广告', 'Stick scam ad sticker', 10, 1),
    87: ('放置一张器官摘取椅', 'Place a Organ Harvest Chair', 1, 1),
    88: ('驯服一名外科医生', 'Tame a  surgeon', 1, 1),
    89: ('解锁人类采购渠道', 'Unlock Human Purchase Route', 1, 1),
    90: ('出售一个器官', 'Unlock Human Purchase Route', 1, 2),
    91: ('出售价值100万美元的器官', 'Sell 1 million worth of organs', 1, 1),
    92: ('升级到50级', 'Sell 1 million worth of organs', 50, 2),
    93: ('放置一台加密货币矿机', 'Place a Cyrpto Mining station', 1, 1),
    94: ('发现30种不同的职业', 'Find 30 different role', 1, 1),
    95: ('发现30种不同的职业', 'Find 30 different role', 30, 1),
    96: ('解锁二层', 'Unlock Second Floor', 1, 1),
}


def mission_info(mission_id):
    try:
        return MISSIONS.get(int(mission_id))
    except (TypeError, ValueError):
        return None


def mission_name(mission_id):
    info = mission_info(mission_id)
    return info[0] if info else f"任务{mission_id}"


def mission_target(mission_id):
    info = mission_info(mission_id)
    return info[2] if info else None


def mission_unlock_required(mission_id):
    info = mission_info(mission_id)
    return info[3] if info else None
