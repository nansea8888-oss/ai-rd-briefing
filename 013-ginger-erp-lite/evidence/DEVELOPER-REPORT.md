# 013 生姜进销存 · 开发者自测报告

> 角色：开发者（DeepSeek）。本文只陈述**实际跑出的结果**，不判定验收 PASS/FAIL——验收由独立会话按 ACCEPTANCE v2.1 判定。
> 提交：`623b5c9 feat(013): 生姜进销存管理系统 v1.0 ...`
> 环境：Windows 11 26200 / Intel i7-14700KF (20C/28T) / 63.8 GB / Samsung SSD 990 EVO Plus 1TB / Python 3.13.17

---

## 一、写了什么

```
ginger_erp/                   2 515 行
├── core/db.py                路径解析、建表、事务、审计、备份/恢复、只读保护、异常退出标记
├── core/model.py             Decimal 转换 + §6 逐字段校验 + 显示格式
├── core/calc.py              纯计算：可卖量、移动加权、A-1/A-2/B/C、负库存补货、全量重放
├── core/csvio.py             CSV 导出（UTF-8 BOM）
├── core/csvread.py           编码探测 + 表头/空行/错误汇总
├── purchase/{repo,importer,view}.py
├── sale/{repo,importer,view}.py
├── inventory/{service,view}.py
├── report/{service,view}.py
├── ui/{app,widgets}.py       窗口装配、状态栏、只读保护、备份/恢复入口、DPI
└── main.py / __main__.py

tests/                        2 103 行
├── test_core.py              D01~D16 + E01~E07
├── test_data.py              A/B/C/I/J + 路径与退出码
├── test_safety.py            F01~F18（含故障注入）
├── test_constraints.py       K01~K05（含运行期插桩、零网络计数）
├── test_compat.py            H08/H09 + A01 重启持久化
├── test_ui.py                真实控件操作（Entry.insert / Button.invoke / Treeview / Label.cget）
├── test_perf.py              G01~G07 + Q1~Q6 EXPLAIN
├── make_data.py              固定种子 20261206、固定区间 2024-07-01~2026-06-30
├── compat_check.py           5 个 Python 版本 import / GUI / test_core
├── dpi_capture.ps1           150% / 200% 缩放截图
└── sample_data.py            演示数据

README.md / 启动-进货系统.bat
```

**三条易错点的落地**（已用测试钉死）：

1. **恰好售罄**：`w == qty` 走 A-1，`sales_cost = cost`，`qty=0, cost=0, avg=None`（`core/calc.py::apply_sale`）。
2. **负库存补货**：`in_sellable <= shortage` 全填坑 → `cost=0, avg=None`（不除零）；超出部分按 `shortage/in_sellable` 比例分摊成本（`core/calc.py::apply_purchase`）。
3. **十进制**：全部 TEXT 原文存储，`Decimal` 计算；源码无 `SUM(` / `AVG(`（K05 扫描 0 命中）。

---

## 二、关键自测结果（原始输出）

```
$ python -m unittest discover -s tests -t . -p "test_*.py" -v
Ran 135 tests in 19.304s
OK
```

### D 组（核心算法）

```
D05 sales_cost=10 qty=0 cost=0 avg=None flag=EXACT
D03/D04 cost=200.00  profit=100.00  flag=EXACT
D02 sellable=95  cost=440.00  avg=4.6316
D08 qty=0    cost=0    avg=None
D09 qty=50   cost=100  avg=2.0000
D12 qty=170  cost=540  avg=3.1765
D14 qty=-40  cost=0    avg=None
D15 小黄姜 2.0000 / 大黄姜 4.0000（互不影响）
D16 12-02 毛利 100.00（12-03 再进货后不变）
D10 删进货后：成本 0，毛利 150.00，UNKNOWN
```

### E 组（报表）

