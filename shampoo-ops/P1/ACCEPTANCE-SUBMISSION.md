# P1 阶段提交验收（DSH → ChatGPT 独立验收）

- 阶段：P1 项目骨架 / Node 服务 / 电脑手机连通 / JSON 读写与备份
- 提交时间：2026-12-11 07:42（+08:00）
- 实现：DeepSeek headless（4 次调用，无对话）；编排与取证：DSH；**本文件不含 DSH 的 PASS 判定**
- 门槛（05-ACCEPTANCE §阶段门槛）：**A 组 + J 组基础项**

---

## 1. 阶段结论（DSH 口径，只报实测）

| 项 | 结果 |
|---|---|
| 机验条目 | **35 / 35 实测符合预期**（脚本退出码 0） |
| 种子数据独立校验 | **51 / 51 实测符合预期**（退出码 0） |
| 真实浏览器渲染 | 已截屏，见 `P1-04-真实浏览器/skeleton-desktop.png` |
| 已知缺口 | A06 手机真实访问、J13 UI 级、A07 UI 级 —— 需用户手机实访 / 待 P2 表单出现后复验 |
| 缺陷 | 1 个（D1 备份保留策略在恢复路径失效）→ 已修复并加回归断言 J06b |

> **PASS 判定属于 ChatGPT 独立会话**。本文件只提供可复核的原始证据与实测读数。

---

## 2. 验收条目逐条对应（A 组）

| 条目 | 判据 | 实测 | 证据 |
|---|---|---|---|
| A01 无 npm 安装步骤 | 无 package.json / node_modules / package-lock，运行代码无 npm 调用 | 符合 | `P1-03/p1-acceptance-final2.txt` |
| A02 无前端框架 / TypeScript | 无 .ts/.tsx，源码无 react/vue/svelte/angular | 符合 | 同上 |
| A03 无 CDN / 外部字体 | 运行时代码（.cjs/.js/.html/.css）无外部绝对 URL，无 @font-face 远程 | 符合 | 同上（README 里的 `http://my-pc:7701` 是"禁止使用的示例"，属文档非运行时资源） |
| A04 Node 内置 http 监听 7701 | health 200 且源码用 `node:http` | 符合 | 同上 |
| A05 localhost 可访问 | `serverDate=2026-12-11T07:40:17+08:00` | 符合 | 同上 |
| **A06 同 Wi-Fi 手机可访问** | 绑定 `0.0.0.0` + 防火墙规则 Enabled + 本机用局域网 IP 请求 200 | **机验部分符合**；手机真实访问待用户 | `P1-03`（bind/firewall/lanSelf）+ `P0-03/firewall-rule.txt` |
| A07 手机电脑共享服务端 JSON | 手机 UA 写入 `2026-01-03 gmv=12.5` → 桌面端 GET 同源可见 | 机验符合（UI 级待 P6） | `P1-03` |
| A08 无登录单人可用 | 无 Set-Cookie，直接 200，tasks=20/contents=19 | 符合 | `P1-03` |
| A09 无数据库 | 7 份 JSON，无数据库依赖 | 符合 | `P1-03` + `P1-02` |
| A10 重启后数据保留 | 停/起后同一条任务 revision、sortOrder 一致 | 符合 | `P1-03` |

## 3. 验收条目逐条对应（J 组）

