# P2 任务书｜今日工作台（桌面端）＋ 任务详情

- 产品目录：`<WORKBENCH>\shampoo-ops`
- 门槛：**B01–B12 + C01–C08**（05-ACCEPTANCE）
- 前置：P1 已交付（server.cjs / data 种子 / 骨架页）；ChatGPT 判 23 PASS / 0 FAIL / 1 BLOCKED(A06)
- **变更 CR-001 已生效：只做电脑端**。不写手机断点、不做底部抽屉、不写 <768px 媒体查询。
- 数据：已有 `data/*.json`（今日 4 条 hard task + 1 条公众号软任务 + 19 contents + 21 materials + 5 周/6 月任务）。**不要改 data/`，不要改 server.cjs`、`tools/`**。

---

## 1. 布局（仅桌面，最小 1024px）

```
┌─────────────────────────────────────────────────────────────┐
│ 顶栏：洗发水运营工作台 ｜ 2026年12月11日 星期五 ｜ 今日 0/4 0% │
├───────────────────────────────────────┬─────────────────────┤
│ 左栏（1fr，最小 720px）                │ 右栏 400px sticky    │
│ ①今日进度  ②今日发布计划               │ 任务详情（独立滚动） │
│ ③今日数据  ④周/月进度                  │                     │
└───────────────────────────────────────┴─────────────────────┘
```

- 右栏 `position: sticky; top: 16px; max-height: calc(100vh - 32px); overflow-y: auto`。
- 左侧 4 区**顺序固定**（不要按"工作环节"重排）。
- 间距 16px 网格；卡片圆角 12–16px；卡片底 `--color-surface`，边框 `1px solid --color-border`。

## 2. 各区块规格

### ① 今日进度（`data-component-id="dash.today-progress"`）
- 日期：`2026年12月11日 星期五`（本地时间，不许用 UTC 切片）
- 数字：`完成 0 / 4`、`完成率 0%`
- 进度条：`role="progressbar" aria-valuemin=0 aria-valuemax=100 aria-valuenow=<百分比>`
- 分母 = 今天 `level=daily && isRequired=true` 的条数；**公众号软任务不计入**
- 当天无硬任务：显示 `—` 而不是 0% 或 NaN

### ② 今日发布计划（`dash.plan-list`）
每张卡（`dash.plan-card`，`data-task-id`）必须有：
平台徽章（抖音/小红书/视频号/公众号）、内容名、发布时间 `11:30`、预计耗时 `40 分钟`、状态胶囊、快捷完成按钮。
状态 4 态（**不能只靠颜色**，必须带文字 + 图标）：
`待开始`（中性）/`进行中`（主色浅底）/`已完成`（绿勾 + 文字）/`超时`（珊瑚/红 + 文字，**派生不落盘**：今天 + `publishAt < 当前时间` + 未完成）。
点击卡片任意位置 → 选中 → 右栏渲染该任务详情；点勾按钮 → 直接完成（不选中也能勾）。

### ③ 今日数据（`dash.data-form`）
- 5 个输入：GMV（元）/ 订单数 / 广告消耗（元）/ CAC（元）/ 涨粉
- 标题写明记录日期：默认**昨天**（`2026-12-10`，工作流是"9:00 填昨天数据"），日期文本必须可见
- 保存：`PUT /api/daily-metrics/<date>`；成功显示 `已保存 09:12`；失败**保留输入** + 显示 `error.code` 与一句中文说明
- 空值语义：清空 → 提交 `null`；填 `0` → 提交 `0`；两者输入框视觉要能区分（空 vs 0）
- 回车不提交整页刷新（用 `type="button"` 或阻止默认）

### ④ 周/月进度（`dash.period-progress`）
- 周：`完成 0 / 5`、剩余 5、完成率 0%（`period-tasks` 里 `level=weekly && periodKey=本周`）
- 月：`完成 0 / 6`、剩余 6、完成率 0%
- 公众号软任务（`level=weekly && isRequired=false`）**单列一行**，显示 `软任务·不计入完成率`

## 3. 右栏详情（C 组）

空状态（未选中）：`从左侧选择一条今日任务` + 一句说明。
选中后渲染：

**通用**：平台、标题、发布时间、预计耗时、拍摄说明、对应痛点、素材依赖、`完成 / 撤销完成` 按钮。

