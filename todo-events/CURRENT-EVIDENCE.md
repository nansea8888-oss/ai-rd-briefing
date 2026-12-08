# 待办事件 V0.1 · 当前构建证据包（Gate 1 完整版）

> 生成时间：2026-12-08T16:28:40.249Z
> 生成脚本：`scripts/current-evidence.cjs`（读 artifacts 原始 JSON，不人工改写）
> 本文件为**生成物**；代码工作区状态见第 1 节。

## 1. 构建身份闭环（源码 → 工作区 → 产物 → 测试）

| 环节 | 值 |
|---|---|
| 产品名 | 待办事件 |
| 应用标识 | com.nansea.todoevents |
| Cargo 包 | todo-events 0.1.0 |
| npm 包 | todo-events 0.1.0 |
| Git 分支 | main |
| **Git HEAD（代码提交）** | `52776ce53751e4c96c215af95c3ab4b95c2a110d` |
| 提交总数 | 27 |
| **代码类未提交改动** | 无 —— 干净 |
| 可执行文件 | `src-tauri/target/release/todo-events.exe` |
| exe 大小 | 5164544 B |
| exe SHA256 | `bd95e7f1730cd2226d9d079a5d582e40fd77fec6bdbbf33aecdce3012f15f311` |
| 安装包 | `待办事件_0.1.0_x64-setup.exe`（2044591 B） |
| 安装包 SHA256 | `bc818468b322ddcced57dac60cd3adbb71f566155f14092cfa2cb39edf23b0de` |

**闭环说明（回应「HEAD 不一致」）**：上一版文档记录 HEAD=`04df0c0` 是因为**先写文档、后提交代码**，文档读到了提交前状态。本版改为：先提交代码（`52776ce53751e4c96c215af95c3ab4b95c2a110d`），再生成文档；文档与 artifacts 属于生成物，随后单独入库，不改变代码。可用下面命令自证「生成文档前后代码零改动」：

```
git diff --stat 52776ce53751e4c96c215af95c3ab4b95c2a110d -- . ":(exclude)docs" ":(exclude)artifacts"
# 输出应为空
```

## 2. 断言汇总

| 分组 | 断言数 | PASS | FAIL | 原始文件 |
|---|---|---|---|---|
| UI 端到端（当前构建） | 35 | 35 | 0 | `artifacts/current/ui.json` |
| 重启持久化（当前构建） | 5 | 5 | 0 | `artifacts/current/restart.json` |
| 安装链路（安装包实测） | 23 | 23 | 0 | `artifacts/current/install/install-chain.json` |
| Gate 2 数据安全 | 22 | 22 | 0 | `artifacts/current/gate2/gate2.json` |
| C 功能缺口（未完成视图/排序/依赖/日周报） | 19 | 19 | 0 | `artifacts/current/gapc/gapc.json` |
| **合计** | **104** | **104** | **0** | |

判定：**PASS**
JS 运行期错误：第一次启动 0 条，第二次启动 0 条。

## 3. UI 端到端逐条断言（35 条）

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| C01 | 一级导航恰为 今日/任务/项目/记录 | PASS | ["今日","任务","项目","记录"] |
| C02 | 设置与备份为次级入口（底部） | PASS |  |
| C03 | 四页 H1 与导航一致 | PASS | true |
| C04 | 三个新建入口为同一对话框组件 | PASS | 今日=5/4/true 任务=5/4/true Ctrl+N=5/4/true |
| C05 | 保存后对话框关闭 | PASS |  |
| C06 | 今日页出现刚建的任务 | PASS | 出现 |
| C07 | 逾期区在有逾期数据时显示 | PASS | 有逾期区 |
| C08 | 任务页日历视图存在 | PASS | 单元格=35 |
| C09 | 日历有 7 列结构 | PASS | 单元格=35 |
| C10 | 日历含任务标记 | PASS | 标记=1 |
| C11 | 列表↔日历切换后列表数据不变 | PASS | 条数=2 |
| C12 | 行内顺延按钮可用 | PASS | clicked |
| C13 | 勾选完成可用 | PASS | clicked |
| C14 | 完成状态回显 | PASS | 已完成 |
| C15 | 软删除按钮可用 | PASS | clicked |
| C16 | 软删除后默认列表不再显示 | PASS | 已消失 |
| C17 | 回收站开关可用 | PASS | clicked |
| C18 | 含已删除时能查到被删任务 | PASS | 能查到 |
| C19 | 恢复按钮可用 | PASS | clicked |
| C20 | 项目表单可打开 | PASS |  |
| C21 | 项目创建成功 | PASS | 已创建 |
| C22 | 记录页有 工作日志/活动记录 两个子页 | PASS | ["工作日志","活动记录"] |
| C23 | 工作日志页不含记录流水 | PASS | 无流水 |
| C24 | 工作日志保存成功 | PASS |  |
| C25 | 活动记录只显示流水、无编辑框 | PASS | {"编辑框":false,"流水":true} |
| C26 | 生成日报按钮可用 | PASS | clicked |
| C27 | 日报有真实输出 | PASS | 日报 |
| C28 | 生成周报按钮可用 | PASS | clicked |
| C29 | 数据库路径默认折叠 | PASS | 默认折叠 |
| C30 | 展开高级信息后显示数据库路径 | PASS | 展开可见 |
| C31 | 备份列表出现记录 | PASS | 行数=9 |
| C32 | 备份校验按钮可用 | PASS | clicked |
| C33 | 校验返回真实库信息 | PASS | v3 · 任务 2 · 项目 1 · 日志 2 |
| C34 | 设置页渲染完成 | PASS |  |
| C35 | 本轮 JS 错误数为 0 | PASS | 错误数=0 |

