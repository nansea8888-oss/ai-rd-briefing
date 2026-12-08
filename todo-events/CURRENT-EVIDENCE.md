# 待办事件 V0.1 · 当前构建证据包

> 生成时间：2026-12-08T14:29:17.672Z
> 用途：回应 Gate 1「17 项断言缺原始证据与编号映射」的审核意见。
> 本文件里的每一条都可由 `scripts/e2e-current.cjs` 复现，产物落在 `artifacts/current/`。

## 1. 构建标识（可核对）

| 项 | 值 |
|---|---|
| 产品名 | 待办事件 |
| 应用标识 | com.nansea.todoevents |
| Cargo 包 | todo-events 0.1.0 |
| npm 包 | todo-events 0.1.0 |
| Git 分支 | main |
| Git HEAD | `04df0c0ac3cd768e83f4f6e4339f6138a99d3aaf` |
| 工作区是否干净 | 有未提交改动 |
| 可执行文件 | `src-tauri/target/release/todo-events.exe` |
| exe 大小 | 5140480 字节 |
| exe SHA256 | `1d105ec9bebf2363465718fd705de7003987d44395f0a2f08d312eac60332b9d` |
| 安装包 | `待办事件_0.1.0_x64-setup.exe` |
| 安装包 SHA256 | `ed047cbcb2fd158a161e5da69dc91bb5f615364917f22a4100d097005d366183`（待办事件_0.1.0_x64-setup.exe） |

## 2. 断言汇总（当前构建）

| 分组 | 断言数 | PASS | FAIL |
|---|---|---|---|
| UI 端到端 | 35 | 35 | 0 |
| 重启持久化 | 5 | 5 | 0 |
| **合计** | **40** | **40** | **0** |

判定：**PASS**
JS 运行期错误：第一次启动 0 条，第二次启动 0 条。

## 3. UI 端到端逐条断言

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
| C10 | 日历含任务标记 | PASS | 标记=3 |
| C11 | 列表↔日历切换后列表数据不变 | PASS | 条数=4 |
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
| C31 | 备份列表出现记录 | PASS | 行数=8 |
| C32 | 备份校验按钮可用 | PASS | clicked |
| C33 | 校验返回真实库信息 | PASS | v2 · 任务 4 · 项目 2 · 日志 3 |
| C34 | 设置页渲染完成 | PASS |  |
| C35 | 本轮 JS 错误数为 0 | PASS | 错误数=0 |

## 4. 重启持久化逐条断言

| 编号 | 断言 | 结果 | 证据摘要 |
|---|---|---|---|
| R01 | 重启后已完成任务仍在任务列表 | PASS | 仍在 |
| R02 | 重启后被恢复的任务仍在 | PASS | 仍在 |
| R03 | 重启后项目仍在 | PASS | 仍在 |
| R04 | 重启后当天日志仍在 | PASS | E2E日志-C057050：完成信息架构精简与 Gate 证据补齐。 |
| R05 | 重启后 JS 错误数为 0 | PASS | 错误数=0 |

## 5. 本轮修复的两个真实缺陷（附证据）

### 5.1 CSP 缺 connect-src 导致 IPC 全断

- **现象**：界面能显示，但所有数据读写失败；控制台每次加载报 6 条
  `Connecting to 'http://ipc.localhost/home' violates the following Content Security Policy directive: "default-src 'self'"`。
- **根因**：Tauri 2 的 IPC 走 `http://ipc.localhost`，而 `tauri.conf.json` 的 CSP 未声明 `connect-src`，被 `default-src 'self'` 拦截。
- **修复**：CSP 增加 `connect-src 'self' ipc: http://ipc.localhost http://tauri.localhost`。
- **验证**：修复前 6 条 CSP 错误/次，修复后 JS 错误 **0**；建任务/勾选/顺延/删除/恢复/备份全部通过（见第 3 节）。

### 5.2 提醒计划任务从未注册

- **现象**：设置页有「注册提醒」按钮，但首启动不注册，`schtasks` 里查不到任何待办事件任务，日志 `remind=None`。
- **修复**：启动流程加入幂等自动注册（`/Create /F`），失败只记日志不阻塞。
- **验证**：日志 `autoreg reminders ok=2/2`；`待办事件-0900` 下次运行 2026/12/9 9:00，动作 `todo-events.exe --remind morning`；手动触发后弹出「工作提醒」窗口，正文为真实统计。

## 6. 复现步骤

```
cd F:\代办事件\dsh-v01
npx tauri build --no-bundle      # 出 exe
node scripts\e2e-current.cjs     # 跑 40 条断言，写 artifacts/current/
node scripts\evidence-map.cjs    # 重新生成第一阶段断言映射表
```

## 7. 局限性（如实声明）

1. 本证据只覆盖**本机单环境**（Windows 11 26200，1440×900 视口，100%/125%/150% 三档 DPI 已单独验证）。
2. 未覆盖：多用户并发、跨设备同步、代码签名、自动更新（V0.1 明确不含）。
3. 截图与断言由脚本自动采集，未经人工挑选；`artifacts/current/shots/` 内为原始文件。
