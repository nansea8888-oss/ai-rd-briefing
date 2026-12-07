# T-01 自测记录（19 条 · 实际输出）

- 项目：011-unit-price-convert
- 规格基线：`_过程/spec/SPEC-v0.2.md`
- 验收标准：`_过程/spec/ACCEPTANCE.md`（19 条，15 BLOCKER）
- 自测时间：2026-12-07
- 环境：Windows 11 / Python 3.13.17（主）＋ Python 3.10（兼容性复跑）
- 提交物：`unit_convert.py` / `tests/test_convert.py` / `tests/ui_probe.py` /
  `tests/check_constraints.py` / `README.md` / `启动-斤公斤换算.bat`
- **本记录只给证据，不给验收结论；PASS/FAIL 由 ChatGPT 独立会话判定。**

---

## 一、自动化测试（26 条用例，覆盖 A/B/C/D/E + 源码守卫）

```
> python -m unittest discover -s tests -v
...
Ran 26 tests in 0.424s
OK
```

Python 3.10 复跑：

```
> E:\AI模型\runtime\python310\python.exe -m unittest discover -s tests
Ran 26 tests in 0.521s
OK
```

---

## 二、19 条自测逐条结果

| # | 输入 / 操作 | 实际输出 | 证据 |
|---|---|---|---|
| A01 | `8` + 元/公斤 | 元/斤 **4.00** ｜ 元/公斤 **8.00** | `screenshots/A01-8-per-kg.png`；用例 `test_A01_8_yuan_per_kg` |
| A02 | `4` + 元/斤 | 元/斤 **4.00** ｜ 元/公斤 **8.00** | `screenshots/A02-4-per-jin.png`；`test_A02_4_yuan_per_jin` |
| A03 | `2.35` + 元/斤 | 元/斤 **2.35** ｜ 元/公斤 **4.70** | `screenshots/A03-2.35-per-jin.png`；`test_A03_2_35_yuan_per_jin` |
| A04 | `3.65` + 元/公斤 | 元/斤 **1.83** ｜ 元/公斤 **3.65** | `screenshots/A04-B01-3.65-per-kg.png`；`test_A04_3_65_yuan_per_kg` |
| B01 | `3.65` 元/公斤 | 精确中间值 `1.825` → 显示 **1.83**；内置 `round(1.825,2)=1.82`（本实现不用它） | `test_B01_half_up_not_bankers` |
| B02 | `1.005` 元/公斤 | 精确中间值 `0.5025` → 显示 **0.50**（不是 0.51/0.500） | `screenshots/B02-1.005-per-kg.png`；`test_B02_1_005_per_kg` |
| C01 | 空 / 全空格 | `InputError: 请输入价格`，两行结果 `—` | `screenshots/C01-empty.png`、`D03-cleared.png` |
| C02 | `abc` / `1.2.3` | `InputError: 请输入有效数字`，结果 `—` | `screenshots/C02-abc.png` |
| C03 | `0` / `-5` | `InputError: 价格必须大于 0`，结果 `—` | `screenshots/C03a-zero.png`、`C03b-negative.png` |
| C04 | `nan` / `inf` / `-inf` | `InputError: 请输入有效数字`，界面**不出现** nan/inf | `screenshots/C04a-nan.png`、`C04b-inf.png`、`C04c-minus-inf.png` |
| C05 | `2000000` | `InputError: 价格过大（上限 100 万）`，结果 `—` | `screenshots/C05-too-large.png` |
| D01 | 输入框里改数字（未点任何按钮） | 立即重算：`1.005` 退格成 `1.00` → 元/斤 0.50、元/公斤 **1.00**；再补 `5` → 1.01 | `screenshots/D01-edit-recalc-backspace.png`、`D01b-edit-recalc-retype.png` |
| D02 | 只切单位单选（价格 `8` 不变） | 元/公斤 → 元/斤：4.00/8.00 → **8.00/16.00**；高亮随之切换 | `screenshots/D02-switch-back-to-jin.png` |
| D03 | 先算出结果再清空输入框 | 两行变 `—`，提示 `请输入价格`，旧数字不保留 | `screenshots/D03-cleared.png` |
| E01 | `os.startfile(启动-斤公斤换算.bat)`（等价双击） | 窗口出现，标题 `斤 ↔ 公斤 价格换算`（含「斤」「公斤」=True,True） | `screenshots/E01-launch.png`；`ui-probe.log` |
| E02 | 当前单位高亮 | 当前那行 **加粗 + #0B3D91 深色**，另一行灰色常规 | A01/A02/D02 三图对比；`test_E02_highlight_follows_unit` |
| F01 | 启动程序算 5 次后比对目录 | 程序目录 7→7 个文件（新增：无）；`%TEMP%` 755→755 项（新增：无） | `check_constraints.py` 输出 |
| F02 | 源码扫描 + socket 封死运行 | 去掉注释/字符串后无 socket/urllib/http/requests；socket 换成抛异常桩后仍算出 `1.83 / 0.50 / 8.00` | `check_constraints.py` 输出 |
| G01 | README | 第 11 行「本程序需要 Python 3.9+」，并写明不需要 pip 安装 | `README.md` L11/L67/L84 |

