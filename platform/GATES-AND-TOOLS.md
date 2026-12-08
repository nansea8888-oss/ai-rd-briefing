> ⚠ **本文件不是规则来源，只作展开/记录用。**
> 唯一真相源是 [`BLUEPRINT.md`](BLUEPRINT.md)。本文件与它冲突时，**一律以 BLUEPRINT.md 为准。**
> 本文件角色：卡点技术实现展开（命令行与判定细节）
> 同步时间：2026-12-08

# 卡点判定与强制工具（P0 整改后）

> 配套：`WORKFLOW.md`（13 步流程）· `SESSION-TOPOLOGY.md`（3 个对话）
> 本文件回答一个问题：**怎么让卡点成为真的门禁，而不是绿灯泡。**

---

## 一、为什么要有这份文件

独立审核（2026-12-08）判定：

> **七道卡点没有一道完整验证了自己宣称的通过条件。**
> **这不是卡点精度不够，而是判定对象错了。**
> **文件存在性检查适合做进度面板，不能充当质量门禁。**

**修复前的反例**：一份写着「判定：FAIL，禁止交付」的 VERDICT.md，只要文件存在，C6 就显示通过。

---

## 二、六种状态（不再只有「绿/红」）

| 状态 | 含义 |
|---|---|
| **PASS** | 有充分证据证明满足条件 |
| **FAIL** | 有证据证明不满足 |
| **BLOCKED** | 缺少环境、数据或证据，无法判断 |
| **PENDING** | 尚未执行 |
| **STALE** | 原结论因版本变化而失效（**这个状态最关键**） |
| **N/A** | 经明确规则判定不适用 |

**STALE 解决的是**：改了代码之后，旧版本的 PASS 文件不能继续为新版本背书。

---

## 三、每道卡点判什么（v2）

| 卡点 | 判定内容 | 靠什么工具满足 |
|---|---|---|
| **C1** 需求确认 | `PROJECT.json.confirmed` 必须有确认人 + 时间 | `record.cjs --c1 --by 老板` |
| **C2** 规格冻结 | ①最后一份审核含 PASS ②SPEC 在审核后未改动 ③**ACCEPTANCE 已冻结且未改动** | `freeze.cjs --what spec` / `--what acceptance` |
| **C3** 视觉确认 | ①Demo 产出存在 ②SPEC 视觉规范**实质评分 ≥3/5**（视觉规范节/色值/圆角/字号/字体）③老板选择记录 | `record.cjs --c3 --pick "风格B" --by 老板` |
| **C4** 开发完成 | 必须有一份日志含 `Ran N tests` **且** `OK`；有 FAILED 的不算 | DeepSeek 自测输出落盘 |
| **C5** 独立验证 | 必须有**独立于开发方**的复跑记录 | `record.cjs --c5 --result PASS --tests 169` |
| **C6** 盲审通过 | ①VERDICT 含**显式 PASS** ②`blocker_fail: 0` ③**绑定 commit 与当前代码一致**，不一致→STALE | 审核会话给出 |
| **C7** 交付 | **C6 必须 PASS 且未 STALE**，才允许标已交付 | `release-gate.cjs --deliver` |

---

## 四、五个工具（都在 `scripts/`）

### 1. `gates.cjs` —— 卡点判定引擎

```bash
node scripts/gates.cjs          # 库，被 server.cjs 与 release-gate.cjs 调用
```
含 `codeFingerprint()`：对产品源码做 SHA256 指纹，解决无 git 项目的版本绑定。

### 2. `freeze.cjs` —— 冻结规格与验收标准（P0-4 / P0-5）

```bash
# 冻结规格（审核 PASS 后立刻做）
node scripts/freeze.cjs --project 013-x --what spec --by CHATGPT-REVIEW-02 --commit <sha>

# 冻结验收标准（开发前必须做）
node scripts/freeze.cjs --project 013-x --what acceptance --by ChatGPT --verdict PASS

# 记录代码指纹
node scripts/freeze.cjs --project 013-x --what code

# 查是否被改过
node scripts/freeze.cjs --project 013-x --status
```

