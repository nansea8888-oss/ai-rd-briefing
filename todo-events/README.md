# 待办事件 V0.1 · Gate 1 证据包（完整版）

> 全部文件由脚本生成，未经人工改写。可对照 `F:\代办事件\dsh-v01` 仓库复现。

## 1. 两套证据严格分离（不要混用）

| 文件 | 覆盖范围 | 断言数 |
|---|---|---|
| [CURRENT-EVIDENCE.md](CURRENT-EVIDENCE.md) | **当前构建**：待办事件 / `com.nansea.todoevents` / 4 页 / CSP 已修 | **63**（UI 35 + 重启 5 + 安装链路 23） |
| [EVIDENCE-MAP.md](EVIDENCE-MAP.md) | **第一阶段构建**：`dsh-workbench.exe` / 7 页 | **61** |

第一阶段 61 条不能替代当前构建的任何结论。

## 2. 原始 JSON（可直接解析）

当前构建：
- [artifacts/current-ui.json](artifacts/current-ui.json) — 35 条 UI 断言
- [artifacts/current-restart.json](artifacts/current-restart.json) — 5 条重启断言
- [artifacts/current-summary.json](artifacts/current-summary.json) — 汇总 + exe SHA256 + JS 错误数
- [artifacts/install-chain.json](artifacts/install-chain.json) — 23 条安装链路断言
- [artifacts/install-registry.txt](artifacts/install-registry.txt) — 安装后注册表原文
- [artifacts/schedule-after-install.txt](artifacts/schedule-after-install.txt) — 安装版注册的计划任务原文

第一阶段（回应 G1-03，6 份源文件全部公开）：
- [artifacts/stage1/e2e-ui-result.json](artifacts/stage1/e2e-ui-result.json)（26 条）
- [artifacts/stage1/e2e-restart-result.json](artifacts/stage1/e2e-restart-result.json)（6 条）
- [artifacts/stage1/e2e-remind-result.json](artifacts/stage1/e2e-remind-result.json)（2 条）
- [artifacts/stage1/e2e-schedule-on.json](artifacts/stage1/e2e-schedule-on.json)（1 条）
- [artifacts/stage1/e2e-schedule-off.json](artifacts/stage1/e2e-schedule-off.json)（1 条）
- [artifacts/stage1/e2e-summary.json](artifacts/stage1/e2e-summary.json)（25 条）

## 3. 五处缺口的补齐情况

| 缺口 | 补齐内容 |
|---|---|
| G1-02 · 17/17 来源 | EVIDENCE-MAP.md §0.1：13 / 19 / 17 三个数字逐一定位出处，结论是 17 无脚本产出、无出处，正式作废，以 61 条替代 |
| G1-03 · 第一阶段原始 JSON | 6 份源文件已按原路径公开（见上） |
| G1-04 · 构建身份闭环 | CURRENT-EVIDENCE.md §1 + §8：HEAD_A=220db86（代码）→ 生成文档 → HEAD_B=1f0046b（仅 docs/artifacts）。`git diff --stat 220db86 1f0046b -- . ":(exclude)docs" ":(exclude)artifacts"` 输出为空，可自证代码零改动 |
| G1-05 · 安装链路 | 23/23 通过：静默安装→注册表→安装版启动→写入落库→提醒自动注册（指向安装目录）→提醒窗口捕获→静默卸载→注册表清零→无残留进程→用户数据保留 |
| G1-06 · 50% 披露口径 | CURRENT-EVIDENCE.md §7：分母=功能等价的 DTO+Repository+Service 分层实现（**尚未建立**）；当前不宣称达成；披露/未披露范围逐项列明 |

## 4. 本轮修的两个真实缺陷

1. **CSP 缺 `connect-src`** → Tauri 2 IPC 走 `http://ipc.localhost` 被 `default-src 'self'` 全拦，表现为「界面能看、数据全不能写」。修复后 JS 错误 0，全部业务操作通过。
2. **提醒计划任务从未注册** → 启动加幂等自动注册。安装版实测：`待办事件-0900` 自动出现，Execute 指向安装目录，NextRunTime 2026/12/9 09:00，`--remind morning` 弹出「工作提醒」窗口。

## 5. 复现

```
cd F:\代办事件\dsh-v01
npx tauri build
node scripts\e2e-current.cjs
node scripts\e2e-install.cjs
node scripts\current-evidence.cjs
node scripts\evidence-map.cjs
```