```
E01 月进货额=1130.00 月销售额=900.00 月毛利=302.00 月毛利率=33.6%
E01 UI rows={'月进货额': '1130.00', '月销售额': '900.00', '月毛利': '302.00',
             '月毛利率': '33.6%', '已知成本毛利': '302.00', '含估算毛利': '302.00'}
E05 已知成本毛利=150.00 含估算毛利=490.00 估算笔数=2
E04 供应商均价=3.5714（1250.00 ÷ 350 原始重量）
E06 客户加权均价=5.6250（900.00 ÷ 160）
E02 月销售额=0 → 月毛利率「—」
```

### F 组（事务 / 备份 / 恢复，故障注入）

```
F01 CSV 10 行第 5 行非法 → 整批回滚，purchases=0
F07 audit_log INSERT 抛异常 → purchases=0 audit=0（业务同事务回滚）
F03 清理：删除 ['ledger_20260102_010101.db','ledger_20260101_010101.db']
    普通备份剩余=7  preRestore=2
F10 第 6 步注入失败 → 回滚 + 重连 + 双重校验，purchases=2，read_only=False，
    message=恢复失败，已回滚到恢复前状态（第 6 步写回主库失败：...）
F11 第 7 步注入失败 → 同上
F12 回滚后校验失败 → read_only=True（stderr: 回滚后双重校验失败：file is not a database）
F13 只读保护下 6 类写操作全部拒绝「数据库处于异常状态，请人工处理」，查看仍可用
F14a 降级日志=restore-log-20261208.txt（内容含 来源=/恢复前备份=），状态栏黄字
F14b 审计 + 降级日志均失败 → 只读保护，数据保持已恢复状态（不再次回滚）
F15a preRestore 生成失败 → 主库 SHA256 前后一致，用户选中文件仍在
F15b preRestore 校验失败 → 主库 SHA256 前后一致，本次无效 preRestore 已删除，用户选中文件仍在
F15c ① 已有 preRestore 保留 ② 本次无效 preRestore 删除 ③ 用户历史文件拒绝且保留
F02/F17/F18 自动备份 1 份 / 手动备份新增 1 份 / 同日二次启动仍 1 份
F08 损坏库 → DbError exit_code=4，文件未被重建或删除（哈希不变）
```

### K 组（架构与行为）

```
K01 core/calc.py imports=['decimal']
K02 execute 调用者文件=['db.py', 'repo.py']，execute 次数=39，view.py 命中=0
K03 网络调用计数={'socket': 0, 'urlopen': 0, 'http': 0}
K04 core/db.py imports=['contextlib','datetime','hashlib','json','os','re','sqlite3','sys']
K05 源码 SUM(/AVG( 命中=0
```

### G 组（性能，5 次原始 + 排序第 3 个）

```
G01 P1 首屏(ms): [2.87, 2.59, 2.47, 2.49, 2.50] 中位数=2.50  (门限 500)
G02 P2 日期筛选(ms): [31.43, 31.24, 29.70, 30.24, 29.89] 中位数=30.24 行数=1260 (1188~1313, 门限 800)
G03 P3 月度汇总(ms): [118.81, 118.36, 118.48, 116.11, 124.48] 中位数=118.48 (门限 1500)
G04 P4 品种分析(ms): [201.86, 178.88, 186.29, 169.52, 171.87] 中位数=178.88 (门限 1500)
G05 P5 冷启动(ms): [418.47, 402.92, 412.12, 422.79, 531.87] 中位数=418.47 (门限 3000)
    每轮均为「新库 + 空备份目录」，启动后 backups/ 生成 ledger_20261208_*.db
G06 P6 批量导入(ms): [187.97, 91.51, 166.12, 154.86, 179.54] 中位数=166.12 (门限 10000)
    每轮重置为同一初始状态（清空 purchases/audit_log），状态栏出现「导入 5000 行」
G07 全量重放(ms): [59.95, 64.19, 71.20, 66.05, 66.92] 中位数=66.05 事件=20000 (门限 2000)

Q1 首屏: SCAN purchases USING INDEX idx_p_date
Q2 日期范围: SEARCH purchases USING INDEX idx_p_date (buy_date>? AND buy_date<?)
Q3 供应商: SEARCH purchases USING INDEX idx_p_supplier (supplier=?) | USE TEMP B-TREE FOR ORDER BY
Q4 销售日期: SEARCH sales USING INDEX idx_s_date (sell_date>? AND sell_date<?)
Q5 销售客户: SEARCH sales USING INDEX idx_s_customer (customer=?) | USE TEMP B-TREE FOR ORDER BY
Q6 品种聚合: SEARCH purchases USING INDEX idx_p_variety (variety=?)
```

