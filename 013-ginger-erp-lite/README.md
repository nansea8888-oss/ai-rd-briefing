# 生姜进销存管理系统（013-ginger-erp-lite）

单机版「进货 → 库存 → 销售 → 报表」工具，给一位老板使用。Tkinter 界面 + SQLite 存储，Python 3.9~3.13 全兼容。

## 现在就能跑

```bat
:: 双击「启动-进货系统.bat」，或命令行：
python -m ginger_erp
```

首次启动会在程序目录生成 `ginger_erp.db` 和 `backups/`。

## 数据库路径规则

| 环境变量 | 含义 |
|---|---|
| `GINGER_ERP_DB` | 数据库路径；相对路径按**当前工作目录**解析；不设则 `<程序目录>/ginger_erp.db` |
| `GINGER_ERP_BACKUP_DIR` | 备份目录；不设则 `<程序目录>/backups` |
| `GINGER_ERP_DPI` | 高 DPI 缩放百分比（150 / 200）；不设时自动读取系统 DPI |
| `GINGER_ERP_OFFSCREEN` | `1` 时窗口移到屏幕外（自动化测冷启动用，不影响功能） |
| `GINGER_ERP_READY_FILE` | 指定文件路径，窗口可交互后写入就绪时间戳（自动化取证用） |

启动失败退出码：

| 码 | 含义 |
|---|---|
| 2 | 数据库目录不存在（不自动创建） |
| 3 | 数据库文件 / 目录不可写（不静默换位置） |
| 4 | 数据库损坏或不是本系统账本（禁止自动重建/删除） |
| 5 | 本次运行处于只读保护模式（下次启动会提示上次异常退出） |

## 功能

- **进货**：日期 / 供应商 / 品种 / 重量 / 单价 / 运费 / 损耗率 / 备注；列表（日期倒序、同日 id 倒序）；日期+供应商+品种三条件 AND 筛选；删除（原生确认框）；CSV 导入导出。
- **销售**：斤价或公斤价录入（公斤价用 `Decimal` ÷2 转斤价，允许 5 位小数）；列表带销售成本与毛利、估算/未知标记；同样支持筛选、删除、CSV。
- **库存与成本**：按品种算库存量（可卖量口径）、库存成本、移动加权均价。
- **报表**：月度汇总（进货额/销售额/毛利/毛利率，含「已知成本毛利 / 含估算毛利」两行）、品种分析（12 字段）、供应商分析、客户分析。
- **数据库**：手动备份、从备份恢复、审计日志查看、只读保护模式。

## 成本算法（要点）

- 全量时间重放：日期 → 进货先于销售 → id 升序。
- 移动加权平均；**恰好售罄**时销售成本直接取剩余总成本（避免 `w × avg` 的 Decimal 尾差），售罄后 `qty=0, cost=0, avg=None`。
- 负库存补货：先填欠量，填坑成本按比例分摊，超出部分才成为新库存；全部填坑时成本归零、均价为空（不除零）。
- 成本 / 毛利不落库，每次现算。

## 备份与恢复

- 一致性备份走 SQLite 在线备份 API；备份后做 `PRAGMA integrity_check` + 本系统账本结构校验。
- 每天启动自动备份一次（同一天多次启动不重复）；普通备份保留 7 份，`ledger_preRestore_*` 永不自动删除。
- 恢复流程：校验来源 → 生成 `preRestore` 保命备份 → 双重校验 → 写回 → 重连自检 → 写 `restore` 审计。
  第 6/7 步失败自动回滚并重连双重校验；回滚也失败进**只读保护**（所有写操作拒绝）。
- 审计日志写失败时降级写 `backups/restore-log-YYYYMMDD.txt`；降级日志也失败则进只读保护，不再次回滚。

## 架构约束

- `core/calc.py`：纯计算，无 `sqlite3`、无 `tkinter`、无 IO。
- `core/db.py`：不 import tkinter。
- `*/view.py`：不写 SQL、不 `open()`；全部经 repo / service。
- 十进制字段一律 TEXT 原文存储、`Decimal` 计算，SQL 里不出现 `SUM(` / `AVG(`。
- 只有逻辑层（`purchase/repo.py`、`sale/repo.py`、`inventory/service.py`、`report/service.py` 经 `core/csvio.py`）写 CSV。

## 测试

```bat
set PYTHONPATH=%CD%
python -m unittest discover -s tests -p "test_*.py" -v
```

| 文件 | 覆盖 |
|---|---|
| `tests/test_core.py` | D01~D16 成本算法、E01~E07 报表 |
| `tests/test_data.py` | A/B/C/I/J 路径、录入、导入、校验 |
| `tests/test_safety.py` | F01~F18 事务、备份、恢复故障注入、只读保护 |
| `tests/test_constraints.py` | K01~K05 架构约束（含运行期插桩、零网络） |
| `tests/test_compat.py` | H08 中文路径、H09 编码、A01 重启持久化 |
| `tests/test_ui.py` | 真实控件操作（Entry.insert / Button.invoke / Treeview） |
| `tests/test_perf.py` | G01~G07 性能（5 次原始 + 中位数）+ Q1~Q6 EXPLAIN |

辅助脚本：

- `tests/make_data.py`：固定种子 `20261206`、固定区间 2024-07-01~2026-06-30 造 1 万进货 + 1 万销售。
- `tests/compat_check.py`：5 个 Python 版本逐一验证 import / 窗口 / test_core。
- `tests/dpi_capture.ps1`：150% / 200% 缩放截图取证。
- `tests/sample_data.py`：生成少量演示数据。

## 兼容性

本机实测：Python **3.9.13 / 3.10.11 / 3.11.9 / 3.12.10 / 3.13.17**，三个检查项（import / 窗口启动 / test_core）全部通过。

## 已知限制

- 不支持修改已有记录（改 = 删了重录）。
- 允许负库存；负库存期间的销售毛利标记为估算/未知，不追溯。
- 单机、无多用户、无网络。