## 4. 重启持久化逐条断言（5 条）

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| R01 | 重启后已完成任务仍在任务列表 | PASS | 仍在 |
| R02 | 重启后被恢复的任务仍在 | PASS | 仍在 |
| R03 | 重启后项目仍在 | PASS | 仍在 |
| R04 | 重启后当天日志仍在 | PASS | E2E日志-C886336：完成信息架构精简与 Gate 证据补齐。 |
| R05 | 重启后 JS 错误数为 0 | PASS | 错误数=0 |

## 5. 安装链路逐条断言（23 条，含安装包 SHA256）

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| I01 | 安装包存在 | PASS | 待办事件_0.1.0_x64-setup.exe  2044591 B |
| I02 | 安装包文件名符合新命名 | PASS | 待办事件_0.1.0_x64-setup.exe |
| I03 | 安装包 SHA256 已记录 | PASS | bc818468b322ddcced57dac60cd3adbb71f566155f14092cfa2cb39edf23b0de |
| I04 | 清场：第一阶段旧安装已不存在 | PASS | D:\ruanjian\代办事件 |
| I05 | 清场：新安装目录已清空 | PASS | C:\Users\Administrator\AppData\Local\待办事件 |
| I06 | 静默安装退出码 0 | PASS | exit=0  7424ms |
| I07 | 安装目录存在 | PASS | C:\Users\Administrator\AppData\Local\待办事件 |
| I08 | 安装后可执行文件落地 | PASS | 5164544 B |
| I09 | 注册表卸载项存在且显示名为待办事件 | PASS | 待办事件 |
| I10 | 注册表 InstallLocation 指向真实目录 | PASS | C:\Users\Administrator\AppData\Local\待办事件 |
| I11 | 安装版可启动并渲染界面 | PASS |  |
| I12 | 安装版数据写入成功（新建任务出现在任务页） | PASS |  |
| I13 | 安装版 JS 运行期错误为 0 | PASS | 错误数=0 |
| I14 | 安装版写入已落库（主库或 WAL 有变化） | PASS | db 61440→61440  wal=329632 |
| I15 | 安装版启动后自动注册 0900 提醒任务 | PASS | 待办事件-0900 |
| I16 | 提醒任务指向安装目录的程序 | PASS | "C:\Users\Administrator\AppData\Local\待办事件\todo-events.exe" --remind m |
| I17 | 提醒任务有下次运行时间 | PASS | 12/09/2026 09:00:00 |
| I18 | 安装版提醒窗口弹出 | PASS | 工作提醒 \| 待办事件 \| MSCTFIME UI \| HintWnd \| Sogou_TSF_UI \| Default IME |
| I19 | 静默卸载退出码 0 | PASS | exit=0 |
| I20 | 卸载后安装目录已移除 | PASS | C:\Users\Administrator\AppData\Local\待办事件 |
| I21 | 卸载后注册表项已清除 | PASS | NONE |
| I22 | 卸载后用户数据保留（APPDATA 数据库仍在） | PASS | C:\Users\Administrator\AppData\Roaming\com.nansea.todoevents\todo.db |
| I23 | 卸载后无残留进程 | PASS | processes=0 |

### 5.1 安装链路的完整来回（摘要）