### H 组（兼容性 / DPI / 中文路径 / 编码）

```
E:\devkit\python39\python.exe      -> 3.9.13   import=OK gui=OK 413.6ms test_core=OK
E:\AI模型\runtime\python310\python.exe -> 3.10.11 import=OK gui=OK 413.5ms test_core=OK
E:\devkit\python311\python.exe     -> 3.11.9   import=OK gui=OK 383.5ms test_core=OK
E:\devkit\python312\python.exe     -> 3.12.10  import=OK gui=OK 342.6ms test_core=OK
E:\devkit\python313\python.exe     -> 3.13.17  import=OK gui=OK 344.5ms test_core=OK

五个版本额外全跑 135 条：3.9 OK / 3.10 OK / 3.11 OK / 3.12 OK / 3.13 OK

H08 数据库=D:\生姜数据\自测\erp.db
H08 备份=D:\生姜数据\自测\备份\ledger_20261208_002005.db
H08 导出=D:\生姜数据\自测\导出\进货.csv
H09 源码文件数=26，带 BOM 的=0
H09 源码 ginger_erp\core\calc.py 前 3 字节=23 20 2D（无 BOM）
H09 导出 CSV 前 3 字节=EF BB BF（有 BOM）
H06/H07 截图：dpi150.png（1792x1226）、dpi200.png（2382x1616），见同目录
默认（不设 GINGER_ERP_DPI）自动识别系统 150%：default-auto.png（1792x1226，清晰、按钮不裁）

启动-进货系统.bat 实测：ready=True、db=True、backups=1
```

---

## 三、实现上的取舍（请审核方重点看）

1. **`GINGER_ERP_BACKUP_DIR`（新增环境变量）**：SPEC 未定义备份目录的覆盖方式，但 A06/F14b/H08 需要「备份目录不可写 / 中文备份路径」可复现，故新增该变量，默认仍是 `<程序目录>/backups`。
2. **`app_meta` 表**：用于「同日只自动备份一次」。§9.2.3 的结构校验只要求三张业务表存在，不排斥附加表；F04 用「只有 1 张表」的库仍被拒绝。
3. **只读保护退出码 5 + `*.db.abnormal` 标记**：SPEC §9.2.6 要求「退出码非 0，下次启动提示上次异常退出」，ACCEPTANCE 未列条目；已实现（`core/db.py::mark_abnormal_exit/consume_abnormal_exit`，`main.py` 返回 5）。
4. **`Database.restore(..., fault=)` 测试钩子**：F10/F11/F14 的故障注入入口（`copy_back` 会先让主库真的被覆盖一部分再抛异常），正常调用不传参，不影响行为。
5. **两个取证钩子**：`GINGER_ERP_READY_FILE`（窗口可交互后落时间戳）、`GINGER_ERP_OFFSCREEN=1`（窗口移到屏幕外）。G05 冷启动测量用它们 + Win32 `IsWindowVisible`，避免测试窗口反复抢焦点。
6. **A06「备份目录只读」的模拟方式**：Windows 上目录的只读属性并不阻止写入，故用「父路径是文件」制造不可写目录（`test_a06_backup_dir_unwritable` 与 `test_ui.StartupWarningTest`），效果等价：`make_backup` 返回失败、主流程继续、状态栏黄字「备份失败」。
7. **F14b「独立日志也写失败」**：生产代码里已删除「按 fault 跳过降级日志」的分支；测试在备份目录放一个同名目录 `restore-log-YYYYMMDD.txt`，让真实 `open(..., 'a')` 失败（Permission denied），从而进入只读保护且不二次回滚。
8. **DPI**：默认在创建 Tk 根窗口**之前**声明 per-monitor 感知并按系统 DPI（本机 150%）缩放；`GINGER_ERP_DPI=150/200` 可强制指定。截图工具本身也必须声明 DPI 感知，否则 `GetWindowRect/PrintWindow` 只拿到被系统缩放后的逻辑尺寸（踩过一次，已修正）。
9. **G06 每轮「重置为同一初始库状态」**：每轮 `close() → 用同一 pristine 副本覆盖主库（含 sqlite_sequence）→ open() → 真实点「导入 CSV」`，并断言每轮起始行数/序列完全相同。

