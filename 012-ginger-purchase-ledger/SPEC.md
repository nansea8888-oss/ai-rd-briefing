# 生姜进货台账 · 规格 v0.2

> 项目：012-ginger-purchase-ledger
> v0.1 审核：**BLOCKED**（1 BLOCKER + 2 MAJOR + 6 项 CSV 细节）
> 状态：**已全部整改**

---

## 整改对照

| # | 级别 | 审核要求 | 本版处理 |
|---|---|---|---|
| **R01** | **BLOCKER** | CSV 导出与三层架构冲突：业务层不得读写文件，但 CSV 由 logic.py 生成 | **§4.5 明确定义：CSV 写入是 logic.py 的显式例外** |
| **R02** | MAJOR | REAL 与 Decimal 冲突，SQLite REAL 是二进制浮点 | **§4.2 改用 TEXT 存十进制原文，读取后转 Decimal** |
| **R03** | MAJOR | 数据库路径契约不完整 | **§4.1 写死绝对/相对路径规则、目录不存在、不可写、初始化失败** |
| **R04** | MAJOR | CSV 细节：分隔符/引号/CRLF/空备注/数字格式/公式注入/重名 | **§4.6 逐条写死** |

**全部接受，无拒绝。**

---

## 一、这是什么

记录每一笔生姜进货：日期、供应商、品种、重量、单价、运费。工具负责存下来、算总成本、查询、统计、导 CSV。

---

## 二、模块划分（三层分离 + 一个显式例外）

```
ginger_ledger/
├── data.py      数据层：SQLite 建表、增删改查（只这里能碰 SQL）
├── logic.py     业务层：成本计算、统计、**CSV 导出（唯一允许写文件的模块）**
├── ui.py        界面层：tkinter，只调 logic，不碰 SQL、不碰文件
└── main.py      入口：建库、开窗口
```

### 2.1 【R01 整改】职责边界（写死，不许含糊）

| 模块 | 允许 | 禁止 |
|---|---|---|
| **data.py** | 所有 SQL、数据库连接、事务 | `import tkinter`、生成 CSV |
| **logic.py** | 成本计算、统计汇总、**写 CSV 文件（唯一例外）** | `import sqlite3`、`import tkinter` |
| **ui.py** | 建控件、读用户输入、调 logic、显示结果 | **任何 SQL 语句**、**任何 `open()` 写文件** |
| **main.py** | 组装、启动 | 业务逻辑 |

**为什么 logic.py 能写文件**：
> 审核指出「业务层不得直接读写文件」与「CSV 由 logic.py 导出」冲突。
> 本版明确：**数据库读写归 data.py；CSV 文件生成与写入是 logic.py 的显式例外，仅此一项。**
> 除此之外 logic.py 不得读写任何文件。

---

## 三、成本计算口径（不变）

```
单笔总成本   = 重量(斤) × 单价(元/斤) + 运费(元)
单笔单价成本 = 总成本 ÷ 重量          ← 含运费的真实每斤成本
```

**举例**：100 斤 × 3.00 + 运费 240 = **540.00 元**；单价成本 = **5.40 元/斤**

**全程 Decimal，只在显示时 `quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)`。**

---

## 四、契约（M 级的核心）

### 4.1 【R03 整改】数据库路径与异常（写死）

**路径决定顺序**：

```
1. 读环境变量 GINGER_DB
   ├─ 有值且是绝对路径（如 D:\temp\test.db）→ 直接用
   ├─ 有值且是相对路径（如 test.db）→ 相对「当前工作目录」解析成绝对路径
   └─ 删除该环境变量重跑 → 回到默认

2. 无 GINGER_DB → 默认 <程序目录>/ginger_ledger.db
   （程序目录 = main.py 所在目录的绝对路径，不是 cwd）
```

**目录不存在**：
- 父目录不存在 → **不自动创建，报错退出**，提示「数据库目录不存在：<路径>」
- **理由**：静默创建目录会让用户找不到数据库在哪