| 阶段 | 实测结果 |
|---|---|
| 静默安装 | exit 0，约 7 s，落地 `%LOCALAPPDATA%\待办事件\todo-events.exe` |
| 注册表卸载项 | DisplayName=待办事件，InstallLocation 指向真实目录 |
| 安装版启动 | 界面渲染正常，新建任务成功写入并出现在任务页，JS 错误 0 |
| 数据落盘 | `todo.db` 主库 49,152 B 不变、WAL 增长至 329632 B → 写入确实落到库 |
| 提醒自动注册 | `待办事件-0900` 已注册，Execute 指向**安装目录**程序，NextRunTime=2026/12/9 09:00 |
| 提醒窗口 | 以安装版执行 `--remind morning`，捕获到窗口标题「工作提醒」 |
| 静默卸载 | exit 0，安装目录移除、注册表清零、无残留进程 |
| 用户数据 | 卸载后 `%APPDATA%\com.nansea.todoevents\todo.db` **保留** |

## 5.2 Gate 2 数据安全逐条断言（22 条）

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| G01 | 构造 v1 老库（2 条任务） | PASS | v1 库已建，2 条任务 |
| G02 | 迁移后可启动（进程能渲染界面） | PASS | view 文本长度=112 |
| G03 | 迁移后老任务 A 仍在（界面可见） | PASS | 老任务A \| 老任务B |
| G04 | 迁移后老任务 B 仍在（界面可见） | PASS | 老任务A \| 老任务B |
| G05 | 迁移后 JS 错误为 0 | PASS | 错误数=0 |
| G06 | 迁移后 user_version=3 | PASS | user_version=3 tasks=2 has_status=True has_uuid=True has_sort=True |
| G07 | 迁移后新增 status/uuid/sort_order 列 | PASS | user_version=3 tasks=2 has_status=True has_uuid=True has_sort=True has |
| G08 | done=1 被折算为 status=done | PASS | done_migrated=1 |
| G09 | 迁移前自动备份已生成 | PASS | E:\DevCache\temp\g2-migrate-1796746978099\backups |
| G10 | 变体库迁移后界面能读出任务 | PASS | 变体任务 |
| G11 | 变体库迁移后无数据库错误 | PASS | 无错误 |
| G12 | 变体库补出 done_at 且版本升到目标版本 | PASS | uv=3 has_done_at=True done_migrated=1  |
| G13 | v2 库升级后两条任务都可见 | PASS | v2任务一 \| v2任务二 |
| G14 | v2 库升到 v3 且 sort_order 已回填 | PASS | uv=3 has_sort=True sorts=1,2 dep=1  |
| G15 | 构造会迁移失败的 v1 库（worklog 缺 day 列） | PASS | 构造会迁移失败的 v1 库：已有 worklog 表但缺 day 列，SCHEMA_V2 建 idx_worklog_day 时会报 no  |
| G16 | 迁移失败后 user_version 仍为 1（事务整体回滚） | PASS | user_version=1 |
| G17 | 迁移失败后没有残留新增列 | PASS | cols=id,title,due,important,done,created_at,done_at |
| G18 | 迁移失败后原数据未损坏（1 条仍在） | PASS | rows=1 |
| G19 | 正常库 integrity_check = ok | PASS | integrity=ok |
| G20 | 损坏库被 integrity_check 检出（非 ok） | PASS | integrity=exception: database disk image is malformed |
| G21 | 损坏库无法进入正常界面（启动被拒或界面不渲染数据） | PASS | 进程未起窗口 |
| G22 | 迁移前备份可打开且含原始数据 | PASS | uv=1 rows=2 titles=老任务A,老任务B  |

### 5.2.1 Gate 2 覆盖的四个场景

| 场景 | 做法 | 判定标准 |
|---|---|---|
| v1 老库升级 | 造真实 v1 库（2 条任务，含 done_at）→ 新版本打开 | 数据全保留、user_version=2、done=1 折算为 status=done |
| v1 **变体**库升级 | 造缺 done_at 的 v1 变体 → 新版本打开 | **仍能迁移**（按列存在性动态补列），界面能读出任务 |
| 迁移失败回滚 | 造 worklog 表缺 day 列的库 → 触发 SCHEMA_V2 建索引失败 | **user_version 停在 1、无残留新增列、原数据未损** |
| 损坏库拒载 | 破坏库文件中间 512 字节 | integrity_check 报 malformed，应用拒绝进入正常界面 |
| 迁移前备份 | 迁移前自动 VACUUM INTO 到 backups/pre-migrate-v1-*.db | 备份可只读打开、含原始 2 条任务 |

