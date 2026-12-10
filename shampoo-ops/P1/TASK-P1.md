# P1 任务书｜项目骨架 / Node 服务 / 局域网 / JSON 读写与备份

- 项目：洗发水全平台运营工作台（shampoo-ops）
- 产品目录（= 你的工作目录）：`<WORKBENCH>\shampoo-ops`
- 阶段门槛（05-ACCEPTANCE）：**A01–A10 技术约束 + J01–J06、J10–J14 持久化基础项**
- 下发：DSH｜实现：DeepSeek headless｜验收：ChatGPT 独立会话
- 版本：v1（2026-12-11）

> 只做本文件写的事。规格未写的不做；规格内有歧义的，按本文件为准，把疑问写进 `NOTES.md`。
> **禁止**新增依赖、框架、构建工具；**禁止** npm install；**禁止**任何外部网络资源。

---

## 0. 产出清单（P1 只交这 10 个文件）

| # | 文件 | 说明 | 行数预算 |
|---|---|---|---|
| 1 | `server.cjs` | Node 内置 http 服务：静态 + API + 校验 + 写锁 + 原子写 + 备份 + 日志 | 600–900 |
| 2 | `index.html` | P1 只做**连通性骨架页**（不是 P2 的正式界面） | 60–100 |
| 3 | `assets/style.css` | 冻结色板变量 + 基础排版（P2 再补卡片层） | 120–200 |
| 4 | `assets/app.js` | 只做 `loadBootstrap` + 连通状态渲染 + 错误提示 | 100–160 |
| 5 | `tools/restore-backup.cjs` | 备份列表 / 恢复 CLI | 120–200 |
| 6 | `tools/seed-demo.cjs` | 生成 7 天种子数据（见 §6） | 400–700 |
| 7 | `data/tasks.json` | 由 seed 生成；首次启动时若缺失由 server 建空结构 | — |
| 8 | `data/contents.json` 等其余 6 份 | 同上 | — |
| 9 | `README.md` | 启动、局域网访问、备份恢复、数据位置说明 | 60–120 |
| 10 | `.gitignore` | 忽略 `data/_corrupt/`、`logs/`、`backups/`、`*.tmp-*` | 10 |

**不要**创建 `_过程/` 下任何文件；**不要**改 `../handoff/`、`../_过程/` 里的任何东西。

---

## 1. 硬约束（违反即不合格）

1. Windows + Node.js 24，**只用 Node 内置模块**（`http`/`fs`/`path`/`url`/`crypto`）。
2. 前端**原生 HTML/CSS/JS**；无 React/Vue/Svelte/Angular/TypeScript；无构建工具；无 CDN；无外部字体（字体用 `"Microsoft YaHei UI","Microsoft YaHei",system-ui`）。
3. 监听 `0.0.0.0:7701`（端口写死常量 `PORT = 7701`）。电脑用 `http://localhost:7701`，手机用电脑局域网 IP。
4. 数据权威副本 = `data/*.json`，**不用数据库，不用 localStorage 存业务数据**。
5. 无登录、无权限系统。
6. 所有 JSON 与源码文件 **UTF-8 无 BOM** 写盘。
7. 不实现 P2–P7 的界面功能（任务卡、详情面板、进度条、标注、手机抽屉）——P1 只证明"服务通、数据通、备份通"。

---

## 2. 数据文件与 schema

每个文件顶层固定：

```json
{ "schemaVersion": 1, "items": [] }
```

`data/app-meta.json` 是单对象：

```json
{ "schemaVersion": 1, "appVersion": "1.0.0", "lastBackupAt": null, "lastDataWriteAt": null }
```

字段（**严格按此，多一个都不收**）：

**Task**（`tasks.json`）
`id, level(daily|weekly|monthly), date(YYYY-MM-DD|null), periodKey(string|null), platform(douyin|xiaohongshu|wechat_channel|wechat_mp|internal), contentId, title, publishAt("HH:mm"|null), estimatedMinutes(int|null), status(pending|in_progress|done), isRequired(bool), sortOrder(int), createdAt, updatedAt, revision(int)`

**Content**（`contents.json`）
`id, platform, title, painPoints[], script{}, materialIds[], source{fileName,anchor,verified}, createdAt, updatedAt, revision`

