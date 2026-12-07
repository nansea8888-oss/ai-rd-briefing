# 013 第 1 轮整改证据包（R01~R06）

- 整改对象：013-ginger-erp-lite，L 级验收第 1 轮 FAIL（45 条）
- 依据：`_过程/acceptance/VERDICT-01.md` 四、必须整改的关键问题 R01~R06
- 环境：Windows 11 26200 / i7-14700KF / 63.8 GB / 2560×1440 @150% / Python 3.13.17（兼容 3.9~3.12 另跑）
- 结论口吻：本证据只陈述**实际跑出的结果**，PASS/FAIL 由独立验收会话判定。

## 一、复现方式

```bat
cd /d E:\软件项目\013-ginger-erp-lite
set PYTHONPATH=%CD%

:: 全量（168 条；含原生确认框 5 条，会真实弹出对话框并自动点掉）
python -m unittest discover -s tests -t . -p "test_*.py" -v

:: 分组
python -m unittest tests.test_native_dialogs -v      &rem R04：B05/C05/C06/C07/F05
python -m unittest tests.test_ui_validation -v       &rem R06：J01~J21 真实保存控件
python -m unittest tests.test_safety -v              &rem R02/R03：F10/F14b/F15a/F15b/F15c/F08
python -m unittest tests.test_perf -v                &rem R05：G01/G06
python -m unittest tests.test_constraints -v         &rem R06：K02/K03/K05
python -m unittest tests.test_restart -v             &rem R06：A01/A02
python tests\ui_evidence_probe.py                    &rem R06：D06/D07/F16 截图与像素计数

:: H06/H07：150% / 200%
powershell -NoProfile -File tests\dpi_capture.ps1 -Percent 150 -Out .\_过程\evidence\013-developer\fix1\R06-H06-DPI150.png -Root %CD%
powershell -NoProfile -File tests\dpi_capture.ps1 -Percent 200 -Out .\_过程\evidence\013-developer\fix1\R06-H07-DPI200.png -Root %CD%
```

## 二、文件清单

| 文件 | 内容 |
|---|---|
| `unittest-full-py313.log` | Python 3.13.17 全量 168 条：`Ran 168 tests ... OK` |
| `unittest-full-py39.log` / `-py310` / `-py311` / `-py312` | Python 3.9.13 / 3.10.11 / 3.11.9 / 3.12.10 全量 168 条，均 OK |
| `detail-R04-native-dialogs.log` | 原生确认框 5 场景原始输出（hwnd/title/正文/按钮/截图路径） |
| `detail-R06-J-validation.log` | J01~J21 真实保存控件原始输出（提示/结果区/行数/仍可交互） |
| `detail-R02-R03-F-safety.log` | F10/F14b/F15a/F15b/F15c/F08 原始输出（含完整 SHA256） |
| `detail-R05-G-perf.log` | G01~G07 五次原始数据 + 中位数 |
| `detail-R06-K-constraints.log` | K02 execute 调用者、K03 网络计数、K05 sqlite_master 清单 |
| `detail-R06-A01-A02-restart.log` | A01 两个进程全部字段、A02 真实启动路径 |
| `detail-R06-D06-D07-F16-ui-probe.log` | D06/D07 颜色像素计数、F16 恢复前后报表 |
| `detail-R06-H06-H07-dpi.log` | DPI 150%/200% 截图尺寸 |
| `R04-*.png` | 5 张原生确认框截图（#32770，PrintWindow） |
| `R06-D06-ESTIMATED橙色.png` / `R06-D07-UNKNOWN红色.png` | 销售列表彩色标记截图 |
| `R06-F16-恢复后报表重载.png` | 恢复后报表界面截图 |
| `R06-H06-DPI150.png` / `R06-H07-DPI200.png` | 高 DPI 截图 |
| `SHA256SUMS.txt` | 以上文件哈希 |

## 三、逐条对照

### R01 / F16：恢复后报表残留旧数据（真 BUG，已改代码）

改动：`ui/app.py::refresh_all()` 增加 `report_tab.refresh()`；`_force_reload()` 清空全部 5 个标签页（含报表）并重置报表导出缓存；`report/view.py::refresh()` 清表后按上次报表类型重载，重载失败只提示不抛异常。

| 路径 | 实测（detail 日志 + 全量日志） |
|---|---|
| ① 正常恢复 | 恢复前脏值 700.00 → 恢复后 `月销售额=300.00`（与备份时点一致） |
| ② 首次刷新失败 | `refresh_all` 调用 2 次（第 1 次注入失败→强制重载成功），报表=300.00 |
| ③ 重载也失败 | 进入只读保护，提示「请重启程序」，**所有标签页行数=0**（报表已清空） |
| 4 个报表入口 | 月度汇总 / 品种分析 / 供应商分析 / 客户分析 逐个：脏数据 → 恢复 → 行内容与备份时点完全一致 |

### R02 / F15c：preRestore 重名只检查一次（真 BUG，已改代码）

改动：`core/db.py::_new_pre_restore_path()` 用 `while` 循环找未占用名字（同一时间戳 `_2`、`_3`…），绝不覆盖已有历史备份。

实测（固定时间戳 `20260101_010101`，预先放好 `base` 与 `_1` 两个历史备份）：

```
F15c 同一时间戳=20260101_010101 生成=..._2.db / ..._3.db
F15c 已有历史备份未被覆盖：base=True _1=True
F15c 清理后 preRestore 文件=[base, _1, _2, _3]   # cleanup 一个都没删
```

### R03：故障注入真实性

**F10**（第 6 步写回失败）：改为先把来源文件前 8192 字节真实覆盖到主库，再抛异常；随后用 preRestore 回滚并重连、双重校验。