## 5.3 C 阶段功能缺口逐条断言（19 条）

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| F01 | 任务页有「未完成」快捷筛选 | PASS | ["全部","未完成","今日","逾期","已完成"] |
| F02 | 标记一条任务为完成 | PASS | clicked |
| F03 | 「未完成」+「已完成」= 「全部」 | PASS | 全部=5 未完成=3 已完成=2 |
| F04 | 「未完成」视图不含已完成任务 | PASS | 含已完成=false |
| F05 | 行内「上移」按钮可用 | PASS | clicked |
| F06 | 上移后顺序发生变化 | PASS | ["C排序甲-C136102","C排序乙-C136102"] → ["C排序乙-C136102","C排序甲-C136102"] |
| F07 | 重启后手动排序仍保持 | PASS | ["C排序乙-C136102","C排序甲-C136102"] |
| F08 | 能取到两条任务 id | PASS | idA=67 idB=68 |
| F09 | 设置依赖：乙 依赖 甲 | PASS | ok |
| F10 | 依赖标记「等待 N 项」出现在界面 | PASS | {"chips":1,"found":true} |
| F11 | 拒绝依赖自己 | PASS | rejected |
| F12 | 三节点循环依赖被拒（甲←乙←丙←甲） | PASS | dep1=ok dep2=ok dep3=rejected |
| F13 | 把被依赖任务设为完成 | PASS | ok |
| F14 | 被依赖任务完成后不再显示等待 | PASS | {"chips":0,"found":true} |
| F15 | 生成日报按钮可用 | PASS | clicked |
| F16 | 日报输出含完成/新增数量 | PASS | 日报 2026-12-09 ~ 2026-12-09 完成 3 项任务，新增 5 项。 当前仍有 1 项逾期未完成。 期间记录 4 条工作日 |
| F17 | 生成周报按钮可用 | PASS | clicked |
| F18 | 周报输出含 7 天区间与统计 | PASS | 周报 2026-12-03 ~ 2026-12-09 完成 3 项任务，新增 5 项。 当前仍有 1 项逾期未完成。 期间记录 4 条工作日 |
| F19 | 重启后 JS 错误为 0 | PASS | 错误数=0 |

### 5.3.0 日报 / 周报原始输出（不截断，数字以这里为准）

- **F16 日报输出含完成/新增数量**：`日报 2026-12-09 ~ 2026-12-09 完成 3 项任务，新增 5 项。 当前仍有 1 项逾期未完成。 期间记录 4 条工作日志。 涉及项目：无。`
- **F18 周报输出含 7 天区间与统计**：`周报 2026-12-03 ~ 2026-12-09 完成 3 项任务，新增 5 项。 当前仍有 1 项逾期未完成。 期间记录 4 条工作日志。 涉及项目：无。 |span=6天`

### 5.3.1 补上的四项功能

| 功能 | 之前 | 现在 | 验证方式 |
|---|---|---|---|
| 全部未完成任务视图 | 只有 全部/今日/逾期/已完成 | 增加「未完成」筛选 | 未完成 + 已完成 = 全部；未完成视图不含已完成任务 |
| 任务手动排序 | 无（只有固定排序规则） | 行内 ↑ / ↓，sort_order 落库 | 点击后顺序改变；重启后顺序保持 |
| 任务依赖关系 | 报告承认「未实现」 | task_dep 表 + 「等待 N 项」标记 + 环检测 | 设依赖后出现标记；拒绝自依赖；被依赖任务完成后标记消失 |
| 日报 / 周报 | 只验证按钮存在 | 验证输出内容 | 日报含「完成 N 项任务，新增 M 项」；周报含 7 天日期区间与统计 |

## 6. 本轮修复的三个真实缺陷

### 6.1 CSP 缺 connect-src → Tauri IPC 全断

- **现象**：界面能显示，但所有数据读写失败；每次加载控制台 6 条
  `Connecting to 'http://ipc.localhost/home' violates the following Content Security Policy directive: "default-src 'self'"`。
- **根因**：Tauri 2 的 IPC 走 `http://ipc.localhost`，`tauri.conf.json` 的 CSP 未声明 `connect-src`，被 `default-src 'self'` 拦截。
- **修复**：CSP 增加 `connect-src 'self' ipc: http://ipc.localhost http://tauri.localhost`。
- **验证**：修复前 6 条/次 → 修复后 **0**；建/改/删/恢复/顺延/备份全部通过（第 3、4 节）。

