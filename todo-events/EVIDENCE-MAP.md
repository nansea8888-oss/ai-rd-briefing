# 待办事件 V0.1 · 第一阶段断言证据映射表（可追溯）

> 生成时间：2026-12-08T14:37:50.485Z
> 生成脚本：`scripts/evidence-map.cjs` —— 读取 `artifacts/` 下真实 JSON，逐条展开，不人工改写。
> 适用范围：**仅第一阶段构建**（exe 名为 `dsh-workbench.exe`、界面 7 页）。当前构建的证据见 `CURRENT-EVIDENCE.md`。

## 0. 必须纠正的三个旧数字

第一阶段报告正文写的是「界面 13 项断言 + 重启 6 项断言 = 19 项」，结论又写「17/17 PASS」。实测原始 artifacts：

| 来源文件 | 断言数 | PASS | FAIL |
|---|---|---|---|
| 界面端到端 | 26 | 26 | 0 |
| 重启保持 | 6 | 6 | 0 |
| 提醒窗口 | 2 | 2 | 0 |
| 计划任务 | 2 | 2 | 0 |
| 总流程 | 25 | 25 | 0 |
| **合计** | **61** | **61** | **0** | |

### 0.1 三个数字的来源追溯（回应 G1-02）

| 数字 | 出处 | 是否可由 artifacts 复现 | 处置 |
|---|---|---|---|
| **13** | 报告 §6 表格里「界面录入 → 落库 → 归组」那一行的实测数据列 | **不能**。`e2e-ui-result.json` 实际有 26 条 | 作废，改用 26 |
| **19** | 报告里 13 + 6 的算术和 | **不能**（13 本身不可复现） | 作废 |
| **17 / 17/17** | 报告结论段的口号式表述，未指明来源脚本或统计阶段 | **不能**。第一阶段任何脚本都不产出 17 这个数 | **作废，且不再尝试把它解释成有效测试总数** |

**结论**：17 不是任何脚本的输出，也不是 13+6 去重后的结果，而是报告写作过程中形成的、无出处的数字。本文件以 **E01–E61 共 61 条**为第一阶段唯一有效口径，取代 13 / 19 / 17 三个旧数字。

## 1. 逐条断言

