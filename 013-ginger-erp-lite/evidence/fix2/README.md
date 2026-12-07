# 013 第 2 轮整改证据包（R07 / R08）

- 项目：013-ginger-erp-lite（生姜进销存管理系统）
- 依据：`VERDICT-01.md`（第二轮）四、最后三条整改指令；基线 SPEC v0.5 + ACCEPTANCE v2.1 冻结
- 本轮范围：只处理 F16（实现缺陷）与 F15a / F15b（原始证据缺口）
- 环境：Windows 11 26200 / 2560×1440 @150% / Python 3.13.17（另跑 3.9.13、3.10.11、3.11.9、3.12.10）
- 口吻：本证据只陈述**实际跑出的结果**；PASS / FAIL 由独立验收会话判定

## 一、代码改动（只动 F16 相关两处 + 测试）

| 文件 | 改动 |
|---|---|
| `ginger_erp/report/view.py` | `ReportTab.refresh(raise_on_error=False)`：失败时先清空表格、`export_header`、`export_rows`；`raise_on_error=True` 时继续抛出，`False`（默认，普通标签页切换）保持友好提示 |
| `ginger_erp/ui/app.py` | `refresh_all(raise_report_errors=False)` 透传给报表页；`_force_reload()` 用 `raise_report_errors=True`；`after_restore()` 正常恢复走 `refresh_all(raise_report_errors=True)`，强制重载再失败 → `enter_read_only` + 清空全部标签页 + 「请重启程序」 |
| `tests/test_ui.py` | F16 故障注入改为**真实报表加载函数** `ginger_erp.report.service.monthly_summary`；新增两条路径断言、普通切换提示、`refresh()` 契约；删除旧的「替换 refresh_all / _force_reload 整层」写法 |
| `tests/test_safety.py` | F15a / F15b 打印完整 SHA256、用户历史文件绝对路径与存在性、本次无效 preRestore 路径与「不存在」断言 |
| `tests/test_native_dialogs.py` | 截图输出目录 fix1 → fix2（避免覆盖第 1 轮已验收证据；fix1 文件已核对恢复原样） |
| `tests/ui_evidence_probe.py` | 输出目录 fix1 → fix2 |

业务代码只改了「报表重载失败如何传播」这一条链路；其余 104 条已通过项涉及的代码未改。

## 二、R07 / F16 两条路径实测

日志：`detail-R07-F16-exception-propagation.log`（`python -m unittest tests.test_ui.ReportRefreshAfterRestoreTest -v`，6 条，全部 ok）

### 路径①：首次报表加载失败 → 强制重载成功

```
F16① 首次报表加载失败→强制重载成功：monthly_summary 调用=2 次，失败瞬间行数=0 导出缓存=[]，重载后报表=300.00
```

- 故障注入点：`tests/test_ui.py` 内 `mock.patch.object(report_service, 'monthly_summary', flaky)`，第 1 次调用抛 `RuntimeError`，第 2 次调用真实函数
- 失败瞬间断言：报表行数 `0`、`export_header=[]`、`export_rows=[]`（旧数据与导出缓存不残留）
- 重载后断言：未进入只读；月销售额 `300.00`（与备份时点一致）；`export_rows` 含 `['月销售额', '300.00']` 且不含脏值 `700`

### 路径②：首次与第二次报表加载均失败 → 只读保护

```
F16② 两次报表加载均失败→只读保护：调用=2 次，失败瞬间=[(0, [], []), (0, [], [])]，最终报表行数=0 导出缓存=([], []) 只读=True 提示='界面重新加载失败：注入：报表加载失败 #2\n请重启程序'
```

- 断言：`db.read_only=True`；状态栏含「只读保护」；错误框含「请重启程序」；两次失败瞬间均为 `(0, [], [])`；最终 5 个标签页行数全为 0

### 普通标签页切换（不得升级为只读）

```
F16 普通切换失败：提示='报表重新加载失败，请重新生成：注入：普通切换加载失败' 报表行数=0 导出缓存=([], []) 只读=False
```

真实 `Notebook.select(报表页)` → `on_tab_changed` → `refresh()`（默认 `raise_on_error=False`）。

## 三、R08 / F15a、F15b 原始证据

日志：`detail-R02-R03-F-safety.log`（`python -m unittest tests.test_safety -v`，22 条，全部 ok）

### F15a（preRestore 生成失败：主库不动、用户文件保留）

```
F15a 主库 SHA256（恢复前）=07453c4f29c4776aaa00525e586e8fc819d40d7796916e71548429bfdcf7d737
F15a 主库 SHA256（失败后）=07453c4f29c4776aaa00525e586e8fc819d40d7796916e71548429bfdcf7d737
F15a 两值相等=True
F15a 用户历史文件=E:\DevCache\temp\ginger_erp_test_ipfv2msp\backups\ledger_20261208_010858.db
F15a 用户历史文件存在=True
F15a 拒绝原因=生成恢复前备份失败：fault injection: preRestore failed
```