**数据库文件不可写**（只读、权限不足、被占用）：
- 捕获异常 → **报错退出**，提示「无法写入数据库：<路径>。原因：<异常信息>」
- **绝不静默切换位置**（审核明确要求）

**初始化失败**（建表语句出错、文件损坏）：
- 报错退出，提示「数据库初始化失败：<异常信息>」
- **不自动删除、不自动重建**（避免吞掉用户数据）

**所有错误都写到 stderr，退出码非 0。**

### 4.2 【R02 整改】字段类型（改 REAL 为 TEXT）

**原因**：SQLite 的 `REAL` 是 IEEE 754 二进制浮点，`Decimal('3.65')` 存进去再读出来会变成 `3.6500000000000001` 之类，精度丢失。审核明确指出。

**整改：所有十进制数字统一用 TEXT 存原始字符串，读出来再用 `Decimal()` 转。**

```sql
CREATE TABLE IF NOT EXISTS purchases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    buy_date    TEXT NOT NULL,
    supplier    TEXT NOT NULL,
    variety     TEXT NOT NULL,
    weight_jin  TEXT NOT NULL,          -- 十进制原文字符串，如 "100" / "2.35"
    unit_price  TEXT NOT NULL,          -- 同上
    freight     TEXT NOT NULL DEFAULT '0',
    note        TEXT,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_buy_date ON purchases(buy_date);
CREATE INDEX IF NOT EXISTS idx_supplier ON purchases(supplier);
```

**转换规则（写死）**：
- **写入**：界面拿到字符串 → `Decimal(s)` 校验 → **原样字符串存进 TEXT**（不做任何格式化，不 strip 掉小数位）
- **读出**：`Decimal(row['weight_jin'])` 参与计算
- **显示**：`quantize('0.01', ROUND_HALF_UP)`
- **禁止**：任何环节 `float()` 或 SQL 里做算术（`SUM(weight_jin)` 会隐式转浮点，**必须拉回 Python 算**）

**CHECK 约束怎么办**（TEXT 不能直接比较数值）：
- **校验放在 Python 层**（写入前用 Decimal 判断 > 0）
- 数据库层面只保留 `NOT NULL`，不写 CHECK（因为 TEXT 的 CHECK 无法正确比较数值）

### 4.3 表字段说明

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PK AUTOINCREMENT | |
| `buy_date` | TEXT | NOT NULL | `YYYY-MM-DD` |
| `supplier` | TEXT | NOT NULL | |
| `variety` | TEXT | NOT NULL | |
| `weight_jin` | TEXT | NOT NULL | 十进制原文 |
| `unit_price` | TEXT | NOT NULL | 十进制原文 |
| `freight` | TEXT | NOT NULL DEFAULT '0' | 十进制原文 |
| `note` | TEXT | 可空 | |
| `created_at` | TEXT | NOT NULL | `YYYY-MM-DD HH:MM:SS` |

### 4.4 单笔成本显示

列表和 CSV 里的「总成本」**不存库**，每次现算（避免存储冗余导致不一致）。

### 4.5 【R01 整改】CSV 导出的归属

**唯一例外，写死**：
```python
# logic.py 里唯一允许的文件写入
def export_csv(rows, out_dir) -> str:
    """把 rows 写成 CSV。返回完整文件路径。唯一允许写文件的地方。"""
```

**ui.py 只做**：拿到路径 → 显示在状态栏。**ui.py 不 open() 任何文件。**

### 4.6 【R04 整改】CSV 格式（逐条写死）

