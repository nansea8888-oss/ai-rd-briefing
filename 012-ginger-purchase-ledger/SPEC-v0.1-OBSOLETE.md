# ⚠️ 已废弃，看 SPEC.md

# 生姜进货台账 · 规格 v0.1

> 项目：012-ginger-purchase-ledger
> 复杂度：**M**（多模块 + 有输入输出契约 + 验收 12 条）
> 状态：**草案，待审核**

---

## 一、这是什么

**记录每一笔生姜进货的账本。** 老板从批发市场拿货，回来录入：日期、供应商、品种、重量、单价、运费。工具负责：

1. **存下来**（下次打开还在）
2. **算清每笔的总成本**
3. **按时间/供应商/品种查**
4. **汇总统计**（本月花了多少、各供应商多少钱）
5. **导出 CSV**（发给别人看，或用 Excel 打开）

---

## 二、为什么需要

现在靠纸笔或微信记录，问题：
- 月底算不清这个月进货花了多少
- 记不清哪个供应商涨价了
- 想比较不同品种的进货价，翻记录太累

---

## 三、模块划分（M 级：三层分离）

```
ginger_ledger/
├── data.py      数据层：SQLite 建表、增删改查
├── logic.py     业务层：成本计算、统计汇总、CSV 导出
├── ui.py        界面层：tkinter 窗口，只调 logic，不碰 SQL
└── main.py      入口：建库、开窗口
```

**硬要求**：
- **界面层不得出现 SQL 语句**
- **数据层不得出现 tkinter**
- **业务层不直接读写文件，通过数据层**

---

## 四、数据库契约（这是 M 级的"输入输出契约"）

### 4.1 数据库位置

```
默认：<程序目录>/ginger_ledger.db
可用环境变量 GINGER_DB 覆盖（便于测试）
```

### 4.2 表结构（`purchases`）

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | 主键 |
| `buy_date` | TEXT | NOT NULL | 日期，格式 `YYYY-MM-DD` |
| `supplier` | TEXT | NOT NULL | 供应商名 |
| `variety` | TEXT | NOT NULL | 品种（如：小黄姜、大黄姜） |
| `weight_jin` | REAL | NOT NULL, > 0 | 重量（斤） |
| `unit_price` | REAL | NOT NULL, > 0 | 单价（元/斤） |
| `freight` | REAL | NOT NULL, DEFAULT 0, >= 0 | 运费（元） |
| `note` | TEXT | 可空 | 备注 |
| `created_at` | TEXT | NOT NULL | 录入时间 `YYYY-MM-DD HH:MM:SS` |

### 4.3 建表语句（写死，不许改）

```sql
CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    buy_date TEXT NOT NULL,
    supplier TEXT NOT NULL,
    variety TEXT NOT NULL,
    weight_jin REAL NOT NULL CHECK (weight_jin > 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    freight REAL NOT NULL DEFAULT 0 CHECK (freight >= 0),
    note TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_buy_date ON purchases(buy_date);
CREATE INDEX IF NOT EXISTS idx_supplier ON purchases(supplier);
```

### 4.4 CSV 导出格式（契约）

**文件名**：`台账_YYYYMMDD_HHMMSS.csv`
**编码**：**UTF-8 with BOM**（Excel 直接打开不乱码）
**列顺序（写死）**：

```
日期,供应商,品种,重量(斤),单价(元/斤),运费(元),总成本(元),备注
```

**总成本算法**：`weight_jin * unit_price + freight`
**保留 2 位小数**

---

## 五、成本计算口径（写死）

```
单笔总成本 = 重量(斤) × 单价(元/斤) + 运费(元)
单笔单价成本 = 总成本 ÷ 重量        ← 含运费的真实每斤成本
```

**举例**：
```
100 斤 × 3.00 元/斤 + 运费 240 元
总成本 = 300 + 240 = 540.00 元
单价成本 = 540 ÷ 100 = 5.40 元/斤
```