**Material**（`materials.json`）
`id, name, description, status(pending|done|reshoot), relatedContentIds[], relatedTaskIds[], createdAt, updatedAt`

**PeriodTask**（`period-tasks.json`）
`id, level(weekly|monthly), periodKey, title, status(pending|in_progress|done), sortOrder, createdAt, updatedAt`

**Metric**（`daily-metrics.json`）
`date(YYYY-MM-DD，主键), gmv(number|null), orders(int|null), adSpend(number|null), cac(number|null), followers(int|null), createdAt, updatedAt`

**Annotation**（`annotations.json`）
`id, page, target{componentId,label}, comment, status(open|resolved), createdAt, updatedAt, resolvedAt(string|null)`

时间戳格式：ISO8601 带 `+08:00`，例如 `2026-12-11T09:00:00+08:00`（用本地时间自己拼，**不要用 `toISOString()`**）。

---

## 3. 服务端：路由与响应

统一响应：

```json
{"ok":true,"data":{},"error":null}
{"ok":false,"data":null,"error":{"code":"...","message":"...","details":{}}}
```

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 返回 `index.html` |
| GET | `/assets/*` | 静态文件（css/js/png/svg/ico） |
| GET | `/api/health` | `{ok,data:{status:"ok",appVersion,schemaVersion,serverDate},error:null}` |
| GET | `/api/bootstrap` | `data:{serverDate,appVersion,schemaVersion,tasks:[],contents:[],materials:[],periodTasks:[],dailyMetrics:[],annotations:[]}` |
| GET | `/api/tasks` `/api/contents` `/api/materials` `/api/period-tasks` `/api/daily-metrics` `/api/annotations` | 列表；`/api/tasks?date=YYYY-MM-DD`、`/api/tasks?level=daily`、`/api/period-tasks?periodKey=...` 可选过滤 |
| PUT | `/api/tasks/:id` `/api/contents/:id` `/api/materials/:id` `/api/period-tasks/:id` | 按 id 更新单条 |
| PUT | `/api/daily-metrics/:date` | 按日期 upsert |
| POST | `/api/annotations` | 新建，服务端生成 `annotation-0001` 递增 id 与 createdAt |
| PUT | `/api/annotations/:id` | 更新（含 status→resolved 时写 resolvedAt） |

### 3.1 校验（任何一条不过 → 报错且**文件字节不变**）

| 检查 | 规则 | 错误码 |
|---|---|---|
| Content-Type | PUT/POST 必须含 `application/json` | 415 `UNSUPPORTED_MEDIA_TYPE` |
| 体积 | body ≤ 512KB | 413 `PAYLOAD_TOO_LARGE` |
| JSON 解析 | 必须可解析 | 400 `BAD_JSON` |
| 字段白名单 | 只接受 §2 列出的字段；未知字段 → 拒 | 400 `UNKNOWN_FIELD` |
| 类型/范围 | 见 §3.2 | 400 `INVALID_FIELD` |
| 引用完整性 | `contentId`/`materialIds` 必须存在 | 400 `BROKEN_REFERENCE` |
| revision | PUT 必须带 `revision` 且等于当前值 | 409 `REVISION_CONFLICT` |
| 目标不存在 | PUT 不存在的 id | 404 `NOT_FOUND` |
| Host | Host 头主机名必须 ∈ {`localhost`,`127.0.0.1`,`::1`} 或 RFC1918（`10.x`、`192.168.x`、`172.16–31.x`） | 403 `FORBIDDEN_HOST` |
| Origin | 若带 Origin，其主机名必须同上 | 403 `FORBIDDEN_ORIGIN` |
| 静态路径 | decodeURIComponent 后含 `..` 或解析结果不在项目根内 | 403 `FORBIDDEN_PATH` |
| 方法 | 非上表方法 | 405 `METHOD_NOT_ALLOWED` |

### 3.2 字段规则