| 项 | 规定 |
|---|---|
| **模块** | **必须用标准库 `csv`**，不得手动 `','.join()` |
| **分隔符** | 英文逗号 `,` |
| **引号** | 标准 CSV 双引号转义：`csv.writer(f, quoting=csv.QUOTE_MINIMAL)` |
| **换行符** | **CRLF**（`open(..., newline='')` + `csv.writer` 默认 `\r\n`） |
| **编码** | **UTF-8 with BOM**（`encoding='utf-8-sig'`），Excel 直接打开不乱码 |
| **列顺序** | `日期,供应商,品种,重量(斤),单价(元/斤),运费(元),总成本(元),备注` |
| **金额格式** | 一律 `ROUND_HALF_UP` 保留 2 位：`540.00` |
| **重量格式** | **保留原始精度**（`Decimal` 原样输出，不补零、不截断）：`100`、`2.35`、`100.5` |
| **空备注** | 输出**空字符串**（不是 `None`、不是 `"None"`） |
| **【Excel 安全】公式注入防护** | 以 `= + - @ \t \r` 开头的**文本字段**（供应商/品种/备注），**前面加一个单引号 `'`** |
| **文件重名** | 同一秒内重复导出 → 文件名追加 `_1`、`_2`…，**不静默覆盖** |
| **文件名** | `台账_YYYYMMDD_HHMMSS.csv`（本地时间） |
| **导出范围** | **只导当前筛选结果**，不是全部 |

**公式注入示例**：
```
供应商 = "=cmd|'/c calc'!A1"
CSV 里写成 = "'=cmd|'/c calc'!A1"
（前面那个单引号让 Excel 当纯文本）
```

---

## 五、功能清单（6 项，不变）

### F1 新增记录
表单：日期（默认今天）/ 供应商 / 品种 / 重量 / 单价 / 运费 / 备注
校验通过 → 写库 → 清空表单 → 刷新列表 → 状态栏「已保存」

### F2 列表显示
表格显示，**按 buy_date 倒序，同日期按 id 倒序**
列：日期 / 供应商 / 品种 / 重量 / 单价 / 运费 / 总成本（2 位小数）

### F3 筛选查询
- 日期范围（起/止，可只填一个，均可空）
- 供应商（下拉，含「全部」）
- 品种（下拉，含「全部」）
- 点「查询」刷新；清空条件 = 全部

### F4 统计汇总
在列表上方显示：笔数 / 总重量(斤) / 总成本(元) / **平均每斤成本**（= 总成本 ÷ 总重量；总重量为 0 时显示「—」）

### F5 删除记录
选中一行 → 「删除」→ **弹确认框**（显示该笔的日期+供应商）→ 确认后删除 → 刷新列表+统计

### F6 导出 CSV
导出当前筛选结果 → 存程序目录 → 状态栏显示完整路径

---

## 六、校验规则（不变）

| 字段 | 规则 | 提示 |
|---|---|---|
| 日期 | 必填，`YYYY-MM-DD`，不能晚于今天 | 「日期格式应为 YYYY-MM-DD」/「日期不能晚于今天」 |
| 供应商 | 必填，去空格非空 | 「请填写供应商」 |
| 品种 | 必填，去空格非空 | 「请填写品种」 |
| 重量 | 必填，`0 < x ≤ 100000` | 「重量必须大于 0」/「重量过大」 |
| 单价 | 必填，`0 < x ≤ 10000` | 「单价必须大于 0」/「单价过大」 |
| 运费 | 可空（默认 `0`），`≥ 0` | 「运费不能为负数」 |
| 数值类 | 拒绝 `nan` / `inf` / 非数字 | 「请输入有效数字」 |

**实现要点**：用 `Decimal(raw)` + `is_finite()`，**不要先 `float()`**。

---

## 七、技术约束

| 约束 | 要求 |
|---|---|
| 零 pip 依赖 | 只用标准库（sqlite3 / tkinter / decimal / csv / datetime / os / sys） |
| 运行前提 | Python 3.9+（README 必须写明） |
| **数据落盘** | **必须**（SQLite），这是本项目核心 |
| 零网络 | 不 import socket/urllib/http/requests |
| 精度 | Decimal 全程 + ROUND_HALF_UP + 2 位显示 |
| 启动器 | `.bat` |

---

## 八、明确不做

多用户/登录、云同步、供应商独立表、图表、打印、**修改已有记录**（改 = 删了重录）。

---

## 九、验收要点

见 `ACCEPTANCE.md`。

---

**状态**：已按 R01~R04 整改，待复审
**更新**：2026-12-06
**v0.1 审核**：BLOCKED（1 BLOCKER + 2 MAJOR + 6 CSV 细节）