**输出示例**：
```
SPEC         ✓ 未改动  冻结=933c1a8736b2 当前=933c1a8736b2  by=CHATGPT-REVIEW-02
ACCEPTANCE   ⚠ 已失效（冻结后改过）  冻结=82bd63294cce 当前=a1b2c3d4e5f6
```

**只要 SPEC 或 ACCEPTANCE 在冻结后被改过，C2 立即变 STALE，必须重新审核。**

### 3. `release-gate.cjs` —— 发布门禁（P0-6 / P0-7）

```bash
# 只检查
node scripts/release-gate.cjs --project 013-x

# 门禁通过才写「已交付」
node scripts/release-gate.cjs --project 013-x --deliver

# 强制放行（留痕，可审计）
node scripts/release-gate.cjs --project 013-x --deliver --force --reason "老板验收后同意先上线"
```

**技术强制**：7 项有任何一项不是 PASS，就**写不进** `STATE.json = 已交付`。
强制放行会写进 `architect/FORCE-LOG.jsonl`，谁放行的、放了哪几项、什么理由，全部留痕。

**这是把「不许交付」从提示词变成权限的分界线。**

### 4. `evidence-manifest.cjs` —— 证据全量清单（P0-2）

```bash
# 生成（不再「挑」证据，整个目录全量）
node scripts/evidence-manifest.cjs --project 013-x

# 审核方核对（清单数量必须等于磁盘数量）
node scripts/evidence-manifest.cjs --project 013-x --verify
```

**为什么这条重要**：

> 假设系统跑了 100 次测试，85 通过 15 失败。
> 编排方只提交通过部分 → 审核方看到通过率 100%，实际 85%。
> **即使审核方完全独立，也可能在缺少完整证据时作出错误判断。**

**做法**：`MANIFEST.json` 记录每个文件的 SHA256 + 总指纹；审核方跑 `--verify` 就能发现「清单有磁盘没有」「磁盘有清单没记」「内容被改」。

### 5. `secret-scan.cjs` —— 推送前敏感信息扫描（P0-8）

```bash
node scripts/secret-scan.cjs --dir <要推的目录>            # 报告
node scripts/secret-scan.cjs --dir <要推的目录> --strict    # 命中即阻断
```

扫 11 类：API 密钥 / GitHub Token / AWS Key / 私钥块 / JWT / 身份证 / 银行卡 / 手机号 / 带密码连接串 / password 赋值 / ChatGPT Cookie 特征。

**不打印原文**（避免扫描器把密钥打到日志里），只给脱敏片段 + 文件:行号。

### 6. `record.cjs` —— 记录人工动作（C1 / C3 / C5）

```bash
node scripts/record.cjs --project 013-x --c1 --by 老板 --note "确认需求"
node scripts/record.cjs --project 013-x --c3 --pick "风格B" --by 老板
node scripts/record.cjs --project 013-x --c5 --result PASS --tests 169 --note "3.13.17 全过"
node scripts/record.cjs --project 013-x --show
```

---

## 五、标准动作顺序（改后）

```
1  写规格
2  审核（ChatGPT·规格会话）
3  ★ 审核 PASS 后立刻冻结
      node freeze.cjs --what spec --by <审核编号>
4  写验收标准 ACCEPTANCE
5  ★ 开发开始前冻结验收标准（这是 P0-5，之前完全没做）
      node freeze.cjs --what acceptance --by ChatGPT --verdict PASS
6  做视觉 Demo → 老板挑 → 记 C3
      node record.cjs --c3 --pick "风格B" --by 老板
7  拆任务书
8  DeepSeek 开发 + 自测（日志落盘）
9  DSH 独立复跑 → 记 C5
      node record.cjs --c5 --result PASS --tests 169
10 生成证据清单（全量，不筛选）
      node evidence-manifest.cjs --project <dir>
11 盲审（ChatGPT·验收会话，看到的是 MANIFEST 全量清单）
12 整改 → 回到 11
13 ★ 只在门禁全绿时才写交付
      node release-gate.cjs --project <dir> --deliver
```