---

## 四、已知问题 / 风险（不隐瞒）

1. **性能数据是空闲单机、内存缓存命中后的结果**，P1 只有 2.6ms 是因为只取 100 行且走索引；冷启动 0.37~0.42 秒含自动备份。若在低配机器上跑，数值会变，但门限余量很大。
2. **负库存期间的毛利永远是估算**（ESTIMATED/UNKNOWN），不追溯——这是 SPEC §8.7.4 的设计，不是缺陷，但报表里「含估算毛利」不能当真实利润，界面已标橙/红。
3. **`Decimal` 28 位精度下，A-1 分支只覆盖「恰好售罄」**；若某笔销售前的 `avg` 本身是循环小数且 `w < qty`，剩余成本会带极小尾差，但不变量（qty>0 时 cost>=0）仍成立。
4. **审计日志无删除/清理入口**，长期使用会持续增长（当前实现不裁剪，符合 R07，但没有归档策略）。
5. **备份清理按文件名时间戳排序**，同一秒内多次备份会带 `_1` 后缀，排序仍正确。
6. **测试只在非确认框上打桩**：`showinfo/showerror` 用记录器接住（否则模态框阻塞自动化），`filedialog` 用于选文件；**原生确认框一律真实弹出**（`tests/native_dialog.py`：EnumWindows 找 `#32770`、PrintWindow 截图、EnumChildWindows 找「是/否」、`SendMessageW(BM_CLICK)`），见 `tests/test_native_dialogs.py` 与 fix1 目录 5 张截图。
7. **未做**：修改已有记录、打印、多用户、网络（SPEC §13 明确不做）。
8. **3.9/3.11/3.12 是本次临时安装到 E:\devkit 的官方安装包**（3.10 为机器原有），不是系统 PATH 默认版本；证据见 `compat-5versions.log`。
9. **只读保护模式下「查看功能」依赖数据库仍可读**；若底层文件被删/锁死，界面会抛异常（未做兜底提示）——该场景 SPEC 未定义，未额外处理。

---

## 五、复现方式

```bat
cd /d E:\软件项目\013-ginger-erp-lite
set PYTHONPATH=%CD%
python -m unittest discover -s tests -t . -p "test_*.py" -v
python tests\compat_check.py
python tests\make_data.py E:\tmp\perf.db E:\tmp\backups 10000
powershell -File tests\dpi_capture.ps1 -Percent 150 -Out E:\tmp\dpi150.png
```

---

# 第 1 轮整改（R01~R06）· 开发者回报

> 依据：`_过程/acceptance/VERDICT-01.md` 四、必须整改的关键问题。
> 本节的每个数字都来自实际运行，原始输出在 `_过程/evidence/013-developer/fix1/`（含 SHA256SUMS）。

## 六、改了哪些代码