### F01 / F02 原始输出

```
== F01 零数据落盘 ==
  root files before: 7, temp entries before: 755
  ui_probe --calc-only exit=0
PASS F01 程序目录无新增文件: 新增=无 (前后 7 -> 7 个文件)
PASS F01 临时目录无新增文件: 新增=无 (前后 755 -> 755 项)

== F02 零网络 ==
PASS F02 源码无网络 import: 命中=无
    3.65元/公斤 -> ('1.83', '3.65')
    8元/斤      -> ('8.00', '16.00')
    import 程序后新加载的网络模块: []
PASS F02 导入程序不拉起网络模块: 子进程 exit=0
    3.65元/公斤 -> ('1.83', '3.65')
    1.005元/公斤 -> ('0.50', '1.01')
    8元/斤      -> ('8.00', '16.00')
    abc        -> InputError: 请输入有效数字
    tkinter已导入: True
    OK
PASS F02 socket 封死后仍能换算/校验: 子进程 exit=0

合计 5 项，FAIL 0 项
```

---

## 三、UI 取证方式（不是调函数）

`tests/ui_probe.py` 的每一步都是**对真实窗口的真实操作**：

1. `os.startfile('启动-斤公斤换算.bat')` —— 与双击 .bat 走同一条 ShellExecute 路径；
2. `SendInput` 发 **带扫描码的键盘事件**：数字/字母是 `KEYEVENTF_UNICODE` 逐字符输入，
   `TAB` / `Shift+TAB` 切控件焦点，`SPACE` 选中单选按钮，`BackSpace` 清空输入框；
3. 每次操作前检查 `GetForegroundWindow()`，被抢焦点就重新前置（日志里 `re-activate #n`）；
4. `PrintWindow(PW_RENDERFULLCONTENT)` 直接取窗口自身位图（不会被别的窗口遮挡），
   落 `_过程/evidence/screenshots/*.png`；
5. 结束 `WM_CLOSE` 关窗。

原始日志：`_过程/evidence/ui-probe.log`

## 四、截图清单（19 张）

```
E01-launch.png              C01-empty.png             C02-abc.png
C03a-zero.png               C03b-negative.png         C04a-nan.png
C04b-inf.png                C04c-minus-inf.png        C05-too-large.png
A01-pre-8-jin.png           A01-8-per-kg.png          D02-switch-back-to-jin.png
A02-4-per-jin.png           A03-2.35-per-jin.png      A04-B01-3.65-per-kg.png
B02-1.005-per-kg.png        D01-edit-recalc-backspace.png
D01b-edit-recalc-retype.png D03-cleared.png
```