```
F10 主库 SHA256 恢复前      = 414de3ce...b2c89c
F10 第6步失败瞬间（部分覆盖）= a52cff1d...a65e5   ← 主库确实被改过
F10 回滚后                  = b92a551b...fbd2a
F10 回滚后数据与恢复前一致=True（SQLite backup 重建）
F10 回滚后重连次数=1 integrity_check=ok 结构校验=ok
```

**F14b**（降级日志真实写失败）：生产代码删除「按 fault 跳过写日志」分支；测试在备份目录建同名**目录** `restore-log-20261208.txt`，`open(...,'a')` 真实失败。

```
F14b stderr="[只读保护] ... [Errno 13] Permission denied: ...restore-log-20261208.txt"
F14b 数据已恢复=True 只读保护=True 回复后二次回滚=无
```

### R04：原生确认框取证（B05 / C05 / C06 / C07 / F05）

`test_ui.py` 中 4 条 `mock.patch.object(messagebox,'askyesno')` 用例已删除；新增 `tests/native_dialog.py` + `tests/test_native_dialogs.py`：真实 `btn.invoke()` → 真弹 `#32770` → PrintWindow 截图 → EnumChildWindows 找「是(&Y)/否(&N)」→ `SendMessageW(BM_CLICK)`。

```
[R04-B05] title='确认删除' 正文=['是(&Y)','否(&N)','确定删除选中的进货记录（ID=1）吗？'] 点击='否(&N)' → 表格1行/库1行（未删）
[R04-C07] 点击='是(&Y)' → 表格0行/库0行（已删）
[R04-C05] 点击='是(&Y)' → 销售0行
[R04-C06] 点击='否(&N)' → 销售1行（未删）
[R04-F05] title='确认恢复' 正文含「来源：…ledger_20261208_004724.db」 点击='是(&Y)' → 数据回到备份时点=1行，生成 preRestore
```

### R05：性能口径

**G01**：改为真实 `<Button-1>` 点击标签页（先扫描出命中坐标）→ 切页 → 刷新 → 渲染完成。

```
G01 原始=['77.07','76.73','77.40','75.16','74.56'] 中位数=76.73ms 刷新次数=5（门限 500ms）
```
（含 `on_tab_changed` 新增的进货页刷新；点击后断言确实切到进货页。）

**G06**：每轮 `close → 覆盖为同一 pristine 副本（含 sqlite_sequence）→ open → 点「导入 CSV」`。

```
G06 第1..5轮 起始行数=10000 起始seq=10000 → 导入后行数=15000 seq=15000
G06 原始=['222.07','175.43','178.65','188.08','189.77'] 中位数=188.08ms（门限 10000ms）
```

### R06：其余取证缺口

| 条目 | 做法 | 实测 |
|---|---|---|
| A01 | 两个独立进程（write→退出→read），控件真实录入 | pid 50920 / 26240；purchases/sales 全字段一致=True |
| A02 | 真实 `python -m ginger_erp` 启动 | 目标库存在且 1 行；程序目录 `ginger_erp.db` 不存在；备份在指定中文目录 |
| D06 | 部分超卖 → tag `estimated` | 颜色 `#C87000`；毛利 `450.00（估算）`；截图橙色像素 **972** |
| D07 | 无进货销售 → tag `unknown` | 颜色 `#B00020`；毛利 `300.00（成本未知）`；截图红色像素 **778** |
| F08 | 子进程启动损坏库 | 退出码 **4**，stderr 提示，前后 SHA256 相同、文件仍在 |
| F13 | 6 类操作各自清空错误记录后独立触发 | 每条恰好 1 次「数据库处于异常状态，请人工处理」；状态栏红字 `#B00020`；随后清空列表真实查询得 1 行 |
| F15a | preRestore 生成失败 | 主库 SHA256 前后相同；用户历史文件仍在 |
| F15b | preRestore 校验失败 | 主库 SHA256 前后相同；无效 preRestore 残留 0；用户文件仍在 |
| H06/H07 | 重拍 150%/200% | `1792x1226` / `2382x1616`，文字清晰、按钮不裁 |
| J01~J21 | 真实保存控件提交 | 全部：未写入（行数不变）、结果区清空、随后合法保存成功（仍可交互） |
| J06 | 公斤价 3.1235 → 斤价 | 入库原文 `1.56175`（5 位，未截断） |
| K02 | connect 插桩 + 真实 UI 全流程（含原生确认删除） | execute 68 次，调用者仅 db.py/repo.py，`view.py` 命中 **0** |
| K03 | 网络插桩 + 全流程（含删除/导出/备份/恢复） | `{'socket': 0, 'urlopen': 0, 'http': 0}` |
| K05 | 查 `sqlite_master` | 12 个对象，`SUM(`/`AVG(` 命中 **0** |

## 四、仍未闭合 / 风险

1. 原生确认框取证需要**可见桌面**（无桌面/无人值守会话里 `#32770` 不会出现）；CI 场景应跳过该文件，改在人工桌面跑。
2. D06/D07 的颜色断言一部分依赖 `tag_configure` 配置值，一部分依赖截图像素计数（972/778 个目标色像素），未做 OCR 级的「字符串+颜色同像素」校验。
3. G01/G06 的耗时仍受机器负载影响；本轮中位数 76.73ms / 188.08ms，门限余量充足。
4. F10 回滚后的主库由 SQLite `backup` API 重建，**数据逐字段一致但文件字节不与恢复前相同**（测试已按此断言，不再要求哈希相等）。
5. J06 界面提示仍按 2 位显示（`已按 3.12 元/公斤 折算为 1.56 元/斤入库`）；数据库与列表原始值是 `1.56175`，未改展示格式以免影响 C02 既有断言。