- `gmv`/`adSpend`/`cac`：`null` 或 ≥0 的数字，最多 2 位小数；`orders`/`followers`：`null` 或 ≥0 整数；`estimatedMinutes`：`null` 或 ≥0 整数；`durationSeconds`：`null` 或 ≥0 整数。
- 负数、非整数赋给整数字段、字符串数字 → 400。
- **`null` 与 `0` 必须区分**：传 `null` 存 `null`，传 `0` 存 `0`；缺失字段视为"不修改"（PUT 局部更新语义：只覆盖请求里出现的字段）。
- `date`/`periodKey` 格式必须分别匹配 `^\d{4}-\d{2}-\d{2}$` / `^\d{4}-W\d{2}$` 或 `^\d{4}-\d{2}$`。
- `status`/`level`/`platform` 必须 ∈ 枚举。
- 成功写入后：`updatedAt` 刷新为当前时间，`revision` +1（Metric 无 revision 字段则不增）。

### 3.3 写入安全（顺序不可换）

1. 校验通过 → 2. 取**文件级队列锁**（同一文件串行，不同文件并行）→ 3. 重新读取该文件最新内容 → 4. 合并目标记录 → 5. 备份当前文件（§4）→ 6. 写 `<file>.tmp-<pid>-<ts>` → 7. `fs.rename` 覆盖 → 8. 释放锁 → 9. 写日志 + 更新 `app-meta.lastDataWriteAt`。

- 任一步失败：删除临时文件，**原文件保持原字节**，返回 500 `WRITE_FAILED`（含 `details.reason`）。
- 并发 20 个 PUT 打到同一条：必须串行处理，最终值 = 最后一次成功请求的值，`revision` 单调递增，不得出现半个 JSON。
- 读文件时若解析失败（JSON 损坏）：把坏文件 `rename` 到 `data/_corrupt/<YYYYMMDD-HHMMSS>-<name>.json`，**不重建空文件**，该实体接口返回 503 `DATA_CORRUPTED`（消息里写明"坏文件已隔离，可从 backups 恢复"），其他实体不受影响。

---

## 4. 备份与恢复

### 4.1 备份（写入时自动）

每次成功写入前，把**将被修改的那份文件**复制到：

```
backups/<YYYYMMDD-HHMMSS-mmm>/<原文件名>
```

保留策略：**每个数据文件各自保留最近 7 份**；写入后清扫更旧的目录（目录空了就删）。
`app-meta.json` 也备份，但同样只留 7 份。`app-meta.lastBackupAt` 在备份成功后更新。

### 4.2 恢复 CLI（`tools/restore-backup.cjs`）

```
node tools/restore-backup.cjs --list
node tools/restore-backup.cjs --list --file daily-metrics.json
node tools/restore-backup.cjs --restore <备份目录名> --file <文件名>
```

- `--list`：按时间倒序列出备份目录 + 每个目录里的文件 + 字节数（纯文本表格，中文对齐不要求）。
- `--restore`：
  1. 校验备份文件 JSON 可解析且 `schemaVersion === 1`，否则退出码 2 并打印原因；
  2. **先把当前文件备份到新的 `backups/<新时间戳>/`**（"恢复前先备份"）；
  3. 原子替换（临时文件 + rename）；
  4. 打印 "restored <file> from <dir> (pre-restore snapshot: <dir2>)"；
  5. 退出码 0。
- 服务运行时执行恢复：允许，但要在日志里记一条 `restore` 事件。

---

## 5. 日志

`logs/app-YYYYMMDD.log`，JSON Lines，每行：

```json
{"ts":"2026-12-11T09:12:33+08:00","level":"info","event":"write","file":"tasks.json","id":"task-...","ms":12,"status":200}
```

**不记录请求体**（隐私）。错误事件记 `code` 与 `details.reason`。

---

## 6. 种子数据（7 天真实内容，不伪造）

语义：**D4 = 今天（2026-12-11，周五）**，7 天窗口 = D1 `2026-12-08` … D7 `2026-12-14`。
锚点必须写成 `tools/seed-demo.cjs` 顶部常量 `ANCHOR_DAY_INDEX = 4`，日期由"今天 - (4 - 天序)"推导，**不要硬编码日期字符串**。
`periodKey`：周任务用 ISO 周（今天 = `2026-W50`，周一为首日），月任务用 `2026-12`。
`publishAt` / `estimatedMinutes` 用固定默认表（来源：`design/ui-reference.png`）：抖音主条 `11:30/40`、抖音副条 `17:30/35`、小红书 `15:00/30`、视频号 `19:00/25`、公众号软任务 `20:30/60`。