| 文件 | 改动 | 对应 |
|---|---|---|
| `ginger_erp/ui/app.py` | `refresh_all()` 增加 `report_tab.refresh()`；`_force_reload()` 清空 5 个标签页（含报表）并重置报表导出缓存；标签切换时补上进货页/报表页刷新，且同一标签重复事件不刷新（不冲掉用户选中行） | R01 / F16 / G01 |
| `ginger_erp/report/view.py` | 新增 `refresh()`：清空表格/导出缓存/提示，按上次报表类型重载；重载失败只提示、不抛异常（避免误触发只读保护） | R01 / F16 |
| `ginger_erp/core/db.py` | `_new_pre_restore_path()` 用 while 循环找空位（绝不覆盖历史 preRestore）；`restore(copy_back)` 改为“主库已被覆盖 8KB 后再抛异常”；删除“按 fault 跳过降级日志”的分支（降级日志失败必须是真实文件系统错误） | R02 / R03 |
| `ginger_erp/purchase/view.py`、`sale/view.py` | 只读保护下点删除立即拒绝，不再先弹“确定删除吗” | F13 |
| `tests/` 新增 6 个文件、改 6 个 | 见下 | R01~R06 |

测试改动：

- 新增 `tests/native_dialog.py`：Win32 原生对话框取证原语（EnumWindows 找 `#32770`、PrintWindow 截图、EnumChildWindows 找按钮、`BM_CLICK`；PNG 用标准库写，3.9~3.13 通用，不依赖 Pillow）。
- 新增 `tests/test_native_dialogs.py`：B05/C05/C06/C07/F05 五个场景，**不使用 `mock.askyesno`**；已删除 `test_ui.py` 中 4 条 askyesno 打桩用例。
- 新增 `tests/test_ui_validation.py`：J01~J21（含 J06）全部走真实保存控件，断言「未入库 / 结果区清空 / 仍可交互」。
- 新增 `tests/test_restart.py` + `tests/restart_driver.py`：A01 两个独立进程重启、A02 真实 `python -m ginger_erp` 启动。
- 新增 `tests/ui_evidence_probe.py`：D06/D07 颜色像素计数 + F16 恢复后报表截图。
- 改 `tests/test_safety.py`（F10/F14b/F15a/b/c/F08）、`test_perf.py`（G01/G06）、`test_constraints.py`（K02/K03/K05）、`test_ui.py`（F13/F16/D06/D07）。

## 七、逐条实测

### R01｜F16 真 BUG（已修）

```
F16① 正常恢复后报表：月销售额 700.00（脏）→ 300.00（恢复后）
F16② 首次刷新失败→强制重载：refresh_all 调用=2 次，报表=300.00
F16③ 重载失败→只读保护：所有标签页已清空（报表行数=0），提示「请重启程序」
F16 四个报表入口：脏数据 → 恢复后行内容与备份时点完全一致
```

### R02｜F15c 真 BUG（已修）

```
F15c 同一时间戳=20260101_010101 生成=..._2.db / ..._3.db
F15c 已有历史备份未被覆盖：base=True _1=True
F15c 清理后 preRestore 文件=[base, _1, _2, _3]（一个都没删）
```

### R03｜故障注入真实性

```
F10 主库 SHA256 恢复前       = 414de3ce...b2c89c
F10 第6步失败瞬间（部分覆盖）= a52cff1d...a65e5   ← 主库确实被改过才抛异常
F10 回滚后重连=1次 integrity_check=ok 结构校验=ok，数据与恢复前逐字段一致
F14b 降级日志路径=restore-log-20261208.txt 是目录=True（open 真实 Permission denied）
F14b 数据已恢复=True 只读保护=True 二次回滚=无
```

### R04｜原生确认框（5 条）

```
[R04-B05] title='确认删除' 正文含「确定删除选中的进货记录（ID=1）吗？」点击='否(&N)' → 1 行（未删）
[R04-C07] 点击='是(&Y)' → 0 行（已删）
[R04-C05] 点击='是(&Y)' → 销售 0 行
[R04-C06] 点击='否(&N)' → 销售 1 行（未删）
[R04-F05] title='确认恢复' 正文含来源路径 点击='是(&Y)' → 数据回到备份时点=1 行，生成 preRestore
截图：R04-B05 / R04-C05 / R04-C06 / R04-C07 / R04-F05（各 1 张，#32770 原生框）
```

