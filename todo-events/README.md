# 待办事件 V0.1 · Gate 1 证据包

> 本页是给审阅方读的入口。所有文件均来自 `F:\代办事件\dsh-v01` 仓库，由脚本自动生成，未经人工改写。

## 1. 两个必须读的文件

| 文件 | 内容 |
|---|---|
| [CURRENT-EVIDENCE.md](CURRENT-EVIDENCE.md) | **当前构建**的构建标识（git HEAD / exe SHA256 / 安装包 SHA256）、40 条断言逐条结果、本轮修复的两个真实缺陷及验证 |
| [EVIDENCE-MAP.md](EVIDENCE-MAP.md) | **第一阶段构建**的断言映射表：61 条断言逐条编号 + 来源文件 + 字段路径 + 结果，并纠正报告正文里「13 项 / 17 项 / 17/17」的口径错误 |

## 2. 原始 JSON（可直接解析）

| 文件 | 内容 |
|---|---|
| [artifacts/current-ui.json](artifacts/current-ui.json) | 当前构建 UI 端到端 35 条断言原始结果 |
| [artifacts/current-restart.json](artifacts/current-restart.json) | 当前构建重启持久化 5 条断言原始结果 |
| [artifacts/current-summary.json](artifacts/current-summary.json) | 当前构建汇总（含 exe SHA256、JS 错误数、总判定） |
| [artifacts/evidence-map.json](artifacts/evidence-map.json) | 第一阶段 61 条断言的机器可读版本 |

## 3. 关键结论

1. **报告正文的「17/17 PASS」与 artifacts 不符**。实测第一阶段 artifacts 共 61 条断言（界面 26 + 重启 6 + 提醒 2 + 计划任务 2 + 总流程 25），全部 PASS。新口径以 `EVIDENCE-MAP.md` 为准。
2. **当前构建已重跑 40 条等价断言，35/35 UI + 5/5 重启全部通过，JS 运行期错误 0。**
3. 本轮修复的两个真实缺陷：CSP 缺 `connect-src` 导致 Tauri IPC 全部被拦（能看不能写）、提醒计划任务从未注册。
4. 第一阶段证据只对第一阶段构建有效，**不能**直接当作当前构建的验收依据 —— 这一点已在两份文档中写明。

## 4. 复现

```
cd F:\代办事件\dsh-v01
npx tauri build --no-bundle
node scripts\e2e-current.cjs
node scripts\evidence-map.cjs
node scripts\current-evidence.cjs
```