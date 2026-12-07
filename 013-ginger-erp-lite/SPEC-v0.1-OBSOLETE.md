# ⚠️ 已废弃，看 SPEC.md

# 生姜进销存管理系统 · 规格 v0.1

> 项目：013-ginger-erp-lite
> 复杂度：**L**（4 子系统 + 安全 + 性能 + 兼容性 + 外部数据）
> 状态：**草案，待审核**

---

## 一、这是什么

**把「进货 → 库存 → 销售 → 报表」串起来的单机系统。** 老板一个人用。

012 只记进货。这个要把**卖出去**也记上，于是能算：
- **现在库里还有多少姜**
- **这个月赚了多少**
- **哪个品种最赚钱**
- **哪个供应商的货最划算**

---

## 二、四个子系统（L 级的核心）

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  ① 进货管理  │ ──▶ │  ③ 库存计算  │ ◀── │  ② 销售管理  │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  ④ 报表分析  │
                    └─────────────┘
```

### ① 进货管理（子系统 1）
- 录入进货：日期、供应商、品种、重量(斤)、单价、运费、备注
- 列表 / 筛选（日期范围、供应商、品种）/ 删除
- **CSV 批量导入**（从 Excel 导出的历史数据）

### ② 销售管理（子系统 2）
- 录入销售：日期、客户、品种、重量(斤)、售价、备注
- 列表 / 筛选（日期范围、客户、品种）/ 删除
- **销售单价可以按「元/斤」或「元/公斤」录入**（复用 011 的换算）

### ③ 库存计算（子系统 3，**核心逻辑**）
- 某品种某时刻的库存 = 累计进货重量 − 累计销售重量
- **按品种分别算**，不是一个总数
- **允许负库存**（卖超了要能看出来，不能拦住用户）
- **换算损耗**：进货有损耗率，实际可卖 = 进货 × (1−损耗%)（复用 010 口径）

### ④ 报表分析（子系统 4）
- **月度汇总**：进货总额、销售总额、毛利、毛利率
- **品种分析**：每个品种的进货量/销售量/库存/毛利
- **供应商分析**：每个供应商的进货额、均价
- **客户分析**：每个客户的销售额、均价

---

## 三、安全要求（L 级必须有）

### S1 事务完整性
- 一次「录入」要么全成功，要么全失败
- **批量导入 CSV 时**：任一行失败 → **整批回滚**，不留半截数据
- 用 SQLite 事务（`BEGIN` / `COMMIT` / `ROLLBACK`）

### S2 数据备份与恢复
- **自动备份**：每次启动时，如果今天是第一次启动，备份数据库到 `backups/`，文件名 `ledger_YYYYMMDD_HHMMSS.db`
- **只保留最近 7 份**，更老的自动删除
- **手动备份按钮**：随时可以点，同样规则
- **恢复**：从 `backups/` 选一个文件恢复（覆盖当前库前**必须先备份当前库**）

### S3 数据校验
- 所有十进制用 TEXT 存（防浮点误差，012 的教训）
- 删除操作必须弹**原生确认框**
- 恢复操作必须弹**原生确认框**（破坏性操作）

### S4 边界
- 单笔重量上限 100000 斤
- 单笔价格上限 10000 元
- 单笔金额上限 1000000 元
- **超过要提示，不能静默截断**

---

## 四、性能要求（L 级必须有）

### P1 查询性能
- **1 万条进货 + 1 万条销售**（共 2 万条）下：
  - 列表首屏（最近 100 条）加载 **< 500ms**
  - 按日期范围筛选 **< 800ms**
  - 月度汇总报表 **< 1500ms**
  - 品种分析报表 **< 1500ms**

### P2 启动性能
- 冷启动到窗口可交互 **< 3 秒**（含自动备份检查）

### P3 批量导入
- 导入 5000 行 CSV **< 10 秒**

### P4 索引
- 必须为 `buy_date`、`sell_date`、`supplier`、`customer`、`variety` 建索引
- **验收时会用 `EXPLAIN QUERY PLAN` 检查是否真的走索引**

---

## 五、兼容性要求（L 级必须有）

### C1 Python 版本
- **Python 3.9 / 3.10 / 3.11 / 3.12 / 3.13 全部能跑**
- 不能用 3.10+ 才有的语法（`match`、`X | Y` 类型注解）
- **必须实测至少 3.9 和 3.13**

### C2 编码
- 所有源码 UTF-8（无 BOM）
- 所有 CSV 导出 UTF-8 with BOM
- **中文路径必须能正常工作**（数据库放中文目录、导出到中文目录）

### C3 显示
- 高 DPI（150% / 200% 缩放）下界面不糊、不截断

---

## 六、外部数据（L 级必须有）

### CSV 批量导入（进货 / 销售各一个）

**进货导入格式**（列顺序写死）：
```
日期,供应商,品种,重量(斤),单价(元/斤),运费(元),备注
```

**销售导入格式**：
```
日期,客户,品种,重量(斤),售价(元/斤),备注
```

**导入规则**：
- UTF-8 with BOM 或纯 UTF-8 都能读
- 表头行必须存在，列名必须完全匹配
- **任一行校验失败 → 整批回滚**，返回错误明细（行号 + 原因，最多显示前 10 条）
- **成功时**返回「导入 N 行」

---

## 七、数据的账本结构（新，比 012 复杂）

### 7.1 数据库文件
```
默认：<程序目录>/ginger_erp.db
环境变量：GINGER_ERP_DB 可覆盖
备份目录：<程序目录>/backups/
```

### 7.2 表结构（4 张主表）

```sql
-- 进货
CREATE TABLE IF NOT EXISTS purchases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    buy_date    TEXT NOT NULL,
    supplier    TEXT NOT NULL,
    variety     TEXT NOT NULL,
    weight_jin  TEXT NOT NULL,       -- 十进制原文
    unit_price  TEXT NOT NULL,
    freight     TEXT NOT NULL DEFAULT '0',
    loss_rate   TEXT NOT NULL DEFAULT '0',   -- 损耗率 %（新）
    note        TEXT,
    created_at  TEXT NOT NULL
);