### R05｜性能口径

```
G01（真实鼠标点标签→渲染）: ['77.07','76.73','77.40','75.16','74.56'] 中位数=76.73ms 刷新次数=5（门限500）
G06（每轮恢复同一副本）    : 起始行数=10000 seq=10000 → 15000/15000（5 轮一致）
                             ['222.07','175.43','178.65','188.08','189.77'] 中位数=188.08ms（门限10000）
```

### R06｜其余缺口

```
A01 进程 pid=50920 / 26240（两个进程）；purchases/sales 全部字段一致=True
A02 真实 `python -m ginger_erp`：目标库 1 行；程序目录 ginger_erp.db 不存在；指定备份目录有当天备份
D06 tag=estimated 颜色=#C87000 毛利=450.00（估算）  截图橙色像素=972
D07 tag=unknown   颜色=#B00020 毛利=300.00（成本未知）截图红色像素=778
F08 子进程退出码=4；前后 SHA256 相同；文件未被重建/删除
F13 6 类操作逐条独立弹「数据库处于异常状态，请人工处理」（每条恰好 1 次）；红字 #B00020；清空列表后真实查询得 1 行
F15a/F15b 主库 SHA256 前后完全相同（完整值见 detail 日志）；F15b 无效 preRestore 残留=0
H06/H07 重拍：1792x1226 / 2382x1616，文字清晰、按钮不裁
J01~J21 每条：提示正确 → 行数不变 → 结果区清空 → 随后合法保存成功（仍可交互）
J06 公斤价 3.1235 → 入库原文 '1.56175'
K02 execute 68 次，调用者=['db.py','repo.py']，view.py 命中=0
K03 网络计数={'socket':0,'urlopen':0,'http':0}（含删除/导出/备份/恢复）
K05 sqlite_master 12 个对象，SUM/AVG 命中=0
```

## 八、现在应能 PASS 的条目

A01、A02、B05、C05、C06、C07、D06、D07、F05、F08、F10、F13、F14b、F15a、F15b、F15c、F16、G01、G06、H06、H07、J01~J05、J07~J21、K02、K03、K05。

（上一轮 44 条 FAIL 全部覆盖；验收书正文两处写作 45/44，按逐条表合计为 44。）

## 九、仍存在的问题 / 请审核方注意

1. **原生确认框取证需要可见桌面**。无人值守/无桌面会话里 `#32770` 不会出现，`tests.test_native_dialogs` 会失败；CI 上应排除该文件，改在人工桌面跑（本轮在本机桌面跑通）。
2. **D06/D07 的颜色证据分两层**：`tag_configure` 配置值 + 截图像素计数（972/778 个目标色像素）。没有做「同一像素上既有目标色又能 OCR 出文字」的更强校验。
3. **G01 口径已改成真实鼠标点击**，中位数 76.73ms（第一次跑到 209ms，与窗口首次映射有关）；G06 中位数 188.08ms。余量充足，未做性能优化。
4. **F10 回滚后的主库文件字节不与恢复前相同**（SQLite backup API 逻辑复制，数据逐字段一致）。因此 F10 断言的是「故障瞬间哈希≠恢复前、回滚后数据=恢复前、完整性/结构校验通过」，不要求字节哈希相等。
5. **J06 界面提示仍按 2 位显示**（`已按 3.12 元/公斤 折算为 1.56 元/斤入库`），数据库与列表原始值是 `1.56175`。未改展示格式，避免影响既有 C02 断言。
6. **只读保护下删除不再先问确认**（直接提示数据库异常），这是行为变化；如验收方认为必须先确认再拒绝，可回退这一行（`purchase/view.py`、`sale/view.py` 各 3 行）。
7. 全量测试：**3.9.13 / 3.10.11 / 3.11.9 / 3.12.10 / 3.13.17 五个版本各 168 条全部 OK**（日志在 `fix1/unittest-full-py3*.log`）。
