# GlassForge 程序梗概

> 面向《Scam Center Simulator: UnderKingdom》（诈骗园区模拟器）的 Windows 本地修改器。
> 版本：v1.0.1（代号 Liquid）  
> 运行库：Python + PySide6（Qt 6）  
> 文档更新时间：2026-12-25

## 1. 项目定位

GlassForge 是一个**本地单机修改工具**，不是游戏插件、不是联机外挂，也不修改游戏可执行文件。它提供两大核心能力：

1. **存档修改**：读取游戏 `.es3` JSON 存档，修改后先备份再原子写入。
2. **内存修改（全自动助手）**：自动识别运行中的游戏并载入进程内助手，提供实时开关、数值写入与状态监控，无需手动扫描地址。

程序默认只处理本机文件：存档只有点击“应用修改 / 写入”后才会落盘并自动备份；内存修改只在本次游戏运行期间生效，不写入存档文件。
游戏难度同时提供两种方式：基础修改页写入存档 `Difficulty`（重载存档生效），内存修改页可直接切换当前运行的难度。

## 2. 快速开始

### 环境

- Windows 10/11
- Python 3.13（当前验证环境为 Python 3.13.14）
- PySide6 6.8.1（`requirements.txt` 要求 `PySide6>=6.5`）

### 启动

```powershell
cd E:\GlassForge
python -m pip install -r requirements.txt
python main.py
```

### 默认路径

- 游戏存档目录  
  `%USERPROFILE%\AppData\LocalLow\Jiao Games\Scam Center Simulator_ UnderKingdom\slots`
- 修改器数据目录  
  `%APPDATA%\GlassForge`
  - `backups/`：自动备份与手动备份
  - `stats.json`：每日修改次数统计
  - `cache/`、`logs/`：缓存与日志目录
- 界面设置通过 `QSettings("GlassForge", "GlassForge")` 持久化。

如果默认目录不存在，`SaveManager` 会在 `%USERPROFILE%\AppData\LocalLow\Jiao Games` 下查找包含 `slots` 的子目录作为兜底；也可以在“设置 → 通用”或“存档库”中手动指定。

## 3. 界面与交互

- **无边框半透明窗口**：自绘圆角窗口、标题栏、玻璃卡片、星空动态背景。
- **背景**：520 颗小星点持续缓慢漂移、闪烁；鼠标靠近时星点会被推开并提亮，带 150px 半径光晕。背景动画可在设置中关闭。
- **主题**：深色 / 浅色模式，6 种强调色，可调面板透明度和圆角；支持恢复默认外观。
- **页面切换**：旧页面快照淡出 + 轻微左滑过渡；设置中可关闭界面动画。
- **首页**：日历、天气、今日修改次数、最近 7 天柱状图。
- **统一页面标题**：除首页品牌标题外，各功能页使用带强调色竖线的标题和说明。
- **表格交互**：双击编辑、数值右对齐、布尔值“是 / 否”、交替行底色、行选择、平滑滚动、工具提示显示原始值。
- **未保存修改提示**：设施员工页、任务修改页在有未应用修改时切换存档会弹出确认。
- **最小窗口尺寸**：980 × 700；默认尺寸 1180 × 760。
- 标题栏支持拖动、双击最大化、拖动最大化窗口时自动还原；窗口边缘支持系统缩放。

## 4. 功能页面

### 4.1 首页

- GlassForge 品牌标题、版本/代号徽标。
- 日历：显示当天、选中日期、月份切换、当天是否有修改记录；选择日期后显示当日修改次数。
- 天气：后台线程请求 `wttr.in`，显示温度、描述、体感温度、湿度、地点；常见英文天气描述会翻译为中文。
- 今日统计：当天存档修改次数（基础修改、高级修改、设施员工、任务修改成功后计数）。
- 最近 7 天：柱状图展示每日修改次数；无记录时显示空状态。
- 更新检查：启动时（可在设置关闭）请求 GitHub Release；有新版本时显示横幅和“查看”按钮。

### 4.2 基础修改

- 选择存档，显示存档列表、刷新、打开存档目录、当前目录路径（过长时中间省略）。
- 编辑：
  - `Currency`：金钱（优先显示钱包的精确双精度值；写入时同步更新旧字段 `Currency` 与新字段 `CurrencyD`，防止新版游戏仍读到旧余额）
  - `Level`：等级
  - `Day`：天数
  - `Exp`：经验
- **游戏难度**：读取并写入顶层 `Difficulty`（游戏枚举 `DifficultyManager+Difficulty`），按运行中游戏的实际内置配置分为：

  | 值 | 模式 | 利率系数 | 物价 | 通胀倍率 | 耐受系数 | 突袭计时 |
  |---|---|---|---|---|---|---|
  | 0 | 简单 Easy | 0 | 0.8× | 关闭 | 1.5× | 2.0 |
  | 1 | 普通 Normal | 1.0 | 1.0× | 1.5× | 1.0× | 1.0 |
  | 2 | 困难 Hard | 2.0 | 1.2× | 2.0× | 0.7× | 0.5 |
  | 3 | 沙盒 Sandbox | 0 | 0× | 关闭 | 999× | 1.0（开启沙盒） |

  选择后显示“待应用”，点同一页“应用修改”才会写入；加载该存档后由游戏内置规则生效，不是内存修改。缺失或非 0–3 的值会明确标记，选定有效模式即可修复。
