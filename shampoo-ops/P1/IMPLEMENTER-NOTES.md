# NOTES｜P1 服务端实现中的歧义与自主决定

任务书：`../_过程/tasks/P1-TASK.md`（v1，2026-12-11）。
本步按 DSH 指令只交服务端：`server.cjs`、`README.md`、`.gitignore`、`NOTES.md`。
`index.html`、`assets/`、`tools/`、`data/` 的种子数据均不在本步范围，未创建、未修改。

## A. 规格有歧义、我做了取舍的点

1. **`revision` 只对 tasks / contents 生效**
   §2 的 schema 里只有 Task、Content 有 `revision`；Material、PeriodTask、Metric、Annotation 没有。
   §3.1 写「PUT 必须带 revision」，§3.2 又说「Metric 无 revision 字段则不增」，两处冲突。
   实现按 schema 走：tasks / contents 的 PUT 必须带 `revision` 且与当前值相等（否则 409 `REVISION_CONFLICT`）；
   其余实体不接受 `revision`（会按 `UNKNOWN_FIELD` 拒），并发一致性靠文件级写锁保证。

2. **服务端维护字段不允许客户端改**
   `id`（值必须等于 URL 里的 id）、`createdAt`（必须等于当前值）、`updatedAt`、`resolvedAt` 由服务端维护；
   请求里带不同的值 → 400 `INVALID_FIELD`，不做静默忽略。`revision` 只用于冲突检查，不按请求体写入。

3. **嵌套对象合并策略**
   §3.2 只说「只覆盖请求里出现的字段」，未说嵌套怎么办。
   实现：`script` / `source` / `target` 做**一层浅合并**（保留未提交的子字段），数组整体替换。见 `applyPatch`。

4. **`script` 的子字段白名单取三平台并集**
   §6.2 给了抖音/小红书/视频号三套 `script` 形状，§3 没有定义嵌套白名单。
   为避免「P2 填别的平台字段就被拒」，白名单 = 三者并集（`hook/points/ending/shootingMethod/durationSeconds/coverText/headline/body/tags/imageRequirements/opening/keyPoints/closing`），
   其它子字段 → 400 `UNKNOWN_FIELD`。长度未强制（如 `points` 不强制正好 3 条）。

5. **`data/*.json` 缺失（含已被隔离）不等于「首次启动」**
   启动时只补建缺失文件；运行中读到缺失文件 → 503 `DATA_CORRUPTED`（`details.reason="missing"`），**不重建**。
   理由：§3.3 明确「不重建空文件」，运行中自动重建会掩盖数据丢失。

6. **bootstrap 遇到坏文件整体 503**
   §3.3 说「该实体接口返回 503，其他实体不受影响」。bootstrap 一次要读 6 个文件，
   我选择**整体 503 + details.file 指明坏文件**，不返回「半套 + 空数组」——空数组会被前端当成「真的没数据」。
   单实体列表接口仍只影响自己那一个文件。

7. **app-meta 更新失败不回滚数据写入**
   §3.3 的第 9 步（更新 `lastDataWriteAt`）在释放锁之后。此时数据已经 rename 成功，
   若再把响应改成 500，客户端会重试并以为没写进去。实现：app-meta 写失败只记一条 `warn` 日志，数据写入照常 200。

8. **时间戳固定 +08:00**
   §2 要求形如 `...+08:00` 且「用本地时间自己拼」。实现用「UTC 毫秒 + 480 分钟」再用 `getUTC*` 拼字符串，
   不依赖机器时区设置也不使用 `toISOString()`；本机时区正是 China Standard Time，输出与本地时间一致。

9. **静态服务默认拒绝**
   §3.1 只要求「decodeURIComponent 后含 `..` 或解析结果不在项目根内」→ 403。
   实现更严：**只服务 `/`、`/index.html`、`/assets/*`**，其它路径一律 403 `FORBIDDEN_PATH`。
   带来的差别：`curl "http://127.0.0.1:7701/../server.cjs"` 被 curl 规范化成 `/server.cjs` 也返回 403
   （不是 404），`--path-as-is` 与 `%2e%2e` 编码同样 403。
   `/assets/*` 只放行 css/js/html/png/svg/ico/jpg/jpeg/webp/gif，其它扩展名 403。

