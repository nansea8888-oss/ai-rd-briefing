# P2｜今日工作台（桌面端）+ 任务详情

- [TASK-P2.md](TASK-P2.md)：P2 任务书
- [ACCEPTANCE-SUBMISSION.md](ACCEPTANCE-SUBMISSION.md)：**待审**（22 项实测 + 2 个缺陷 + 取证脚本自身问题）
- [CHANGE-REQUEST-001.md](CHANGE-REQUEST-001.md)：变更申请（取消手机端，仅电脑端）

## 证据

| 编号 | 文件 | 说明 |
|---|---|---|
| P2-E01 | evidence/P2-E01-阶段验收-22项.txt | 无头 Chrome + CDP 真实鼠标事件的 22 条断言，exit 0 |
| P2-E02 | evidence/P2-E02-桌面截图.png | 1440×900 真实渲染 |
| P2-E03 | evidence/P2-E03-种子复核-51项.txt | 种子一致性（公众号补齐后）51/51 |
| P2-E04 | evidence/P2-E04-缺陷D2-公众号内容缺口.md | C04 无数据可验，已补内容 |
| P2-E05 | evidence/P2-E05-缺陷D3-字段取值不一致.md | app.js 取值键与数据模型不一致，已修 |

> 证据脱敏（绝对路径/主机名/局域网 IP/用户名 → 占位符），命令与断言原文未改。