- “虚拟货币”表格：6 种币种（StableCoin、ASS Coin、BrainRot Coin、SusCoin、BitBucks、DoggyCoin）的当前价格与持有数量。
- 数值格式校验：拒绝新输入 `inf` / `nan`；旧备份中已有的异常币值保持原样（不会再阻塞其他字段保存）。允许用逗号分隔数字。
- 页面支持纵向滚动，最小窗口尺寸下也能完整操作。
- “重新读取”“立即备份”“应用修改”操作；写入前自动备份。
- 顶部工具条显示当前存档目录，长路径自动省略并通过 tooltip 显示完整路径。

### 4.3 高级修改

- 存档树预览：读取当前存档的完整 JSON，递归展示结构（最多约 1200 个节点、深度 3，避免巨大存档卡顿）。
- 文字修改：列出顶层中值为字符串的字段，可直接修改该字段的字符串值。
- 财富快报：
  - 难度、现金、总资产、债务、工人数（优先读取 `CurrencyD`）
  - 任务进度（已完成 / 总任务数 / 百分比）
  - 对 `inf` / `NaN` 币种做容错：不参与总资产求和，并以 `*` 和说明文字标记。
  - 综合评价：稳健经营 / 债务压力偏高 / 数据含异常值。
- 所有写入自动备份。

### 4.4 设施员工

用于识别并修改真实存档结构中的 `Workers` 和 `PlaceItems`。

#### 识别与编辑

- 首次打开/切换存档会自动识别（也可手动点“识别”），读取并解析：
  - 员工集合：`Workers`
  - 设施集合：`PlaceItems`
- 分段标签页切换“员工 / 设施”，显示数量并支持搜索：
  - 员工：按名称搜索
  - 设施：按中文名称 / 设施 ID 搜索
- 表格数字右对齐，原始值放在 tooltip；切换存档会自动识别；有未应用修改时切换会确认。

#### 员工字段

- `npcDataRole.money`：金钱
- `npcDataRole.abilities`：能力数组（Intelligence / Strength / Focus 等），编辑 `value`
  - 修改能力值时自动同步调整 `minValue` / `maxValue`，保证新数值落在游戏允许范围内
- `sanityValue`：理智
- `starveValue`：饥饿
- `thirstValue`：口渴
- `sickValue`：患病
- `tameProgress`：驯化进度
- `isTamed`：已驯服（是 / 否）
- `isDead`：已死亡（是 / 否）

#### 设施字段

- `itemDataId`：设施 ID（可编辑）
- `position.x / position.y / position.z`：位置
- `workerNum`：工位数量
- `currentNpcCount`：当前人数
- `stockStationTimeInterval`：补货间隔
- `stockStationStockLimit`：库存上限

设施显示名称来自 `app/core/item_names.py`：共 181 个 ItemData（ID 0–180）的中文名。少数条目在游戏资源中复用旧名称或没有翻译，已做可读性修正（如 42 发电站、65 灭火器、108 保镖管理器、161 猫）。

#### 输入与写入

- 双击单元格编辑；布尔值填“是 / 否”或 true/false。
- 整数字段拒绝小数，能力值允许小数。
- 修改过的单元格用强调色高亮；顶部“应用修改”按钮只在有修改时可用，并显示修改项数。
- 写入后自动备份、重新读取存档并刷新表格；非法格式项会在提示中计数。

### 4.5 任务修改（新增）

用于修改主线任务进度 `MissionProgress`。

#### 数据来源与字段

存档中的 `MissionProgress` 是一个列表。每项包含状态字段；`targetProgress` 与 `unlockRequired` 不直接保存在存档里，而是从游戏任务定义中读取后只读展示：

| 字段 | 含义 | 是否可编辑 |
|---|---|---|
| `id` | 任务 ID | 否 |
| `currentProgress` | 当前进度 | 是 |
| `targetProgress` | 目标进度（来自游戏任务定义，只读展示） | 否 |
| `isCompleted` | 是否完成 | 是 |
| `unlocked` | 是否解锁 | 是 |
| `unlockProgress` | 解锁进度 | 是 |
| `unlockRequired` | 解锁所需次数（来自游戏任务定义，只读展示） | 否 |

游戏内 `Mission` 类的逻辑（从本机游戏程序集确认）：

```csharp
CheckCompletion():
    if (unlocked && !isCompleted && currentProgress >= targetProgress)
        isCompleted = true;

UnlockMission():
    unlockProgress++;
    if (unlockProgress >= unlockRequired)
        unlocked = true;
```

因此本页面在“全部完成 / 全部解锁”时会自动补足相关数值，而不是只改布尔标记。

#### 界面功能

