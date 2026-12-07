# 013 第 2 轮整改说明（R07 / R08）

> 复审对象：F15a、F15b、F16（上一轮仅剩 3 条 BLOCKER）
> 远端 HEAD：`245c82a`
> 证据目录：`evidence/fix2/`（27 个文件，含 14 个 .log）

---

## R07 / F16：报表重载异常传播（实现缺陷）

### 改了什么

| 文件 | 改动 |
|---|---|
| `ginger_erp/report/view.py` | `refresh(raise_on_error=False)` —— 失败时先清空 `table` + `export_header` + `export_rows`，然后：`raise_on_error=True` 就继续抛，`False` 只设友好提示 |
| `ginger_erp/ui/app.py` | `refresh_all(raise_report_errors=False)` 透传给报表；**`_force_reload()` 用 `True`**；**`after_restore()` 正常恢复用 `True`**；二次失败 → `enter_read_only()` + 清空全部标签页 + `showerror('请重启程序', ...)` |
| `tests/test_ui.py` | **故障注入改到真实 `ginger_erp.report.service.monthly_summary` 内部**（不再替换 `refresh_all`/`_force_reload`）；删除旧的「替换 refresh_all」用例；新增 6 条（两条失败路径 + 普通切换 + refresh 契约） |

### 实测两条路径（`detail-R07-F16-exception-propagation.log`，6 条全 ok）

```
F16① 首次报表加载失败 → 强制重载成功
     monthly_summary 调用 = 2 次
     失败瞬间：报表行数 = 0，导出缓存 = []
     重载后：报表 = 300.00
     ✓ PASS

F16② 首次和第二次报表加载均失败 → 只读保护
     monthly_summary 调用 = 2 次
     失败瞬间：[(0, [], []), (0, [], [])]  ← 两次都清空了
     最终：行数 = 0，导出 = ([], [])
     只读 = True
     提示 = '界面重新加载失败：注入：报表加载失败 #2\n请重启程序'
     ✓ PASS

F16③ 普通标签页切换失败（不应升级为故障）
     提示 = '报表重新加载失败，请重新生成：…'
     行数 = 0，导出 = ([], [])
     只读 = False
     ✓ PASS（符合「普通切换保留友好提示」要求）
```

**关键**：失败瞬间就断言「旧报表行数与导出缓存为 0」，不是等重载后才检查。

---

## R08 / F15a / F15b：原始证据补齐

### 根因（DeepSeek 自查发现）

**`.gitignore` 里有 `*.log`，导致所有 detail 日志从未进过仓库。** 上一轮 README 里列的文件名指向了不存在的文件。

**已修**：`.gitignore` 加 `!evidence/fix2/*.log`。

### 已上传的日志（14 个 .log，全部在 `evidence/fix2/`）

| 文件 | 大小 | 内容 |
|---|---|---|
| `detail-R02-R03-F-safety.log` | 5947 字节 | **F15a/F15b 完整 SHA256 + 断言** |
| `detail-R04-native-dialogs.log` | 3547 字节 | 5 个原生确认框 |
| `detail-R05-G-perf.log` | 2602 字节 | G01~G07 五次原始 + 中位数 |
| `detail-R06-A01-A02-restart.log` | 955 字节 | 两进程完整重启 |
| `detail-R06-D06-D07-F16-ui-probe.log` | 2653 字节 | 颜色值 + 像素计数 |
| `detail-R06-H06-H07-dpi.log` | 244 字节 | DPI 截图信息 |
| `detail-R06-J-validation.log` | 6059 字节 | J01~J21 真实控件 |
| `detail-R06-K-constraints.log` | 2106 字节 | K01~K05 |
| `detail-R07-F16-exception-propagation.log` | 2860 字节 | **F16 三条路径** |
| `unittest-full-py39.log` | 29686 字节 | Python 3.9.13，169 条 |
| `unittest-full-py310.log` | 29696 字节 | Python 3.10.11，169 条 |
| `unittest-full-py311.log` | 34483 字节 | Python 3.11.9，169 条 |
| `unittest-full-py312.log` | 34477 字节 | Python 3.12.10，169 条 |
| `unittest-full-py313.log` | 34764 字节 | Python 3.13.17，169 条 |

### F15a / F15b 完整哈希（64 位，从 `detail-R02-R03-F-safety.log` 原文摘录）

```
F15a 主库 SHA256（恢复前） = 07453c4f29c4776aaa00525e586e8fc819d40d7796916e71548429bfdcf7d737
F15a 主库 SHA256（失败后） = 07453c4f29c4776aaa00525e586e8fc819d40d7796916e71548429bfdcf7d737
     → 前后完全相同（主库未被改动）
     用户历史文件存在 = True

F15b 主库 SHA256（恢复前） = d7e7bfe3d968b1cf474ac3aae6dc8d5688a1adfd75741a66fd45a322b135b747
F15b 主库 SHA256（失败后） = d7e7bfe3d968b1cf474ac3aae6dc8d5688a1adfd75741a66fd45a322b135b747
     → 前后完全相同
     本次无效 preRestore 存在 = False（断言：已按 SPEC §9.2.3 删除）
     用户历史文件存在 = True（断言：不得删除用户文件）
```

---

## 回归结果

**五个 Python 版本，各 169 条全 OK**（原 168 + 新增 1 条）

| 版本 | 结果 | 耗时 |
|---|---|---|
| 3.9.13 | Ran 169 tests, **OK** | 53.7s |
| 3.10.11 | Ran 169 tests, **OK** | 47.9s |
| 3.11.9 | Ran 169 tests, **OK** | 53.5s |
| 3.12.10 | Ran 169 tests, **OK** | 49.3s |
| 3.13.17 | Ran 169 tests, **OK** | 49.6s |

**DSH 独立复跑**：Python 3.13.17，`Ran 169 tests in 49.5s, OK, exit=0`

---

## 必须如实说明的一点（DeepSeek 主动报告）

核对时发现**第 1 轮遗留**：`evidence/fix1/SHA256SUMS.txt` 里 B05/C07/F05 三条与 fix1 已发布的 R04 PNG 不一致（清单 00:55:05 生成，PNG 00:55:33–39 重拍）。

- 本轮**没改 fix1 已发布内容**（不扩大范围）
- 本地被测试误覆盖的 5 张图已按远端已发布字节恢复并逐字节核对
- 此事已写进 `evidence/fix2/README.md` 第六节，**是否处理由验收方定**

---

## 变更文件清单

```
ginger_erp/report/view.py          refresh(raise_on_error=False)
ginger_erp/ui/app.py               refresh_all(raise_report_errors) / _force_reload / after_restore
tests/test_ui.py                   F16 故障注入改真实函数 + 6 条新用例
tests/test_safety.py               F15a/F15b 打印完整 SHA256 + 断言
tests/test_native_dialogs.py       截图输出改到 fix2
tests/ui_evidence_probe.py         同上
.gitignore                         !evidence/fix2/*.log
```
