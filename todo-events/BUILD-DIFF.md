# 提交差异独立核验记录（BUILD-DIFF）

> 生成时间：2026-12-08T16:28:40.466Z
> 生成脚本：`scripts/build-diff.cjs`
> 用途：源码仓库是私有的，GitHub compare 接口对外返回 404。本文件把比较命令的**原始输出**导出到公开仓库，供审阅方直接核对「HEAD_A → HEAD_B 之间代码零改动」。

## 1. 两个提交

| 项 | 值 |
|---|---|
| HEAD_A（代码提交） | `52776ce53751e4c96c215af95c3ab4b95c2a110d` |
| HEAD_B（文档/证据提交） | `79aa7b008846f1297f6f570e6d4ee7606e92c654` |

## 2. 命令与原始输出

### 2.1 代码目录比较（排除 docs 与 artifacts）

```
$ git diff --stat 52776ce53751e4c96c215af95c3ab4b95c2a110d 79aa7b008846f1297f6f570e6d4ee7606e92c654 -- . ":(exclude)docs" ":(exclude)artifacts"
(空输出 —— 代码零改动)
```

### 2.2 差异文件全清单

```
$ git diff --name-status 52776ce53751e4c96c215af95c3ab4b95c2a110d 79aa7b008846f1297f6f570e6d4ee7606e92c654
M	docs/CURRENT-EVIDENCE.md
M	docs/EVIDENCE-MAP.md
```

### 2.3 两次提交的完整元数据

```
$ git log --format=fuller -2 79aa7b008846f1297f6f570e6d4ee7606e92c654
commit 79aa7b008846f1297f6f570e6d4ee7606e92c654
Author:     DSH <dsh@local>
AuthorDate: Wed Dec 9 00:28:40 2026 +0800
Commit:     DSH <dsh@local>
CommitDate: Wed Dec 9 00:28:40 2026 +0800

    docs: 证据包 104 条（含日报/周报完整原始输出）

commit 52776ce53751e4c96c215af95c3ab4b95c2a110d
Author:     DSH <dsh@local>
AuthorDate: Wed Dec 9 00:28:39 2026 +0800
Commit:     DSH <dsh@local>
CommitDate: Wed Dec 9 00:28:39 2026 +0800

    test: 日报/周报断言改为轮询+严格校验（周报必须含7天跨度与统计）；新增 build-diff.cjs 导出提交差异
```

## 3. 结论

- `git diff --stat` 在排除 `docs/` 与 `artifacts/` 后**输出为空字符串**，即两个提交之间没有任何代码改动。
- 2.2 的全清单里只应出现 `docs/` 与 `artifacts/` 下的文件。
- 因此 HEAD_A 对应的源码状态，就是本证据包所测试的构建状态。

## 4. 复现方式（在源码仓库内）

```
cd F:\代办事件\dsh-v01
git rev-parse 52776ce53751e4c96c215af95c3ab4b95c2a110d 79aa7b008846f1297f6f570e6d4ee7606e92c654
git diff --stat 52776ce53751e4c96c215af95c3ab4b95c2a110d 79aa7b008846f1297f6f570e6d4ee7606e92c654 -- . ":(exclude)docs" ":(exclude)artifacts"
git diff --name-status 52776ce53751e4c96c215af95c3ab4b95c2a110d 79aa7b008846f1297f6f570e6d4ee7606e92c654
```