- 选择存档后自动加载当前任务列表（每次进入页面且没有未保存修改时重新读取）。
- 表格列：
  - ID / 任务名称 / 当前进度 / 目标进度 / 解锁进度 / 解锁需求 / 已完成 / 已解锁
- 搜索框：按中文任务名、英文原名或任务 ID 搜索。
- 编辑：
  - 修改当前进度、解锁进度（非负整数）
  - 修改已完成、已解锁（是 / 否）
  - 目标进度、解锁需求为只读展示
- 快捷操作：
  - **全部解锁**：把每个任务的 `unlockProgress` 补足到 `unlockRequired`，并标记 `unlocked=true`
  - **全部完成**：把 `currentProgress` 补足到 `targetProgress`，`isCompleted=true`、`unlocked=true`，并把解锁进度补足到要求值
- 快捷操作只改表格，不立即写盘；需要再点击“应用修改”。
- 有未保存修改时切换存档会提示；应用成功后自动备份并重新加载。
- 应用成功后计入首页统计并发出 `statsChanged`。
- 顶部按钮显示未保存状态（“应用修改 *”），无修改或未加载数据时禁用。

#### 任务名称与目标数据

- `app/core/mission_names.py` 包含 97 条任务（ID 0–96）：
  - 中文名（简体中文本地化表）
  - 英文原名（MissionManager 原始字段）
  - `targetProgress`（任务目标进度）
  - `unlockRequired`（解锁所需次数）
- 数据从本机安装的游戏资源中提取：
  - `level1` 场景中的 `MissionManager`（任务定义）
  - `globalgamemanagers.assets`（MonoScript 类型映射）
  - `StreamingAssets/aa/StandaloneWindows64/localization-string-tables-中文（简体）_assets_all.bundle`（简体中文本地化表）
- 当前示例存档中 `MissionProgress` 有 87 项（ID 0–86）；游戏当前任务定义有 97 项，多出的 10 项（器官摘取、人类采购、加密货币矿机、二层解锁等）会在包含这些任务的存档中显示。
- 任务名称是游戏本地化表中的名称；部分条目在原游戏中可能存在名称复用或英文/中文不一致，名称列 tooltip 会显示英文原名辅助辨认。

#### 范围说明

- 当前任务页只处理 `MissionProgress`。
- **每日任务**是运行时生成的，未发现持久化到示例存档中，因此没有做静态列表编辑。
- `Progress`（阶段解锁进度）、`Tutorial` / `TutorialSaveData`（教程步骤）是独立字段，目前未纳入任务页。

### 4.6 内存修改（全自动助手）

打开页面后自动寻找游戏进程、注入进程内助手并读取状态；无需选择进程、输入类型或扫描地址。所有游戏读写都由助手在 Unity 主线程执行，界面刷新在独立线程进行，不阻塞窗口。顶部状态卡显示连接状态、场景和实时同步；连接断开或关闭工具时，实时开关会自动还原。

| 分类 | 功能 | 行为 |
|---|---|---|
| 资源与资产 | 写入金币 / 快捷加钱 | 可输入任意非负金额写入；提供 +1 万、+10 万、+100 万快捷按钮 |
| 资源与资产 | 金币不减 | 以开启时的余额为保底；消费后低于保底会自动补回（正常收入超过保底不会被打压） |
| 资源与资产 | 无限电力 | 当前电力低于上限时自动补至上限，并刷新电量 UI |
| 角色强化 | 无限体力 | 以游戏原生“无限体力”状态实现并持续补充体力与持续时间 |
| 角色强化 | 隐身模式 | 清零通缉并停止活动追捕；NPC 玩家视线检测归零；警察检查计时被冻结，不能开始或继续抓人 |
| 角色强化 | Boss 战不死 | Boss 战生命值受伤后下一帧自动回满，并刷新血量 UI |
| 角色强化 | 移动速度 0.5×–8.0× | 同时缩放行走 / 奔跑 / 潜行速度；1.0× 恢复原值，不影响跳跃高度 |
| 角色进度 | 写入等级与经验 | 可写入经验表覆盖的 1–100 级（不按当前债务阶段的 10 级上限截断）；经验按所选等级校验；超出阶段上限会解锁完整等级表并刷新游戏 UI |
| 角色进度 | 写入通缉等级 0–5 星 | 直接设置星级；0 星同时停止所有警察追捕。隐身开启时也可写入，非 0 星会自动关闭隐身，避免被下一帧清零 |
| 游戏难度 | 实时切换简单 / 普通 / 困难 / 沙盒 | 顶部状态卡右侧下拉框；调用游戏 `DifficultyManager.ApplyDifficulty()`，当前场景立即采用对应的利率、物价、通胀、耐受与突袭参数。仅本次运行生效；游戏内正常保存后随存档保留，持久修改推荐用基础修改页 |
| 时间与昼夜 | 冻结昼夜 | 游戏内时钟停止推进，不改变游戏本身的暂停状态 |
| 时间与昼夜 | 昼夜流速 0.25×–10.0× | 调整 `secondsPerInGameHour`；1.0× 恢复原始值 |