**按 platform 渲染专属字段（不要一套字段硬塞四个平台）**

| platform | 字段 |
|---|---|
| douyin | 钩子（逐字）、3 个要点、收尾（逐字）、拍法、时长（秒） |
| xiaohongshu | 封面大字、标题、正文全文、标签、配图要求 |
| wechat_channel | 开头一句、中间要点、结尾引导语、拍摄说明、时长 |
| wechat_mp | 标题、五段结构（每段 heading + 这段讲什么）、结尾钩子 |

- 正文长文：可换行、可滚动、**不横向溢出**（`white-space: pre-wrap; overflow-wrap: anywhere`）
- 字段缺失（`null` / 空数组 / 空串）：该字段位置显示 `未填写`（不是空白、不是 undefined）
- 素材依赖：按 `content.materialIds` 显示名称 + 状态（待拍摄/已拍摄/需补拍）；无素材显示 `无素材依赖`
- `contentId` 必须命中 `contents`；命中失败显示 `内容未找到（contentId: xxx）` 且不崩

## 4. 交互与状态

- 单一 state：`{serverData, uiState:{selectedTaskId}, formDrafts, errors}`；列表用事件委托，不整页重绘。
- 完成/撤销：`PUT /api/tasks/:id`，body 带当前 `revision`；成功后**只更新该卡与两处进度数字**，不重新拉整页。
- `409 REVISION_CONFLICT`：提示 `这条任务已被另一个窗口修改，已为你刷新`，然后重新 `GET /api/tasks` 并重渲染。
- 刷新页面后状态保留（服务端权威）；**禁止 localStorage/sessionStorage 存业务数据**。
- 失败一律保留输入 + 给中文原因 + 可重试。

## 5. 视觉（沿用冻结色板，不新增颜色）

`--color-bg #F5F3EC` / `--color-surface #FFFEFA` / `--color-primary #244C3B` / `--color-primary-hover #193D2E` / `--color-accent #E98568` / `--color-text #252923` / `--color-muted #777D73` / `--color-border #E7E3D9` / `--color-success #3F805D` / `--color-warning #D58A43` / `--color-danger #C85C52`
字体 `"Microsoft YaHei UI","Microsoft YaHei",system-ui`；标题 19px / 正文 13.5px / 辅助 11.5px；过渡 ≤150ms；**不做**深色大屏、重渐变、玻璃拟态、大动画。

## 6. 文件与分工

| 文件 | 本步改什么 |
|---|---|
| `index.html` | 换成正式两列骨架（保留 `#app` 根节点与 `assets/app.js` 引用） |
| `assets/style.css` | 追加布局与卡片层；**保留现有色板变量定义** |
| `assets/app.js` | 重写为：state / api / render.dashboard / render.taskCard / render.progress / render.detail / render.period / saveMetrics / saveTaskStatus / events |
| 其它 | 一律不动 |

## 7. 自测（必须贴真实输出）

用无头 Chrome（`--headless=new --dump-dom` / `--screenshot`）或 Playwright-free 的 CDP 脚本，真实操作：

1. 加载 `http://127.0.0.1:7701/`，断言：4 张任务卡、进度 `0 / 4`、周 `0 / 5`、月 `0 / 6`。
2. 点第 1 张卡 → 右栏出现对应标题，且平台字段区块存在。
3. 点该卡"完成"→ 卡变`已完成`、进度变 `1 / 4`、右栏按钮变`撤销完成`。
4. 刷新页面 → 仍是 `1 / 4` 且该卡已完成。
5. 点"撤销完成"→ 回到 `0 / 4`。
6. 今日数据填 `1000 / 3 / 100 / 33.33 / 5` → 保存 → 出现 `已保存`；刷新后值仍在。
7. 空状态：把某字段清空保存 → 服务端为 `null`（可用 `curl` 复核）。
8. 贴出 `GET /api/bootstrap` 与上述断言的真实输出。

## 8. 禁止

- 手机端适配（媒体查询、抽屉、44px 触摸）
- 标注模式（P5）、搜索与素材库页面（P3）、数据历史列表（P4）
- 改 `server.cjs`、`tools/`、`data/`
- 引入任何依赖、CDN、外部字体、构建工具
- 用 localStorage 存业务数据
- 只调 JS 函数当界面测试（必须真实点击 DOM）