### F15b（preRestore 校验失败：主库不动、无效文件删除、用户文件保留）

```
F15b 主库 SHA256（恢复前）=d7e7bfe3d968b1cf474ac3aae6dc8d5688a1adfd75741a66fd45a322b135b747
F15b 主库 SHA256（失败后）=d7e7bfe3d968b1cf474ac3aae6dc8d5688a1adfd75741a66fd45a322b135b747
F15b 两值相等=True
F15b 本次无效preRestore=E:\DevCache\temp\ginger_erp_test_5xhok8yj\backups\ledger_preRestore_20261208_010859.db
F15b 本次无效preRestore存在=False（断言：已删除）
F15b 无效preRestore残留=0
F15b 用户历史文件=E:\DevCache\temp\ginger_erp_test_5xhok8yj\backups\ledger_20261208_010858.db
F15b 用户历史文件存在=True
F15b 拒绝原因=恢复前备份校验失败（已删除本次无效备份）：完整性校验失败：file is not a database
```

说明：两个用例都用 `TempEnv` 临时目录，路径中的目录在用例结束后随临时目录清理，属正常；断言发生在清理前。

## 四、回归

`RUN-SUMMARY.txt`：五个 Python 版本各 **169 条**，全部 `OK`（原 168 条 + 新增 1 条 F16 契约用例）。

| 版本 | 结果 | 耗时 |
|---|---|---|
| 3.9.13 | Ran 169 tests, OK | 53.7s |
| 3.10.11 | Ran 169 tests, OK | 47.9s |
| 3.11.9 | Ran 169 tests, OK | 53.5s |
| 3.12.10 | Ran 169 tests, OK | 49.3s |
| 3.13.17 | Ran 169 tests, OK | 49.6s |

命令：

```bat
cd /d E:\软件项目\013-ginger-erp-lite
set PYTHONPATH=%CD%
set PYTHONIOENCODING=utf-8
python -u -m unittest discover -s tests -t . -p "test_*.py" -v
```

## 五、文件清单

| 文件 | 内容 |
|---|---|
| `unittest-full-py39/310/311/312/313.log` | 五版本各 169 条原始日志（含解释器版本行） |
| `RUN-SUMMARY.txt` | 五版本退出码与末 4 行摘要 |
| `detail-R07-F16-exception-propagation.log` | F16 六条用例原始输出（含两条通路的断言值） |
| `detail-R02-R03-F-safety.log` | F10/F14b/F15a/F15b/F15c/F08 原始输出（完整 SHA256） |
| `detail-R04-native-dialogs.log` | 原生确认框 B05/C05/C06/C07/F05 原始输出 |
| `detail-R05-G-perf.log` | G01/G06 五次采样与中位数 |
| `detail-R06-A01-A02-restart.log` | A01/A02 两进程字段一致性 |
| `detail-R06-J-validation.log` | J01~J21 真实保存控件原始输出 |
| `detail-R06-K-constraints.log` | K02/K03/K05 约束检查输出 |
| `detail-R06-D06-D07-F16-ui-probe.log` | D06/D07 颜色像素计数 + F16 恢复后报表 |
| `detail-R06-H06-H07-dpi.log` | 150% / 200% 截图尺寸 |
| `R04-*.png`（5 张） | 本轮重拍的原生确认框截图 |
| `R06-D06-ESTIMATED橙色.png` / `R06-D07-UNKNOWN红色.png` | 销售列表彩色标记 |
| `R06-F16-恢复后报表重载.png` | 恢复后报表=300.00（状态栏「恢复成功」） |
| `R06-H06-DPI150.png` / `R06-H07-DPI200.png` | 高 DPI 截图 |
| `SHA256SUMS.txt` | 以上文件（除本清单自身）的 SHA256 |

第 1 轮证据 `fix1/` 未被本轮覆盖；`fix1/R04-*.png` 已按发布版本核对恢复。

## 六、未覆盖 / 风险

1. 原生确认框取证依赖可见桌面；无人值守会话里 `#32770` 不会出现。
2. F16 的两次失败路径以 `RuntimeError` 注入真实 `monthly_summary`，未覆盖「数据库文件在恢复后立刻损坏」的物理故障；该场景由 F12 回滚校验用例单独覆盖。
3. 五版本耗时受机器负载影响，仅作记录，不作性能门限。
4. 本轮核对发现：第 1 轮 `fix1/SHA256SUMS.txt` 中有 3 条（B05、C07、F05）与 fix1 已发布的 R04 PNG 不一致（SUMS 生成时间 00:55:05，PNG 重拍时间 00:55:33–39，属第 1 轮遗留）。本轮未改动 fix1 已发布内容；本地 fix1 的 5 张 R04 图曾被本轮测试误覆盖，已按远端已发布字节恢复并逐一核对。