-- 销售
CREATE TABLE IF NOT EXISTS sales (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sell_date   TEXT NOT NULL,
    customer    TEXT NOT NULL,
    variety     TEXT NOT NULL,
    weight_jin  TEXT NOT NULL,
    unit_price  TEXT NOT NULL,       -- 售价
    note        TEXT,
    created_at  TEXT NOT NULL
);

-- 品种（用于下拉，可选，若不做则从两表聚合）
-- 第一版：从 purchases 和 sales 聚合，不建独立表

-- 操作日志（审计，安全要求）
CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    at          TEXT NOT NULL,
    action      TEXT NOT NULL,       -- insert / delete / import / backup / restore
    target      TEXT NOT NULL,       -- purchases / sales / db
    detail      TEXT,
    affected    INTEGER              -- 影响行数
);

-- 索引（性能要求）
CREATE INDEX IF NOT EXISTS idx_p_date ON purchases(buy_date);
CREATE INDEX IF NOT EXISTS idx_p_supplier ON purchases(supplier);
CREATE INDEX IF NOT EXISTS idx_p_variety ON purchases(variety);
CREATE INDEX IF NOT EXISTS idx_s_date ON sales(sell_date);
CREATE INDEX IF NOT EXISTS idx_s_customer ON sales(customer);
CREATE INDEX IF NOT EXISTS idx_s_variety ON sales(variety);
```

---

## 八、计算口径（写死）

### 8.1 进货
```
可卖量 = 进货量 × (1 - 损耗率/100)
进货总成本 = 进货量 × 进货单价 + 运费
进货单位成本 = 进货总成本 ÷ 可卖量
```

### 8.2 销售
```
销售金额 = 销售重量 × 售价
```

### 8.3 库存
```
某品种库存(斤) = Σ(该品种进货的可卖量) - Σ(该品种销售重量)
```

### 8.4 毛利
```
某品种毛利 = Σ(该品种销售金额) - Σ(该品种已售部分的进货成本)
其中：已售部分的进货成本 = Σ(该品种销售重量) × 该品种进货单位成本（加权平均）
```

**加权平均成本算法**（写死）：
```
某品种加权平均单位成本 = Σ(该品种所有进货的总成本) ÷ Σ(该品种所有进货的可卖量)
```

### 8.5 精度
- 全程 `Decimal`
- 显示 `ROUND_HALF_UP` 2 位（金额）；重量保留原始精度；百分比 1 位

---

## 九、模块划分（L 级：按子系统分）

```
ginger_erp/
├── core/
│   ├── db.py           连接、建表、事务、备份/恢复
│   ├── model.py        Decimal 转换、校验
│   └── calc.py         成本/库存/毛利/加权平均（纯函数，无 IO）
├── purchase/           ← 子系统 1
│   ├── repo.py         进货 CRUD
│   ├── importer.py     进货 CSV 导入
│   └── view.py         进货界面
├── sale/               ← 子系统 2
│   ├── repo.py
│   ├── importer.py
│   └── view.py
├── inventory/          ← 子系统 3
│   ├── service.py      库存计算
│   └── view.py
├── report/             ← 子系统 4
│   ├── service.py      报表聚合
│   └── view.py
├── ui/
│   ├── app.py          主窗口（4 个标签页）
│   └── widgets.py      共用控件
└── main.py
```

**硬约束**：
- `core/calc.py` **不许 import sqlite3 / tkinter**（纯函数）
- `*/view.py` **不许出现 SQL**
- `core/db.py` **不许 import tkinter**

---

## 十、明确不做

多用户/登录、网络同步、云备份、条码扫描、打印、手机端、修改已有记录（改=删了重录）。

---

## 十一、验收要点（详见 ACCEPTANCE.md，预计 45+ 条）

覆盖：4 子系统功能、安全（事务/备份/恢复）、性能（4 项指标）、兼容性（2 个 Python 版本）、CSV 导入、精度、边界。

---

**状态**：草案 v0.1
**更新**：2026-12-06
**下一步**：推 GitHub → ChatGPT 规格会话审 → 盲审验收 → 专项审查（安全/性能）