补充说明：

- 金币、电力、等级、通缉、难度是数值写入，关闭助手后保持最终值并留在本次游戏进程中；是否写入存档取决于游戏内是否正常保存。
- 实时开关（体力、隐身、Boss 保护、速度、金币保底、电力锁定、冻结、昼夜倍率）在断开连接后恢复原值；金币补回、被清零的通缉等已产生的效果不会回滚。
- 隐身模式会持续对抗新增通缉；需要手动写入非零星级时，直接点击“写入”即可，助手会自动关闭隐身。
- 顶栏的实时数值每 0.6 秒同步一次；数值控件在编辑与防抖期间不会被轮询覆盖。
- 游戏兼容性：当前针对本机 v0.3.1（Mono，Unity 6000.2.10f1）验证。游戏更新导致类/字段改名时，助手会在连接状态中显示具体错误。

### 4.7 存档库

- 修改/应用存档目录；支持浏览目录、刷新、打开目录。
- 存档列表：名称 / 大小 / 修改时间，支持搜索；大小与时间列自适应宽度。
- 右侧“存档摘要”：
  - 文件名、大小、修改时间
  - 金钱、等级、天数、**难度**、员工数、设施数、币种数、任务完成数、店名
  - 采用可伸缩的键值布局，长店名单行省略并保留完整 tooltip，不再挤压左侧标签
- 操作：
  - 备份所选：复制到 `%APPDATA%\GlassForge\backups`
  - 从备份恢复：选择 `.bak` 文件，确认后覆盖选中的存档（未选中时按备份文件名推断原存档名），覆盖前再自动备份
  - 导出副本
  - 删除：二次确认
- 没有选中存档时，备份/导出/删除按钮禁用。

### 4.8 百宝箱

- **优化中心**
  - 删除修改器缓存
  - 内存优化（GC + `SetProcessWorkingSetSize`）
  - 清理日志
- **存档医生**
  - 选择存档并“体检”：检查 JSON 解析、关键键 `Currency / Day / Level / Exp / CryptoData / Debt`、币种数量、任务数量、文件大小
  - “修复并另存”：缺省补齐缺失的关键字段并写入 `<原名>-repaired.es3`；不会覆盖原存档
- **新手建议**
  - 修改前备份、存档路径、自动内存助手、写入时机等提示

### 4.9 设置

- **个性化**
  - 深色 / 浅色主题
  - 6 个强调色
  - 背景动画开关
  - 界面动画开关
  - 面板透明度（20–140）
  - 圆角大小（10–30）
  - 恢复默认外观（深色、默认蓝色、动画开启、透明度 62、圆角 22）
  - 滑块实时显示数值，主题预览带 100ms 防抖
- **通用**
  - 存档目录修改与浏览
  - 启动时检查更新开关
  - 手动检查更新与状态显示
  - 蓝奏云下载：
    - 最新版本：<https://wwaul.lanzout.com/b01jtnadeb>，密码 `1234`
    - 历史版本：<https://wwaul.lanzout.com/b01jtppxyd>，密码 `1234`
    - 可点击“打开下载页”在浏览器中访问，链接与密码支持选中复制
- **关于**
  - 名称、版本、代号、简介
  - 更新源 GitHub 仓库链接

## 5. 存档结构与字段

游戏存档是 JSON 文本。字段多用 ES3 风格包装：