| 编号 | 分组 | 来源文件 | 字段路径 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|---|---|---|
| E01 | 界面端到端 | e2e-ui-result.json | `checks[0]` | 七个功能页签齐备 | PASS | ["首页","任务","项目","记录","日历","助理","数据"] |
| E02 | 界面端到端 | e2e-ui-result.json | `checks[1]` | 首页显示未完成总数 | PASS | 0 |
| E03 | 界面端到端 | e2e-ui-result.json | `checks[2]` | 首页快速记录落入「今日必须完成」 | PASS |  |
| E04 | 界面端到端 | e2e-ui-result.json | `checks[3]` | 未完成总数 +1 | PASS | 计数 |
| E05 | 界面端到端 | e2e-ui-result.json | `checks[4]` | 任务页能看到刚建的任务 | PASS | 列表 |
| E06 | 界面端到端 | e2e-ui-result.json | `checks[5]` | 编辑标题写入成功 | PASS |  |
| E07 | 界面端到端 | e2e-ui-result.json | `checks[6]` | 顺延一天生效 | PASS | 12-08 -> 12-09 |
| E08 | 界面端到端 | e2e-ui-result.json | `checks[7]` | 软删除后仍可查到（含已删除） | PASS |  |
| E09 | 界面端到端 | e2e-ui-result.json | `checks[8]` | 恢复成功 | PASS |  |
| E10 | 界面端到端 | e2e-ui-result.json | `checks[9]` | 任务页新建成功 | PASS |  |
| E11 | 界面端到端 | e2e-ui-result.json | `checks[10]` | 项目进度与下一步行动已落库 | PASS | E2E项目-MXDZGK78进行中40%阶段：设计　节点：—下一步：先出视觉稿未完成 0 项 · 已完成 0 项 |
| E12 | 界面端到端 | e2e-ui-result.json | `checks[11]` | 当日日志保存成功 | PASS |  |
| E13 | 界面端到端 | e2e-ui-result.json | `checks[12]` | 日志已进入记录流水 | PASS |  |
| E14 | 界面端到端 | e2e-ui-result.json | `checks[13]` | 日报由真实数据生成 | PASS | 日报2026-12-08 ~ 2026-12-08完成 0 项任务，新增 2 项。当前仍有 0 项逾期未完成。期 |
| E15 | 界面端到端 | e2e-ui-result.json | `checks[14]` | 任务动作或日志进入流水 | PASS | 日志2026-12-08E2E 日志 MXDZGK78：上午写方案，下午评审。 |
| E16 | 界面端到端 | e2e-ui-result.json | `checks[15]` | 日历是 7 列 | PASS | 7 |
| E17 | 界面端到端 | e2e-ui-result.json | `checks[16]` | 当前月份正确 | PASS | 2026 年 12 月 |
| E18 | 界面端到端 | e2e-ui-result.json | `checks[17]` | 今天有高亮单元格 | PASS | true |
| E19 | 界面端到端 | e2e-ui-result.json | `checks[18]` | 如实标明模型未接入 | PASS | 模型接入状态状态：未接入当前没有任何模型接入。本页的解析与拆解全部由本地规则完成（关键词+日期词法），不是 AI |
| E20 | 界面端到端 | e2e-ui-result.json | `checks[19]` | 本地解析出日期 | PASS | {"title":"交季度报告 重要","due":"2026-12-09","important":true} |
| E21 | 界面端到端 | e2e-ui-result.json | `checks[20]` | 本地解析出重要标记 | PASS | true |
| E22 | 界面端到端 | e2e-ui-result.json | `checks[21]` | 拆解模板产出步骤 | PASS | 5 |
| E23 | 界面端到端 | e2e-ui-result.json | `checks[22]` | 助理录入落到真实任务 | PASS |  |
| E24 | 界面端到端 | e2e-ui-result.json | `checks[23]` | 显示 schema v2 | PASS | 数据库F:\代办事件\dsh-v01\artifacts\e2e\e2e.dbschemav2数据量任务 3 · |
| E25 | 界面端到端 | e2e-ui-result.json | `checks[24]` | 显示模型状态 | PASS | 数据库F:\代办事件\dsh-v01\artifacts\e2e\e2e.dbschemav2数据量任务 3 · |
| E26 | 界面端到端 | e2e-ui-result.json | `checks[25]` | 备份列表出现文件 | PASS | 7 |
| E27 | 重启保持 | e2e-restart-result.json | `checks[0]` | 重启后首页仍有未完成项 | PASS | count |
| E28 | 重启保持 | e2e-restart-result.json | `checks[1]` | 重启后今天的任务仍在首页 | PASS | ["交季度报告 重要","E2E-任务-MXDZGK78-改"] |
| E29 | 重启保持 | e2e-restart-result.json | `checks[2]` | 重启后编辑过的任务还在 | PASS | ["E2E-任务-MXDZGK78-改","交季度报告 重要","E2E-新任务-MXDZGK78"] |
| E30 | 重启保持 | e2e-restart-result.json | `checks[3]` | 重启后新建的任务还在 | PASS | ["E2E-任务-MXDZGK78-改","交季度报告 重要","E2E-新任务-MXDZGK78"] |
| E31 | 重启保持 | e2e-restart-result.json | `checks[4]` | 重启后项目还在 | PASS | ["E2E项目-MXDZGK78进行中40%"] |
| E32 | 重启保持 | e2e-restart-result.json | `checks[5]` | 重启后当天日志仍在 | PASS | E2E 日志 MXDZGK78：上午写方案，下午评审。 |
| E33 | 提醒窗口 | e2e-remind-result.json | `checks[0]` | 提醒窗口标题正确 | PASS | 今日工作提醒 |
| E34 | 提醒窗口 | e2e-remind-result.json | `checks[1]` | 提醒正文含真实统计 | PASS | 今日必做 0 项 · 逾期 0 项 · 即将到期 2 项 · 未完成共 3 项 |
| E35 | 计划任务 | e2e-schedule-on.json | `checks[0]` | 计划任务状态全部为「已注册」 | PASS | ["代办事件-0900 已注册","代办事件-2230 已注册"] |
| E36 | 计划任务 | e2e-schedule-off.json | `checks[0]` | 计划任务状态全部为「未注册」 | PASS | ["DSH-Workbench-0900 未注册","DSH-Workbench-2230 未注册"] |
| E37 | 总流程 | e2e/summary.json | `checks[0]` | 编译产物可启动并出现主窗口 | PASS | hwnd=27134808 title=代办事件 |
| E38 | 总流程 | e2e/summary.json | `checks[1]` | 启动截图非空白（颜色数>3） | PASS | colors=255 mode=printwindow |
| E39 | 总流程 | e2e/summary.json | `checks[2]` | 窗口尺寸合理 | PASS | 1702x1196 |
| E40 | 总流程 | e2e/summary.json | `checks[3]` | 界面功能端到端（录入/分组/完成） | PASS | 见 artifacts/e2e-ui-result.json |
| E41 | 总流程 | e2e/summary.json | `checks[4]` | 功能操作后截图非空白 | PASS | colors=351 |
| E42 | 总流程 | e2e/summary.json | `checks[5]` | 窗口关闭后进程正常退出 | PASS | exitcode=0 ms=67 |
| E43 | 总流程 | e2e/summary.json | `checks[6]` | DB 文件已真实落盘 | PASS | F:\代办事件\dsh-v01\artifacts\e2e\e2e.db |
| E44 | 总流程 | e2e/summary.json | `checks[7]` | schema user_version = 2 | PASS | v=2 |
| E45 | 总流程 | e2e/summary.json | `checks[8]` | 四张业务表齐备 | PASS | project,setting,task,worklog |
| E46 | 总流程 | e2e/summary.json | `checks[9]` | 任务已落库（含编辑后标题） | PASS | expect E2E-任务-MXDZGK78-改 |
| E47 | 总流程 | e2e/summary.json | `checks[10]` | 任务页新建的任务已落库 | PASS | expect E2E-新任务-MXDZGK78 |
| E48 | 总流程 | e2e/summary.json | `checks[11]` | 项目已落库 | PASS | expect E2E项目-MXDZGK78 |
| E49 | 总流程 | e2e/summary.json | `checks[12]` | 每日日志已落库 | PASS | expect E2E 日志 MXDZGK78：上午写方案，下午评审。 |
| E50 | 总流程 | e2e/summary.json | `checks[13]` | 记录流水非空 | PASS | logs=1 |
| E51 | 总流程 | e2e/summary.json | `checks[14]` | 项目进度已持久化 | PASS | progress=40 |
| E52 | 总流程 | e2e/summary.json | `checks[15]` | 自动备份已生成 | PASS | files=7 |
| E53 | 总流程 | e2e/summary.json | `checks[16]` | 重启后再次出现主窗口 | PASS | hwnd=1574216 |
| E54 | 总流程 | e2e/summary.json | `checks[17]` | 重启截图非空白 | PASS | colors=291 |
| E55 | 总流程 | e2e/summary.json | `checks[18]` | 重启后数据在界面上仍然正确 | PASS | 见 artifacts/e2e-restart-result.json |
| E56 | 总流程 | e2e/summary.json | `checks[19]` | 重启后关闭正常退出 | PASS | exitcode=0 |
| E57 | 总流程 | e2e/summary.json | `checks[20]` | app.log 记录两次启动 | PASS | 新增=4 总行数=69 |
| E58 | 总流程 | e2e/summary.json | `checks[21]` | 提醒模式弹出独立提醒窗口 | PASS | title=工作提醒 |
| E59 | 总流程 | e2e/summary.json | `checks[22]` | 提醒窗口截图非空白（只截本程序窗口，不截桌面） | PASS | colors=199 712x506 |
| E60 | 总流程 | e2e/summary.json | `checks[23]` | 提醒内容来自本地真实数据 | PASS | 见 artifacts/e2e-remind-result.json |
| E61 | 总流程 | e2e/summary.json | `checks[24]` | 点「知道了」后提醒进程退出 | PASS | exited=True code=0 |

## 2. 原始文件与复现

第一阶段 6 份原始 JSON 已同步公开（同目录 `artifacts/stage1/`）：

```
e2e-ui-result.json  e2e-restart-result.json  e2e-remind-result.json
e2e-schedule-on.json  e2e-schedule-off.json  e2e/summary.json
```

```
node F:\代办事件\dsh-v01\scripts\evidence-map.cjs   # 重新生成本表并比对
```

## 3. 局限（如实声明）

1. 本表全部断言来自**第一阶段构建**，不能作为当前构建的验收依据。
2. 当前构建（待办事件 / `com.nansea.todoevents` / 4 页 / CSP 已修）的 40 条 + 安装链路 23 条见 `CURRENT-EVIDENCE.md`。
3. 第一阶段 artifacts 里的截图与 DB 快照仍保存在仓库 `artifacts/`，未做删改。
