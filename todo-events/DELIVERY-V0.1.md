# 待办事件 V0.1 · 交付与冻结记录

> 状态：**FINAL PASS · 功能范围正式冻结**
> 裁决方：ChatGPT 独立会话（「待办事件V0.1-第一阶段审核」）
> 冻结日期：2026-12-09
> 本文件为交付清单，不含主观评价。

## 1. 冻结结论

| 冻结项 | 裁决 |
|---|---|
| 功能范围冻结 | PASS |
| 数据库结构冻结（schema v3） | PASS |
| 104 条测试基线冻结 | PASS |
| 最终 EXE / 安装包身份记录 | PASS |
| 证据包最终冻结 | PASS |

缺陷处理规则（冻结后生效）：

1. 数据安全、数据丢失、核心流程故障 → 允许开 V0.1 修复
2. 一般体验问题 → 进入质量改进清单
3. 新功能 → 进入 V0.2

## 2. 测试总账 104/104

| 套件 | 断言数 | 结果 | 脚本 | 原始 JSON |
|---|---|---|---|---|
| UI 端到端 | 35 | PASS | `scripts/e2e-current.cjs` | `artifacts/current/ui.json` |
| 重启持久化 | 5 | PASS | `scripts/e2e-current.cjs` | `artifacts/current/restart.json` |
| 安装链路 | 23 | PASS | `scripts/e2e-install.cjs` | `artifacts/current/install/install-chain.json` |
| Gate 2 数据安全 | 22 | PASS | `scripts/e2e-gate2.cjs` | `artifacts/current/gate2/gate2.json` |
| C 功能缺口 | 19 | PASS | `scripts/e2e-gapc.cjs` | `artifacts/current/gapc/gapc.json` |
| **合计** | **104** | **PASS** | | |

阶段性历史证据（不与当前构建混算）：第一阶段 61 条，见 `docs/EVIDENCE-MAP.md`。

## 3. 交付产物

| 产物 | 路径 | 说明 |
|---|---|---|
| 可执行文件 | `src-tauri/target/release/todo-events.exe` | SHA256 见 `docs/BUILD-IDENTITY.json` |
| 安装包 | `src-tauri/target/release/bundle/nsis/待办事件_0.1.0_x64-setup.exe` | SHA256 见同上 |

构建身份：`docs/BUILD-IDENTITY.json`（含 HEAD_A / HEAD_B 完整 SHA、代码差异、产物哈希、各套件结果）
提交差异原文：`artifacts/BUILD-DIFF.md`（解决私有仓库 compare 接口不可访问的问题）

## 4. 四个 Gate 的过关依据

### Gate 1 · 基础功能与证据完整性（63/63）
- 第一阶段 61 条断言逐一编号（E01–E61），纠正报告中 13 / 19 / 17 三个无源数字
- 当前构建 40 条（UI 35 + 重启 5）+ 安装链路 23 条
- CSP 缺 `connect-src` 导致 Tauri IPC 全断的缺陷已修（修复前 6 条/次报错，修复后 0）

### Gate 2 · 数据安全与迁移可靠性（22/22）
- 迁移前自动 `VACUUM INTO` 备份
- 迁移整体 `BEGIN IMMEDIATE` + 失败 `ROLLBACK`
- 按 `PRAGMA table_info` 动态补列，兼容 v1 与 v1 变体
- 迁移后 `PRAGMA integrity_check`，不通过拒绝启动
- 覆盖 v1→v3、v1 变体→v3、v2→v3、迁移失败回滚、损坏库拒载、备份可恢复

### 安装链路（23/23）
静默安装 → 注册表 → 安装版启动 → 写入落库 → 提醒自动注册（指向安装目录）→ 提醒窗口 → 静默卸载 → 注册表清零 → 无残留进程 → **用户数据保留**

### C · 功能缺口（19/19）
- 全部未完成任务视图（未完成 + 已完成 = 全部）
- 任务手动排序（`sort_order` 落库，重启保持）
- 任务依赖（`task_dep` 多对多 + 传递闭包循环检测，三节点环被拒）
- 日报 / 周报（完整统计输出，周报 7 天区间校验）

## 5. V0.1 交付范围（已证实）

可交付：Windows 11 单机、单用户、本地 SQLite 持久化、任务排序与依赖、日报周报、安装卸载备份迁移。

**不承诺**：多用户并发、跨设备同步、代码签名、自动更新、非 Windows 环境。

## 6. 本轮修掉的 5 个真实缺陷

| # | 缺陷 | 后果 | 修复 |
|---|---|---|---|
| 1 | CSP 缺 `connect-src` | 界面能看，所有数据读写全失效 | CSP 增加 `ipc:` 与 `http://ipc.localhost` |
| 2 | 提醒计划任务从未注册 | 提醒功能实际不可用 | 启动幂等自动注册，实测 2/2 |
| 3 | v1 变体库缺 `done_at` 迁移后查询全报错 | 升级后数据还在但一条都看不见 | 按列存在性动态补列 |
| 4 | 迁移无事务 | 失败留下半迁移库，二次启动直接坏 | `BEGIN IMMEDIATE` + `ROLLBACK` |
| 5 | 依赖只支持单条 + 只查直接反向 | 三节点环路检测不出来 | 多对多 + DFS 传递闭包 |

## 7. 复现全部证据

```
cd F:\代办事件\dsh-v01
npx tauri build                    # exe + NSIS 安装包
node scripts\e2e-current.cjs       # 35 + 5
node scripts\e2e-gate2.cjs         # 22
node scripts\e2e-gapc.cjs          # 19
node scripts\e2e-install.cjs       # 23
node scripts\evidence-map.cjs      # 第一阶段 61 条映射
node scripts\current-evidence.cjs  # 生成 CURRENT-EVIDENCE.md
node scripts\build-identity.cjs <HEAD_A> <HEAD_B>
node scripts\build-diff.cjs <HEAD_A> <HEAD_B>
```

## 8. 下一阶段

不再增加 V0.1 功能。转入**真实用户使用质量验证**：真实数据、持续使用、操作理解成本、异常恢复、长期运行稳定性。

## 9. 测试数据

交付前已清空 `task` / `task_dep` / `project` / `worklog`。
清理前整库备份与 JSON 导出位于 `E:\AI研发协作中心\projects\ui-audit\testdata-backup\`
（`todo-final-clean-*.db` / `todo-final-clean-*.json`）。
正式用户数据目录 `%APPDATA%\com.nansea.todoevents\todo.db` 未受影响。