```json
{
  "Currency": { "__type": "System.Single", "value": 1 },
  "Workers": { "__type": "System.Collections.Generic.List`1[...]", "value": [...] }
}
```

主要集合与字段：

| 键 | 内容 | 说明 |
|---|---|---|
| `Currency / Day / Level / Exp` | 基础数值 | 包装对象中的 `value` |
| `CryptoData` | 虚拟货币列表 | 每项含 `cryptoName`、`currentPrice`、`coinAmount` |
| `Workers` | 员工列表 | `npcDataRole` 内含名字、金钱、abilities；顶层含状态值 |
| `PlaceItems` | 设施列表 | `itemDataId`、`position`、`rotation`、`workerNum`、库存等 |
| `MissionProgress` | 主线任务列表 | 任务 ID、进度、完成/解锁标记 |
| `Progress` | 阶段解锁进度 | `progressIndex`、`curProgressToUnlock`（当前未在 UI 中暴露） |
| `Items` | 地面物品列表 | `itemId`、位置、数量等（当前未在 UI 中暴露） |
| `Upgrade / Interior` | 升级与内饰 | 名称、等级/解锁状态（当前未在 UI 中暴露） |
| `BodyGuard` | 保镖列表 | `slotIndex`、`healthNormalized` |
| `GameStats` | 统计项 | `statID`、`value` |
| `Tutorial / TutorialSaveData` | 教程 | 进度与解锁标记（当前未在 UI 中暴露） |
| `ShopName` | 商店名 | 字符串 |
| `Debt` | 债务列表 | 每项含 `curAmount` |

## 6. 数据映射与来源

程序运行时**不依赖游戏安装目录**，映射数据已静态内置：

- `app/core/item_names.py`
  - 181 个 ItemData 的中文名
  - 来源：`sharedassets1.assets` 中 ItemData 资源名里的数字 ID + 简体中文本地化表
- `app/core/mission_names.py`
  - 97 个任务的中文名、英文原名、`targetProgress`、`unlockRequired`
  - 来源：`level1` 中的 `MissionManager`、`globalgamemanagers.assets` 的类型映射、简体中文本地化表
- 提取工具曾使用 UnityPy / tpk_ar / fsspec 等做离线分析，这些库**不需要**安装到运行环境，程序本体只依赖 PySide6。

如果游戏版本更新导致任务或设施定义变化，需要重新从游戏资源生成映射。

## 7. 备份、恢复与安全

- 每次 `SaveManager.save()` 默认先备份原文件：
  - 路径：`%APPDATA%\GlassForge\backups`
  - 命名：`<原名>-YYYYMMDD-HHMMSS.es3.bak`，同秒重复时追加 `-2`、`-3`
- 原子写入：先写 `*.tmp`，再 `os.replace()` 替换原文件。
- JSON 使用 `allow_nan=False`，防止写出非法 `NaN / Infinity`。
- 存档库的“从备份恢复”在覆盖前会再次备份当前目标文件。
- 所有写入操作都建议先退出游戏或确保游戏没有处于自动保存瞬间。
- 内存助手只针对《Scam Center Simulator: UnderKingdom》本机单机进程。仍建议在修改前备份重要存档。

## 8. 技术架构

### 目录结构

```text
E:\GlassForge
├─ main.py                     # 入口：python main.py
├─ requirements.txt            # PySide6>=6.5
├─ README.md                   # 本程序梗概
├─ glassforge.ico              # 图标
└─ app
   ├─ application.py           # MainWindow、页面导航、最大/还原动画、窗口缩放、关闭清理
   ├─ config.py                # 应用名称/版本、仓库地址、存档路径、数据目录、资源路径
   ├─ core
   │  ├─ saves.py              # SaveManager、备份、原子保存、数值存取
   │  ├─ difficulty.py         # Difficulty 枚举读写、四种模式的名称与实测内置参数
   │  ├─ stats.py              # 每日修改次数统计
   │  ├─ memory.py             # Windows 进程枚举、通用内存扫描 / 读写（供底层复用）
   │  ├─ trainer.py            # 自动连接：进程发现、原生注入、命名管道 JSON 客户端
   │  ├─ native
   │  │  ├─ bridge.c           # 原生引导源码（Mono 运行时加载托管助手）
   │  │  ├─ agent.cs           # 进程内助手源码（反射读写字段、主线程应用开关）
   │  │  ├─ GlassForgeBridge.dll  # 由 bridge.c 编译出的 64 位引导组件
   │  │  └─ GlassForgeAgent-v3.dll # 由 agent.cs 编译出的托管助手（管道 v3）
   │  ├─ recognize.py          # Workers / PlaceItems 识别与字段读写
   │  ├─ item_names.py         # 设施/物品 ID → 中文名（181 项）
   │  ├─ mission_names.py      # 任务 ID → 名称/目标/解锁需求（97 项）
   │  ├─ updater.py            # GitHub Release 更新检查
   │  └─ weather.py            # wttr.in 天气请求
   └─ ui
      ├─ glass.py              # 星空背景、光斑、玻璃卡片绘制
      ├─ theme.py              # 颜色、QSS、主题持久化
      ├─ widgets.py            # Card、Badge、PageHeader、Toggle、Divider、toast、表格统一处理
      ├─ sidebar.py            # 主导航与子导航
      ├─ titlebar.py           # 自绘标题栏与窗口按钮
      ├─ transitions.py        # 页面切换快照动画
      ├─ chevron_dark.png      # 下拉箭头（深色）
      ├─ chevron_light.png     # 下拉箭头（浅色）
      └─ pages
         ├─ home.py            # 首页：日历/天气/统计/更新
         ├─ basic.py           # 基础修改
         ├─ advanced.py        # 高级修改
         ├─ recognize.py       # 设施员工
         ├─ mission.py         # 任务修改（新增）
         ├─ memory.py          # 全自动内存助手界面
         ├─ library.py         # 存档库
         ├─ toolbox.py         # 百宝箱
         └─ settings.py        # 设置/关于