**关键变化**：
- **ACCEPTANCE 必须在开发前冻结**（原来是开发完才写，等于边开发边定标准）
- **交付状态不能手写**，只能通过门禁写
- **证据全量上，不由我挑选**

---

## 六、013 的真实现状（修完后的诚实结果）

```
✓ C1 需求确认   PASS    确认人=老板
✓ C2 规格冻结   PASS    SPEC-v0.5 / REVIEW-02 含 PASS 且未改；ACCEPTANCE 已冻结未改
✗ C3 视觉确认   PENDING  无视觉 Demo 产出（013 建在视觉规范之前）
✓ C4 开发完成   PASS    169 条测试 OK
✓ C5 独立验证   PASS    独立复跑 PASS
✗ C6 盲审通过   STALE   审核绑定 commit=5d473cf，当前 HEAD=4790328a → 结论失效
✗ C7 交付       BLOCKED  STATE 说已交付，但 C6=STALE

代码指纹 b729c6c4ab96   HEAD 4790328a
→ 不允许交付：3 项未通过
```

**两个必须正视的事实**：

1. **C6 = STALE**：审核结论写 `reviewed_commit: 5d473cf`，那是**简报仓库**的提交；013 产品仓库 HEAD 是 `4790328a`。**版本绑定从来没真正建立过。**
2. **C3 全部四个项目都是 PENDING**：视觉 Demo 这一环在 010~013 全部缺失。

**所以「4 个项目全部交付」这句话，在 v2 卡点下不成立。**

---

## 七、还没修的 P0（诚实记录）

| # | P0 问题 | 状态 |
|---|---|---|
| 1 | 卡点语义与执行逻辑不一致 | ✅ **已修**（gates.cjs v2） |
| 2 | 编排方控制审核证据链 | ⚠️ **工具已给**（evidence-manifest 全量清单），但「我是否真的全量提交」仍需审核方用 `--verify` 核对 |
| 3 | 审核结果未绑定产品代码版本 | ⚠️ **已加检测**（STALE 会报），但 013 等历史项目仍是跨仓库，需重新验收才能绑定 |
| 4 | 冻结后修改规格无重新审核机制 | ✅ **已修**（freeze.cjs + C2 的 hash 比对） |
| 5 | 验收标准未经独立冻结 | ✅ **已修**（C2 现在要求 ACCEPTANCE 冻结） |
| 6 | 状态文件与真实交付不一致 | ✅ **已修**（release-gate 技术强制：门禁不过写不进） |
| 7 | 无强制权限隔离 | ⚠️ **部分**（交付状态已强制；但 CDP 控制、文件写权限仍未隔离） |
| 8 | 公开仓库敏感数据 / CDP 安全边界 | ⚠️ **部分**（secret-scan 已给；CDP 只监听 127.0.0.1，但未做端口访问控制） |

**没修完的，不装作修完了。**

---

## 八、下一轮审核可以直接验证的命令

```bash
# 卡点判定
node scripts/release-gate.cjs --project 013-ginger-erp-lite

# 冻结状态（改没改过）
node scripts/freeze.cjs --project 013-ginger-erp-lite --status

# 证据全量核验（有没有被筛选）
node scripts/evidence-manifest.cjs --project 013-ginger-erp-lite --verify

# 敏感信息
node scripts/secret-scan.cjs --dir E:\AI研发协作中心\projects --strict
```

**任何一个命令的输出，都可以直接对照本节第六部分的表。**

---

**版本**：v1.0（2026-12-08）
**依据**：独立审核报告 `projects/ChatGPT-AUDIT-platform-01.md`