| 条目 | 实测 | 证据 |
|---|---|---|
| J01 主数据本地 JSON | data/*.json = 7 份 + startup 日志 | `P1-03` |
| J02 服务端校验 | 合法 200；过期 revision 409；负数 400；小数订单 400；未知字段 400；错 Content-Type 415；`0` 与 `null` 区分成立 | `P1-03` |
| J03 临时文件 + 原子替换 | 代码含 tmp+rename；测试后无 `*.tmp-*` 残留 | `P1-03` |
| J04 并发写入串行化 | 20 并发 PUT → revision 单调、20 个唯一值、JSON 仍可解析 | `P1-03` |
| J05 重要写入有备份 | 9 次写入产生 7 个新快照目录（旧快照按 7 份上限轮转） | `P1-03` |
| J06 至少保留 7 份 | tasks/app-meta/daily-metrics 各 7 | `P1-03` + `P1-05` |
| **J06b（D1 回归）** | 恢复后单文件仍 ≤7 份 | `P1-05/p1-acceptance-final.txt` |
| J07 损坏不覆盖为空 | 写入半截 JSON → 503 + 隔离到 `data/_corrupt/` + 原文件被移走 + 其他实体 200 | `P1-03` |
| J08 恢复前备份当前数据 | 恢复产生的快照内容与恢复前文件**逐字节相同** | `P1-03` |
| J09 恢复校验结构 | schemaVersion=2 的备份 → 退出码 2，数据文件哈希不变 | `P1-03` |
| J10 写入失败保留原文件 | 置只读后 PUT → 500，tasks.json 哈希不变 | `P1-03` |
| J11 路径穿越拒绝 | `/../server.cjs`、`/%2e%2e/server.cjs`、`/assets/../data/tasks.json`、`/assets/%2e%2e/data/tasks.json` 全部 403 | `P1-03` |
| J12 非法字段 / 超大请求 | 未知字段 400；600KB body 413 | `P1-03` |
| J13 服务停止不伪造成功 | 停服后请求被拒（connection refused），无伪成功 | `P1-03`（UI 级待 P2） |
| J14 重启后数据完整 | 逐字段 JSON 完全相等 | `P1-03` |

## 4. ChatGPT 追加的三条 P1 检查点

| 检查点 | 实测 | 证据 |
|---|---|---|
| 只初始化 7 天真实内容 | daily=19（D1–D3 各 1 小红书 + D4–D7 各 4 条），软任务 1 条，无 D8–D30 记录；日期窗口 = 2026-12-08 … 2026-12-14（D4=今天） | `P1-02/verify-data.txt` |
| 恢复前备份 + 恢复后完整性 | 快照逐字节等于恢复前文件；恢复文件与备份源哈希一致；D1 修复后恢复不再突破 7 份 | `P1-05` |
| 手机与电脑共享服务端 JSON | 手机 UA 写入 → 桌面端同源读到；页面无 localStorage 业务写 | `P1-03` + `P1-04` |

## 5. 种子数据的真实性取证（L02/L03 前置）

- 19 条内容的 `hook / points / ending / body / opening / closing` **逐条做 substring 比对**，全部命中
  `10_内容执行包_30天x4平台.md` 原文；21 条素材的 `name / description` 全部命中 `11_素材配置指南.md`。
- 每条内容带 `source{fileName, anchor, verified:false}`；**没有任何一条被标为原稿**。
- 「发涩」在种子内跨 3 个平台出现（抖音 D5、小红书 D5、视频号 D5）→ F07 将来可验。
- 详见 `P1-02/verify-data.txt`（51 项逐条）。

## 6. 缺陷与整改（如实）

| 编号 | 现象 | 发现方式 | 处置 |
|---|---|---|---|
| **D1** | `--restore` 只做"恢复前快照"、不做保留策略，导致该文件快照变 8 份 | DSH 独立统计 backups（**DeepSeek 自测未发现**） | 交 DeepSeek 修 `tools/restore-backup.cjs`，加 `BACKUP_KEEP=7` 清理；DSH 追加 J06b 回归断言 → 通过 |
| 取证脚本问题 1 | A01/A03 误报：README 里"不需要 npm install"与"禁止用 my-pc"的说明文字被当违规 | 复核 | 收紧扫描范围到运行时代码（.cjs/.js/.html/.css） |
| 取证脚本问题 2 | J05 在轮转饱和后不可判（7 不 > 7） | 复核 | 改为"新增快照目录 ≥7" |
| 取证脚本问题 3 | 一度被常驻服务占用 7701，脚本连到**别人的实例**却误判通过 | 发现 3 项异常失败 | 加 `PRE` 断言：跑前 7701 必须空闲，否则直接 exit 2 |
| 取证脚本问题 4 | 测试后数据未完全还原（3 条任务被改写），种子里出现 done/revision>1 | 事后复验 51 项时暴露 | 重建种子（旧 data 存 `data.bak-20261211-074047`）+ 加 `CLEAN2`（7 份文件逐字节等于运行前） |

> 这四类都是**取证工具**的问题，不是产品代码问题；但记录在此，避免下次重复。

## 7. 未满足 / 待用户动作

| 项 | 说明 |
|---|---|
| A06 手机实访 | 需用户手机在同一路由器 Wi-Fi 打开 `http://<LAN_IP>:7701` 并回传截图；防火墙规则已加（`shampoo-ops 7701 (LAN)`，Private，TCP 7701） |
| J13 UI 级 | P1 骨架页无表单，"失败保留输入"要到 P2 有输入框时复验 |
| A07 UI 级 / I11 I12 | P2/P6 复验 |
| 公网仓库 | 未提供地址，**证据目前只能在本地复核**；这是"提交独立验收"的唯一硬缺口（Q10） |

## 8. 本轮改动文件（产品代码，均在 `shampoo-ops/`）

```
server.cjs              1413 行   Node 内置 http 服务：静态 + API + 校验 + 写锁 + 原子写 + 备份 + 日志
index.html                63 行   连通性骨架页
assets/style.css         147 行   冻结色板 + 基础排版
assets/app.js            157 行   loadBootstrap + 状态渲染 + 错误提示
tools/seed-demo.cjs      1085 行  7 天种子生成（逐字取自原始资料）
tools/restore-backup.cjs  432 行  备份列表 / 恢复（含 D1 修复后的 7 份保留）
README.md                134 行   启动 / 局域网 / 备份恢复说明
.gitignore                10 行   data/_corrupt、logs、backups、*.tmp-*
data/*.json              7 份     种子数据（19 任务 + 1 软任务 / 19 内容 / 21 素材 / 5+6 周期任务）
NOTES.md                 95 行   DeepSeek 的歧义取舍（供审阅是否越界）
```

## 9. 现在可以怎么看

- 电脑：`http://localhost:7701`
- 手机（同一 Wi-Fi）：`http://<LAN_IP>:7701`
- 服务进程：`node server.cjs`（PID 75872，隐藏窗口后台）
- 数据：`shampoo-ops/data/*.json`；备份：`shampoo-ops/backups/`；日志：`shampoo-ops/logs/app-20261211.log`