10. **`/favicon.ico` 返回 204**，避免 P1 骨架页控制台刷 403 噪音；未写入任何文件。

11. **未知 query 参数忽略**，已支持的过滤参数（`tasks?date=`、`tasks?level=`、`period-tasks?periodKey=`）值非法时 400。
    单条 GET（如 `GET /api/tasks/:id`）规格未定义 → 405 `METHOD_NOT_ALLOWED`。

12. **POST /api/annotations 的必填与默认值**
    必填 `page`、`comment`；`target` 缺省补 `{componentId:"",label:""}`；`status` 缺省 `open`；
    `status=resolved` 创建时 `resolvedAt` 直接写当前时间。请求里带 `id` 一律 400（服务端生成 `annotation-0001` 递增）。

13. **daily-metrics 的 `date` 以 URL 为准**
    `PUT /api/daily-metrics/:date` 里 body 带 `date` 时必须与 URL 一致，否则 400；不带则用 URL 的日期。
    body 里不允许 `createdAt/updatedAt`（服务端维护）。

14. **备份目录名冲突**
    同一毫秒内两次备份会撞名（不同文件可能并发）。实现：目录已存在时追加 `-01`、`-02`… 后缀，最多 100 次。

15. **`logs/` `backups/` `data/_corrupt/` 由服务端创建**，已在 `.gitignore` 忽略；`data/*.json` 未忽略（它是权威数据副本）。

16. **windows rename 重试**
    并发自测时出现一次 `EPERM: operation not permitted, rename ...`（外部句柄/杀毒/同步盘瞬时占用）。
    已加 `renameWithRetry`：仅对 `EPERM/EBUSY/EACCES` 重试（40 次 × 25ms），其余错误立即失败；
    原子语义不变，失败时仍删临时文件、原文件字节不变、返回 500 `WRITE_FAILED`。重试后 20 并发复测无 500。

17. **行数超预算**
    §0 给 `server.cjs` 的行数预算 600–900，实际 1401 行（非空 1269 行）：主要是字段定义表、逐条错误 `details`、
    以及 Host/Origin/静态白名单/重试逻辑的展开写法。功能与规格一一对应，没有引入依赖。

## B. 本步未做 / 留给后续步骤

- `index.html`、`assets/style.css`、`assets/app.js`、`tools/restore-backup.cjs`、`tools/seed-demo.cjs`：
  按 DSH 指令本步不碰。
- 因此 `GET /` 目前返回 404 `NOT_FOUND`（消息写明 index.html 尚未创建），`/api/restore` 之类不存在。
- `restore` 日志事件由 `tools/restore-backup.cjs` 负责写入（服务运行中恢复时追加一行 JSON），本步无该文件。
- `SELFTEST.md`：任务书 §8 要求在完整 P1 交付时提交；本步按要求不额外落盘，真实命令与输出已随交付回报贴出。
- `data/*.json` 当前是服务端首次启动生成的空结构（`items: []`）。自测时写入的临时记录（1 条 task、1 条 metric、
  1 条 annotation）与 `data/_corrupt` 里的损坏样本、测试产生的 `backups/`、`logs/` 均已清理，
  避免与后续 seed 的 id（如 `task-20261211-dy-01`）冲突。

## C. 自测覆盖（真实命令与输出见交付回报）

health / bootstrap / 列表过滤 / PUT 成功 / 409 冲突 / 400（负数、未知字段、类型错、非整数、悬空引用）/
404 / 415 / 413（600KB）/ 405 / 403（Host、Origin、路径穿越、`%2e%2e`、`/server.cjs`）/
503 损坏隔离与「不重建」/ 20 并发写（metric 无 revision、task 带 revision 重试）/ 重启后数据仍在 /
备份每文件 ≤7 份 / 首次启动只补缺失文件、已有文件不被覆盖。