```

### 运行机制

- `MainWindow` 创建 `Theme`、`Stats`、`SaveManager`，按与侧边栏一致的顺序创建页面并加入 `QStackedWidget`。
- 页面切换由 `Sidebar.currentChanged` 驱动；进入页面时调用可选的 `enter()` 钩子。
- 异步任务：
  - 首页天气与更新检查：`QThreadPool` + `QRunnable`，捕获异常并避免窗口关闭后发信号崩溃。
  - 内存助手：`TrainerWorker` 是 `QThread` 子类，独占命名管道读写；注入 / 状态轮询 / 开关请求在后台完成，通过队列化信号回到主线程刷新界面。关闭主窗口时 `MemoryPage.shutdown()` 断开管道，助手在下一帧自动还原实时开关。
- 内存助手内部：
  - `trainer.py` 用 `EnumProcesses` 找到游戏，`VirtualAllocEx + CreateRemoteThread + LoadLibraryW` 载入 `GlassForgeBridge.dll`；`GFStart` 通过 `mono_get_root_domain / mono_thread_attach / mono_domain_assembly_open / mono_runtime_invoke` 启动托管 `Agent.Start()`。
   - `agent.cs` 在游戏内创建 `DontDestroyOnLoad` 的 `AgentBehaviour`；`Update()` 在 Unity 主线程处理命令并应用实时开关。后台线程仅收发命名为 `GlassForgeAgent-v3` 的管道 JSON 行。版本化 DLL 文件名可避免旧游戏进程中的 Mono 程序集缓存，让新版工具能热注入正在运行的游戏。
  - 关键对象通过 `GameManager.Instance / PlayerManager.Instance / ShopSystem.Instance / WantedController.Instance / ElectricityManager.Instance / DayNightController.Instance` 定位；私有字段（速度、体力、Boss 血量、时钟间隔、警察检测）用反射读取或写入，公开 setter / 方法（`SetPlayerCurrency`、`ActivateUnlimitedStamina`、`SetCurrentWantedLevel`、`AddElectricity`、`SetLevel/SetExp`）优先调用以保持 UI 同步。
  - 游戏退出时 `OnApplicationQuit / Application.quitting` 会唤醒并释放管道线程，避免后台线程阻塞进程关闭。
- 本地编译工具（仅开发时需要，运行环境只需要已编译 DLL）：原生引导用 TinyCC 0.9.27，托管助手用 .NET Framework 4 `csc.exe` 引用游戏自带 `Assembly-CSharp.dll / UnityEngine.CoreModule.dll / Unity.TextMeshPro.dll / UnityEngine.UI.dll / UnityEngine.AudioModule.dll / UnityEngine.LocalizationModule.dll / Newtonsoft.Json.dll / netstandard.dll` 等；难度状态通过反射读取 `Active` 结构，避免额外程序集引用。临时编译工具未放入项目。
- 状态更新：
  - `SaveManager.saved` 通知当前页面重新读取；
  - 基础/高级/设施员工/任务修改成功后发出 `statsChanged`，首页刷新统计；
  - `Stats` 将计数写入 `%APPDATA%\GlassForge\stats.json`。
- 主题：`Theme.changed` 信号触发全局 QSS 重设、背景重绘、徽标/富文本摘要刷新；`Theme.save()` 写入 QSettings。

### 保存与字段识别

- 设施员工页的 `recognize.py` 通过真实键名 `Workers` / `PlaceItems` 定位数据，字段名从已知结构读取；找不到时再按字段特征兜底扫描。
- 员工能力采用 `ability.<AbilityName>.value` 形式访问，修改时自动调整 min/max。
- 任务页直接读取 `MissionProgress.value`，按 `id` 排序展示；未知 id 会显示“任务N”。

## 9. 验证记录

已进行的本地验证（使用临时脚本，未提交到仓库）：

- `python -m compileall -q app` 通过。
- 设施员工：
  - `测试.es3`：识别 65 名员工、156 个设施；按“床”过滤得到 81 条。
  - `_backup_1786931278.es3`：识别 133 名员工、356 个设施。
  - 修改员工金钱/能力、设施位置/工位数量并应用后，重新读取 JSON 校验通过。
- 任务修改：
  - `测试.es3` 读取到 87 条任务；按“钓鱼”过滤得到 6 条。
  - 手工修改任务 4（完成第一天的工作）并应用后，`currentProgress / isCompleted / unlocked` 正确写入。
  - “全部完成”后 87 条任务均完成；`当前进度 >= 目标进度`；“全部解锁”后全部 `unlocked=true`。
  - 其他存档字段（Worker、Day 等）保持完整。
- 存档修改界面实测（2026-12-20，使用 `测试.es3` 的 QA 副本；原始 5 个存档 SHA-256 前后完全一致）：
  - 基础修改：写入金钱 24,680.5、等级 77、天数 88、经验 1,234，以及虚拟货币价格 12.5 / 数量 1,000；JSON 全部正确，其他顶层字段不变。测试发现并修复了只改旧 `Currency`、未同步 `CurrencyD` 的问题。
  - 高级修改：把 `ShopName` 改为中文测试店名并写入成功；财富快报随之更新，任务进度正常显示。
  - 设施员工：识别 65 名员工、156 个设施；员工金钱 777,777、智力 4.5、饥饿 3.5、已驯服“否”写入成功；设施工位数量 7、位置 X −10.5、补货间隔 45、库存上限 99 写入成功；未修改的同行对象保持原样。
  - 任务修改：手工写入任务 4 的进度、解锁进度与完成 / 解锁状态成功；一键“全部解锁”使 87 条全部解锁；“全部完成”使 87 条全部完成并满足目标进度与解锁需求。
  - 备份：上述 7 次写入逐次生成唯一备份名（同秒自动追加 `-2` 等后缀），每次备份字节均等于写入前的存档；无 `.tmp` 残留。
  - 存档库：选中摘要显示正确；手动备份成功；导出副本成功且内容一致（自动补 `.es3` 后缀）；从原始备份恢复 QA 副本后字节一致，恢复前自动生成当前文件备份；删除一次性 QA2 副本成功，其他文件不受影响。
  - 实机回读：在非沙盒 QA2 副本用基础页写入金钱 43,210.75、等级 6、天数 5、经验 42 后载入游戏，HUD 显示“第 5 天 / 等级 6 / $43.21K”，内存助手回读 `money=43210.75, level=6, day=5, exp=42`，确认 `CurrencyD` 修复后修改在游戏中真正生效。沙盒存档会在载入时按游戏规则强制重置为 100M 金币，这是游戏自身行为。
  - 昼夜开关在真实运行时钟上复测：正常 2 秒前进约 0.068 游戏小时；2× 倍率前进约 0.135；冻结后 2 秒前进 0；关闭后恢复 0.068 并保持运行。
- 高级财富快报：含 `inf / nan` 的存档不再显示“总资产 nan”，改为忽略异常币种并标注。
- UI 实际渲染检查：深色、浅色主题，1180×760 与最小窗口尺寸 980×700。
- 首页统计、主题切换、页面切换、存档库摘要、内存页布局均在离屏或真实窗口渲染中检查过。
- 标题栏回归：修复最大化动画结束后 `_max_anim` 悬空引用；修复标题栏按钮点击冒泡被误判为拖动导致无法还原；修复最大化窗口双击被“先还原再最大化”。已验证最大化按钮与还原按钮可连续往返、双击最大化/还原、最大化标题栏拖动还原并跟随鼠标、动画期间连点不崩溃。
- 普通窗口交互回归（2026-12-20）：修复非最大化时侧栏导航、开关等子控件的左键按下事件冒泡到 `MainWindow.mousePressEvent`，被 `startSystemMove()` 当成窗口拖动并吞掉松手事件的问题。真实 Qt 鼠标事件验证：还原窗口下可连续切换页面并点击开关；最大化后导航、开关及还原后的页面切换均正常；标题栏按钮往返、双击、拖动还原全部通过。
- 内存写入回归（2026-12-20，游戏 v0.3.1 实机）：等级范围与经验校验改为读取游戏经验表（100 级），不再被当前债务阶段的 `maxLevel=10` 截断；写入高于阶段上限的等级时解锁完整等级表。实测 1→11→100→99→10、各级经验边界与越界拒绝；写入 11 级后继续获得经验可正常升到 12 级。隐身开启时通缉控件保持可用，写入 3 星会自动关闭隐身并在等待后仍保持 3 星；游戏 HUD 实测显示等级 100。金币与快捷加钱、无限体力、速度、昼夜倍率、冻结、金币保底、无限电力、Boss 保护均再次通过界面交互与实时回读。
- 难度修改与 UI 回归（2026-12-20，全部使用临时 QA 副本，原始 5 个 `.es3` 的 SHA-256 前后完全一致）：
  - 样本存档难度分布：`AAA.es3`/`neicunceshi1.es3`=简单(0)，两份 `_backup_1786931278*.es3`=普通(1)，`测试.es3`=沙盒(3)；样例未使用困难(2)，但游戏枚举完整为 0–3。
  - 从运行中的游戏实际读取四档参数：简单 `0 / 0.8 / 关闭 / 1.5 / 2.0`、普通 `1.0 / 1.0 / 1.5 / 1.0 / 1.0`、困难 `2.0 / 1.2 / 2.0 / 0.7 / 0.5`、沙盒 `0 / 0 / 关闭 / 999 / 1.0`（依次为利率系数、物价、通胀倍率、耐受系数、突袭计时；沙盒布尔=true）。代码构造函数里的默认值不是实际场景值，界面采用实机读到的场景值。
  - 基础修改页用真实控件为 5 个副本分别写入简单/普通/困难/沙盒，重新读取枚举、`__type`、其余字段全部正确；每次自动备份与写前字节一致。对含 `Infinity`/`NaN` 的两个旧备份可正常只改难度，异常字面量保留；新输入 `inf`/`nan` 仍被拒绝且文件不变。缺字段可补建，非法值 9 会标记“无法识别”并可通过选择有效模式修复。
  - 实机载入验证：把沙盒样本副本改为简单后用游戏 `SaveLoadManager.Load()` 载入，`DifficultyManager.CurrentDifficulty` 从 1 变为 0，实际 Active 参数与简单档完全一致；把异常备份副本改为困难后载入，Current=2，HUD 显示第 200 天/等级 60，游戏正常运行。
  - 内存页实时难度：`set_difficulty` 对 0/1/2/3 全部成功，状态实时反映上述 Active 参数；切换后恢复为普通。
  - UI 修复：基础修改页在 980×700 下可完整显示全部控件并保留滚动兜底；存档库摘要由易挤压的富文本表改为独立键值网格，修复长店名/异常值导致标签逐字竖排的问题，并显示难度、优先使用 `CurrencyD`；高级财富快报同步使用 `CurrencyD` 并显示难度；设施员工页首次进入自动识别，README 所述行为与实际一致。
- 自动内存助手（针对游戏 v0.3.1 实际运行进程，使用 QA 存档副本）：
  - 自动发现游戏、注入助手、跨场景保持连接；断开重连后实时开关自动复原，关闭游戏可正常退出。
  - 金币写入 123,456.78 → +1,000 为 124,456.78；快捷 +1 万生效；等级 99→100→99、经验 4208→123→4208 正确回读。
  - 体力开启后 `unlimited_stamina=true` 且 200/200，关闭后游戏原生标记复原；速度 2.5× 时 `walkSpeed` 3→7.5→3。
  - 隐身：先写入 3 星，开启后下一帧变为 0 星并停止追捕；开启期间注入新增 2 星，下一帧被清零；关闭后检测恢复。
  - Boss 战不死：关闭时受击 5→4；开启后受击响应为 4，下一帧自动回 5；关闭并受击保持 4，再开启可恢复满血。
  - 无限电力：20/3200 → 3200/3200；关闭后保持满电，不自动回退。
  - 昼夜倍率 2×：29.8 秒/小时 → 14.9 秒/小时；冻结 → 1e9；解冻并回 1× → 原值 29.8。
  - 金币保底：余额 100,000 开启，直接消费 500 后下一帧自动补回 100,000；关闭后停止补回。
  - 主界面真实交互验证：自动连接；写入与快捷按钮；体力、速度、隐身、Boss 保护、电力、昼夜倍率、冻结、进度、通缉、金币保底的开关 / 控件信号均成功驱动助手并回读实时值；1180×760 浅色实机渲染正常。

当前没有提交自动化测试套件；以上为手工/临时脚本验证。

## 10. 已知限制与注意事项

1. **任务和物品映射依赖游戏版本**：名称、目标进度、解锁需求来自本机安装的游戏资源；游戏更新后可能需要重新提取。
2. **任务进度数量差异**：示例存档有 87 条任务，游戏当前定义有 97 条；页面只展示存档中实际存在的任务。
3. **每日任务未纳入**：每日任务是运行时生成的，未发现可静态编辑的存档字段。
4. **未暴露的结构**：`Progress`、`Items`、`Upgrade`、`Interior`、`Tutorial` 等目前可在高级树预览中查看，但还没有专门的可视化编辑页。
5. **内存修改风险**：仅适用于单机，并假定游戏为当前验证的 Mono 版本；游戏更新后类或字段变化可能导致对应功能失效。助手在进程内执行，部分安全软件可能拦截；只应注入目标游戏进程。进程内修改不直接写入存档，重启游戏后数值恢复；正常退出游戏前请让游戏自行保存需要的进度。
6. **网络功能**：天气使用 `wttr.in`，更新检查使用 GitHub API；离线时会显示失败/离线状态，不影响其他功能。
7. **没有安装包**：当前从源码运行；如果需要 PyInstaller 打包，请把 `app/ui/chevron_dark.png`、`app/ui/chevron_light.png` 以及整个 `app/core/native/`（两个 DLL 必须在同目录）打入资源，并保持 `trainer.py` 的 `NATIVE_DIR` 能定位到它们。
8. **写入时机**：不要与游戏自动保存同时写入；修改前建议先关闭游戏或至少退出到主菜单。
9. **单机场景**：请勿用于任何联机、竞技或会损害他人数据的环境。

## 11. 维护与扩展

- 新增功能页时：
  1. 在 `app/ui/pages/` 创建页面类；
  2. 在 `Sidebar.add()` 中增加导航项，并确保 `MainWindow` 创建页面的顺序与侧边栏一致；
  3. 如有修改成功信号，连接 `statsChanged` 到 `HomePage.refresh_stats`；
  4. 在页面 `enter()` 中做按需加载，所有写入走 `SaveManager.save(..., backup=True)`。
- 修改字段识别：
  - 设施/员工字段在 `app/core/recognize.py` 的 `EMPLOYEE_FIELDS` / `FACILITY_FIELDS` 与 `label()` 中维护；
  - 设施中文名在 `app/core/item_names.py`；
  - 任务名/目标/解锁需求在 `app/core/mission_names.py`。
- 重新生成任务映射时，可分析游戏 `level1` 中的 `MissionManager`：任务定义顺序对应 `MissionProgress.id`；`Mission.targetProgress` 和 `Mission.unlockRequired` 位于任务本地化引用之后，名称通过简体中文本地化表解析。
- 主题外观集中在 `app/ui/theme.py`，通用控件在 `app/ui/widgets.py`。

## 12. 免责声明

GlassForge 仅用于用户本机单机游戏的存档备份、修复与个性化修改。使用者应自行承担修改存档和进程内存的风险，并自行确保备份。请勿将本工具用于联机作弊、破坏他人数据或任何违反游戏服务条款的用途。