### 6.1 任务（必须 19 条 daily + 1 条 soft，不多不少）

| 天 | 平台 | 内容标题（与源文件一致） |
|---|---|---|
| D1 | 小红书 | 洗发水配料表只看前5行，能省几百块 |
| D2 | 小红书 | 你越洗越油，可能是表活用错了 |
| D3 | 小红书 | 泡沫越多≠洗得越干净，这是个误会 |
| D4 | 抖音（主） | 查备案 |
| D4 | 抖音（副） | 摸发根 |
| D4 | 小红书 | 断发和掉发是两件事 |
| D4 | 视频号 | 查备案（慢版） |
| D5 | 抖音（主） | 涩我不狡辩 |
| D5 | 抖音（副） | 洗法反了 |
| D5 | 小红书 | 无硅油洗发水真的好用吗 |
| D5 | 视频号 | 涩我不狡辩（慢版） |
| D6 | 抖音（主） | 理发店洗两遍（低泡专项 1/5） |
| D6 | 抖音（副） | 掉和断是两件事 |
| D6 | 小红书 | 头皮护理3个动作 |
| D6 | 视频号 | 泡沫少（A4 慢版） |
| D7 | 抖音（主） | 前两周难受 |
| D7 | 抖音（副） | 摸发根（变体） |
| D7 | 小红书 | 为什么第二天就油 |
| D7 | 视频号 | 前两周难受（慢版） |

**软任务 1 条**：`id` 形如 `task-<D4日期>-wechat_mp-01`，`level=weekly`、`isRequired=false`、`periodKey=本周 ISO 周`、`title="公众号第1篇：17行配料表"`、`platform=wechat_mp`、`date=null`。
**软任务不写入 `period-tasks.json`**（该实体无 `isRequired`）。

状态：全部 `pending`；`sortOrder` 按当天顺序 1..n；`revision=1`。
`id` 规则：`task-<YYYYMMDD>-<dy|xhs|sph|mp>-<NN>`（如 `task-20261211-dy-01`）。

### 6.2 内容（19 条，**逐字取自源文件，不许改写、不许编**）

源文件（UTF-8）：`..\_过程\原始资料\utf8\10_内容执行包_30天x4平台.md`

| 天 | 行范围 | 覆盖内容 |
|---|---|---|
| D1 | 56–89 | 小红书：配料表只看前5行 |
| D2 | 90–112 | 小红书：你越洗越油 |
| D3 | 113–146 | 小红书：泡沫越多≠洗得干净 |
| D4 | 147–207 | 抖音 A1 查备案 / 抖音 B1 摸发根 / 小红书 断发和掉发 / 视频号 A1 慢版 |
| D5 | 208–259 | 抖音 A3 / 抖音 B2 / 小红书 无硅油 / 视频号 A3 慢版 |
| D6 | 260–311 | 抖音 LB1 理发店 / 抖音 B3 掉vs断 / 小红书 头皮护理3个动作 / 视频号 A4 慢版 |
| D7 | 312–364 | 抖音 A5 / 抖音 B1 变体 / 小红书 为什么第二天就油 / 视频号 A5 慢版 |

- `script` 字段按平台填：抖音 `{hook, points[3], ending, shootingMethod, durationSeconds}`；小红书 `{coverText, headline, body, tags[], imageRequirements[]}`；视频号 `{opening, keyPoints[3], closing, shootingMethod, durationSeconds}`。
- `painPoints` 从该条内容语义取（如「洗后发涩」「低泡是否洗得干净」），**不得写功效/检测结论**。
- `source`：`{"fileName":"10_内容执行包_30天x4平台.md","anchor":"D5 · 洗完发涩","verified":false}`。
- `materialIds`：按 `11_素材配置指南.md`「四、素材和内容的对应关系」填（如抖音 A1 → `["material-t2","material-s8"]`）；没有对应关系就填 `[]`。
- **正文里出现功效承诺、检测数据、用户评价时，一律照原文录入，不得美化、不得补充**。