**要求**：用 `Decimal` 算，只在显示时保留 2 位（`ROUND_HALF_UP`），中间不舍入。

---

## 六、功能清单（6 项）

### F1 新增记录
- 表单：日期（默认今天）、供应商、品种、重量、单价、运费、备注
- 校验通过后写入数据库
- 写成功后：清空表单、刷新列表、状态栏提示「已保存」

### F2 列表显示
- 表格显示所有记录，**按日期倒序**（最近的在前）
- 列：日期 / 供应商 / 品种 / 重量 / 单价 / 运费 / 总成本
- **总成本列显示 2 位小数**

### F3 筛选查询
- 三个筛选条件（可组合）：
  - 日期范围（起 / 止，可只填一个）
  - 供应商（下拉选择，含「全部」）
  - 品种（下拉选择，含「全部」）
- 点「查询」按钮刷新列表
- 清空条件 → 显示全部

### F4 统计汇总
- 显示在当前筛选结果上方：
  - 笔数
  - 总重量（斤）
  - 总成本（元）
  - **平均每斤成本**（= 总成本 ÷ 总重量）

### F5 删除记录
- 选中一行 → 点「删除」→ **弹确认框** → 确认后删除
- 删除后刷新列表和统计

### F6 导出 CSV
- 导出**当前筛选结果**（不是全部）
- 文件保存到程序目录，文件名带时间戳
- 导出成功后状态栏显示完整路径

---

## 七、校验规则

| 字段 | 规则 | 提示 |
|---|---|---|
| 日期 | 必填，`YYYY-MM-DD` 格式，不能是未来日期 | 「日期格式应为 YYYY-MM-DD」/「日期不能晚于今天」 |
| 供应商 | 必填，去空格后非空 | 「请填写供应商」 |
| 品种 | 必填，去空格后非空 | 「请填写品种」 |
| 重量 | 必填，> 0，≤ 100000 | 「重量必须大于 0」/「重量过大」 |
| 单价 | 必填，> 0，≤ 10000 | 「单价必须大于 0」/「单价过大」 |
| 运费 | 可空（默认 0），≥ 0 | 「运费不能为负数」 |
| 重量/单价/运费 | 必须是有效数字，拒绝 NaN/Infinity | 「请输入有效数字」 |

---

## 八、技术约束

| 约束 | 要求 |
|---|---|
| **零 pip 依赖** | 只用标准库（sqlite3 / tkinter / decimal / csv / datetime） |
| **运行前提** | Python 3.9+ |
| **数据落盘** | **允许且必须**（SQLite 文件），这是本项目的核心 |
| **零网络** | 不 import socket/urllib/http/requests |
| 精度 | Decimal + ROUND_HALF_UP |
| 编码 | CSV 必须带 BOM，数据库文本用 UTF-8 |
| 启动器 | 提供 `.bat` |

---

## 九、明确不做

| 不做 | 原因 |
|---|---|
| 多用户/登录 | 单人用 |
| 云同步 | 零网络 |
| 供应商独立管理表 | 第一版从记录里聚合 |
| 图表可视化 | 第一版不做 |
| 打印 | 第一版不做 |
| 修改已有记录 | **第一版只支持新增和删除**（改 = 删了重录） |

---

## 十、验收要点（详见 ACCEPTANCE.md）

1. 新增一笔，重开程序还在（持久化）
2. 总成本算对（含运费）
3. 单价成本算对（含运费摊进去）
4. 列表按日期倒序
5. 三个筛选能单独用、也能组合
6. 统计数字与列表一致
7. 删除有确认框
8. 导出的 CSV 列顺序正确、带 BOM、Excel 能开
9. 非法输入全部拦截
10. 日期不能是未来
11. 三层分离（界面无 SQL、数据层无 tkinter）
12. 零网络

---

**状态**：草案 v0.1
**更新**：2026-12-06
**下一步**：推 GitHub → ChatGPT 规格会话审