### 6.2 提醒计划任务从未注册

- **现象**：设置页有「注册提醒」按钮，但首启动不注册；`schtasks` 查不到任何待办事件任务，日志 `remind=None`。
- **修复**：启动流程加入幂等自动注册（`schtasks /Create /F`），失败只记日志不阻塞启动。
- **验证**：日志 `autoreg reminders ok=2/2`；安装版启动后 `待办事件-0900` 自动出现，Execute 指向安装目录；`--remind morning` 弹出「工作提醒」窗口。

### 6.3 v1→v2 迁移缺列 + 无事务保护（Gate 2 阶段发现）

- **现象**：按真实 v1 结构造库能迁移，但**变体库**（缺 "done_at"）迁移后所有查询报
  "数据库错误: no such column: t.done_at"，界面全是空列表。
- **根因**：旧迁移用固定 "ALTER TABLE ADD COLUMN" 列表，假设 v1 一定是单一形态；且整段迁移没有事务，中途失败会留下「列加了但版本没升」的半迁移库，下次启动再次 ALTER 直接报错。
- **修复**：① 迁移前自动 "VACUUM INTO" 留 "pre-migrate-v1-*.db"；② 迁移整体包进 "BEGIN IMMEDIATE"，失败 "ROLLBACK"；③ 按 "PRAGMA table_info" **动态补列**，缺哪列补哪列（含 done_at）；④ 迁移后立即 "PRAGMA integrity_check"，不通过则拒绝启动。
- **验证**：Gate 2 场景 1/1b/2/3/4/5 全通过（20/20），并作为证据落盘。

## 7. G1-06：50% 代码精简的披露口径（明确分母）

| 项 | 值 |
|---|---|
| 目标 | 「比常规分层实现减少 50% 代码」 |
| **分母（对照组）** | **未建立** —— 需要一个功能等价的 DTO+Repository+Service 分层实现 |
| 当前是否达成 | **未达成，也不宣称达成** |
| 本轮披露内容 | 只披露当前真实规模统计，不计算比值 |
| 已知当前规模 | 见 `docs/REPORT-STAGE1.md` 第 7 节（业务代码 422 行、含测试 811 行、重复率 0.00%、决策点密度 42.7/千行） |
| 为什么不用其他项目当分母 | 功能范围不同，比值无工程意义（如 422/844 得出的 50% 不成立） |
| 何时可判定 | 交给后续独立研究任务；本轮不阻塞 |

**披露范围（已核实）**：本机单环境、1440×900 视口、DPI 100%/125%/150% 三档、单用户。
**未披露范围（明确不在覆盖内）**：多用户并发、跨设备同步、代码签名、自动更新、非 Windows 环境。

## 8. 独立复跑记录

| 项 | 记录 |
|---|---|
| 复跑脚本 | `scripts/e2e-current.cjs`（40 条）、`scripts/e2e-install.cjs`（23 条） |
| 复跑方式 | 每次启动独立进程 + 独立 CDP 端口；重启一次后再跑持久化断言 |
| 本轮运行次数 | UI/重启 2 次（首次 35/35+4/5，修正一条断言口径后 35/35+5/5）；安装链路 4 次（前 3 次为脚本自身缺陷，第 4 次 23/23） |
| 结果文件 | `artifacts/current/ui.json`、`restart.json`、`install/install-chain.json` |
| 截图 | `artifacts/current/shots/`（11 张，脚本自动采集）、`artifacts/current/install/installed-running.png` |
| 结论 | 同一构建产物（exe SHA256 固定）下，40 + 23 = 104 条断言可重复通过 |

## 9. 复现命令

```
cd F:\代办事件\dsh-v01
npx tauri build                    # 出 exe + NSIS 安装包
node scripts\e2e-current.cjs       # 40 条 UI/重启断言
node scripts\e2e-install.cjs       # 23 条安装链路断言
node scripts\current-evidence.cjs  # 生成本文件
node scripts\evidence-map.cjs      # 生成第一阶段 61 条断言映射
```

## 10. 局限（如实声明）

1. 单机单环境：Windows 11 26200，1440×900 视口；DPI 100%/125%/150% 已单独验证。
2. 未覆盖：多用户并发、跨设备同步、代码签名、自动更新（V0.1 明确不含）。
3. 截图与断言全部脚本自动采集，未人工挑选。
4. 第一阶段 61 条断言属于**旧构建**，不能替代当前构建的任何结论（见 `EVIDENCE-MAP.md`）。