### 6.3 素材（21 条，来自 `11_素材配置指南.md` 第 39–97 行）

- S1–S10（场景视频，10 条）、P1–P6（产地，6 条）、T1–T5（图文，5 条）。
- `id`：`material-s1` … `material-s10`、`material-p1` … `material-p6`、`material-t1` … `material-t5`。
- `name`：该表「素材」列原文；`description`：「具体怎么拍/怎么弄」列原文。
- `status`：全部 `pending`；`relatedContentIds`/`relatedTaskIds` 按 §6.2 反向填，填不准就留 `[]`。

### 6.4 周期任务（5 + 6）

周任务（`periodKey` = 今天所属 ISO 周）：`补拍素材`、`采集20条竞品评论`、`周度对账`、`更新达人台账`、`爆款复盘`（`sortOrder` 1–5）。
月任务（`periodKey` = `2026-12`）：`月度复盘`、`素材盘点`、`达人结算`、`关键词复查`、`痛点库归档`、`复购回访`（`sortOrder` 1–6）。
两条都 `status=pending`。

### 6.5 其余

`daily-metrics.json`：`items: []`（不造数据）。
`annotations.json`：`items: []`。
`app-meta.json`：`appVersion:"1.0.0"`、`lastBackupAt:null`、`lastDataWriteAt:null`。

---

## 7. 前端骨架（P1 只做这一件事）

`index.html` + `assets/app.js`：

- 顶部：`洗发水运营工作台` + 副标题；
- 一块状态卡：`服务连接：正常/失败` + `服务端日期` + 六个数据集的条数（tasks/contents/materials/periodTasks/dailyMetrics/annotations）；
- 一块"数据位置"说明：数据在服务端 `data/*.json`，本页不写 localStorage；
- 失败态：显示 HTTP 状态 + `error.code`，**保留已输入内容**（P1 无表单，只需保证不崩）。
- `style.css` 必须定义冻结色板（变量名固定）：

```css
:root{
  --color-bg:#F5F3EC; --color-surface:#FFFEFA; --color-primary:#244C3B;
  --color-primary-hover:#193D2E; --color-accent:#E98568; --color-text:#252923;
  --color-muted:#777D73; --color-border:#E7E3D9; --color-success:#3F805D;
  --color-warning:#D58A43; --color-danger:#C85C52;
}
```

---

## 8. 你（DeepSeek）必须自测并把真实输出贴回来

在 `shampoo-ops` 目录执行：

1. `node tools/seed-demo.cjs` → 打印各文件条数；再跑一次必须**幂等**（不重复追加，按 id upsert）。
2. `node server.cjs` 起服务（后台），然后：
   - `curl http://127.0.0.1:7701/api/health`
   - `curl http://127.0.0.1:7701/api/bootstrap`
   - `curl -X PUT .../api/tasks/<id> -H "Content-Type: application/json" -d '{"status":"done","revision":1}'`（成功）
   - 同一条再发 `revision:1` → 必须 409
   - 负数 `{"gmv":-1,...}` → 400
   - 未知字段 `{"foo":1,...}` → 400
   - `curl "http://127.0.0.1:7701/../server.cjs"` → 403
   - `node tools/restore-backup.cjs --list` → 有输出
3. 停服务，重起，再 `GET /api/tasks` 确认改动仍在（A10/J14）。
4. 把每条命令 + 输出 + 退出码写进 `SELFTEST.md`（新建该文件）。**没有 SELFTEST.md 视为未完成。**

---

## 9. 明确禁止

- 加任何 P2–P7 的功能（任务卡、进度条、详情面板、搜索、标注、手机抽屉）。
- 引入 npm 包、CDN、外链字体、构建脚本。
- 用 `localStorage`/`sessionStorage` 存业务数据。
- 编造脚本内容、功效、检测、评价；脚本一律逐字取源文件。
- 改 `data/*.json` 之外的东西来"让测试过"。
- 把端口改成 7701 以外的值。

---

## 10. 交付回报格式

1. 文件清单（路径 + 行数）
2. `SELFTEST.md` 里的真实输出（逐条）
3. 你遇到的歧义 / 自主决定（写进 `NOTES.md`）
4. 未完成项（如有，直说，不要藏）
