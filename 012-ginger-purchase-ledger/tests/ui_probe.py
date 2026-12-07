"""界面真实操作取证：K01 G01 G02（计入 35 条）+ F1 F2 F3 F4 F6 与 I01~I05 的界面路径（参考项）。

原则：**真实操作控件**
- 输入：`Entry.delete/insert`（不用 StringVar.set 直接赋值）
- 点击：`Button.invoke()`，选中行用 `Treeview.event_generate("<ButtonRelease-1>")`
- 读数：`Label.cget("text")` / `Treeview.item(iid, "values")`
弹窗用记录器替换，捕获标题与正文（否则模态框会卡住脚本）。

运行：python tests/ui_probe.py   截图落在 _过程/evidence/screenshots/
"""

import csv
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from datetime import date, timedelta  # noqa: E402

from ginger_ledger import data, logic, ui  # noqa: E402

WORK = os.path.join(ROOT, "_过程", "evidence", "tmp-ui")
SHOTS = os.path.join(ROOT, "_过程", "evidence", "screenshots")
RESULTS = []

PS_SHOT = (
    "Add-Type -AssemblyName System.Drawing;"
    "Add-Type -AssemblyName System.Windows.Forms;"
    "$b=[System.Windows.Forms.Screen]::PrimaryScreen.Bounds;"
    "$bmp=New-Object System.Drawing.Bitmap $b.Width,$b.Height;"
    "$g=[System.Drawing.Graphics]::FromImage($bmp);"
    "$g.CopyFromScreen($b.X,$b.Y,0,0,$bmp.Size);"
    "$bmp.Save($env:SHOT_PATH,[System.Drawing.Imaging.ImageFormat]::Png);"
    "$g.Dispose();$bmp.Dispose();"
)

ROWS = [
    ("2026-12-01", "张三姜行", "小黄姜", "100", "3.00", "240", "第一批"),
    ("2026-12-02", "李四农贸", "大黄姜", "2.35", "3.65", "0", ""),
    ("2026-12-03", "张三姜行", "大黄姜", "50", "3.20", "10", "含运费10元"),
]


def report(code, ok, title, detail=None):
    RESULTS.append((code, ok))
    print("[%s] %s  %s" % (code, "PASS" if ok else "FAIL", title))
    for line in detail or []:
        print("          " + line)


def pump(app, rounds=3):
    for _ in range(rounds):
        app.update_idletasks()
        app.update()
        time.sleep(0.03)


def shot(app, name):
    app.lift()
    app.attributes("-topmost", True)
    pump(app, 5)
    time.sleep(0.4)
    pump(app, 2)
    os.makedirs(SHOTS, exist_ok=True)
    path = os.path.join(SHOTS, name)
    env = dict(os.environ)
    env["SHOT_PATH"] = path
    exe = shutil.which("powershell") or "powershell.exe"
    proc = subprocess.run(
        [exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", PS_SHOT],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=0x08000000,
        timeout=120,
    )
    app.attributes("-topmost", False)
    pump(app, 1)
    ok = os.path.exists(path) and os.path.getsize(path) > 0
    return (
        ok,
        "%s（%d 字节）rc=%d %s"
        % (path, os.path.getsize(path) if os.path.exists(path) else 0, proc.returncode, (proc.stderr or "").strip()[:120]),
    )


def fill(entry, text):
    entry.delete(0, "end")
    entry.insert(0, text)
    return entry.get()


def tree_rows(app):
    return [app.tree.item(iid, "values") for iid in app.tree.get_children()]


def label(app, widget):
    return widget.cget("text")


def click_row(app, iid):
    pump(app, 2)
    box = app.tree.bbox(iid)
    app.tree.event_generate(
        "<ButtonRelease-1>", x=box[0] + 20, y=box[1] + box[3] // 2
    )
    pump(app, 2)


def build_app(db_path, export_dir):
    conn = data.connect(db_path)
    service = logic.LedgerService(conn)
    app = ui.LedgerApp(service, db_path=db_path, export_dir=export_dir)
    app.geometry("1160x740+20+20")
    prompts = []

    def warn(title, message, **kwargs):
        prompts.append(("warning", title, message))

    def info(title, message, **kwargs):
        prompts.append(("info", title, message))

    answer = {"ok": False}

    def ask(title, message, **kwargs):
        prompts.append(("ask", title, message))
        return answer["ok"]

    app.warn_user = warn
    app.info_user = info
    app.ask_user = ask
    pump(app, 4)
    return app, prompts, answer


WNDENUMPROC = None


def windows_titled(fragment):
    """枚举顶层窗口，返回标题含 fragment 的 (标题, 类名, 是否可见)。"""
    global WNDENUMPROC
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found = []

    def callback(hwnd, lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            if fragment in buffer.value:
                cls = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, cls, 256)
                found.append((buffer.value, cls.value, bool(user32.IsWindowVisible(hwnd))))
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(callback), 0)
    return found


def add_row(app, row):
    buy_date, supplier, variety, weight, price, freight, note = row
    fill(app.ent_date, buy_date)
    fill(app.ent_supplier, supplier)
    fill(app.ent_variety, variety)
    fill(app.ent_weight, weight)
    fill(app.ent_price, price)
    fill(app.ent_freight, freight)
    fill(app.ent_note, note)
    app.btn_save.invoke()
    pump(app, 2)


# --------------------------------------------------------------------------
def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    os.makedirs(SHOTS, exist_ok=True)
    db = os.path.join(WORK, "ledger.db")

    print("=" * 78)
    print("界面取证（真实控件操作）  Python:", sys.version.split()[0])
    print("数据库:", db)
    print("=" * 78)

    app, prompts, answer = build_app(db, WORK)

    # ---------------- K01 窗口出现，标题含「生姜进货台账」 ----------------
    title = app.title()
    ok_shot, shot_info = shot(app, "K01-窗口.png")
    detail = [
        "app.title() = %r" % title,
        "窗口可见 = %s；几何 = %r" % (app.winfo_viewable(), app.geometry()),
        "截图: %s" % shot_info,
        "按钮清单 = %r" % ([app.btn_save.cget("text"), app.btn_query.cget("text"), app.btn_remove.cget("text"), app.btn_export.cget("text")],),
    ]
    report("K01", "生姜进货台账" in title and app.winfo_viewable() and ok_shot, "窗口出现，标题含「生姜进货台账」", detail)

    # ---------------- F1 新增（界面路径，参考项） ----------------
    detail = []
    for row in ROWS:
        add_row(app, row)
        detail.append(
            "填入 %r → 保存后状态栏=%r，表格行数=%d"
            % (row[0] + " " + row[1], label(app, app.lbl_status), len(tree_rows(app)))
        )
    rows_now = tree_rows(app)
    detail.append("表格内容（日期,供应商,品种,重量,单价,运费,总成本）=")
    for item in rows_now:
        detail.append("   %r" % (item,))
    status_ok = label(app, app.lbl_status) == "已保存"
    ok_f1 = len(rows_now) == 3 and status_ok and rows_now[0][6] == "170.00"
    report("F1", ok_f1, "【参考】界面新增 3 笔：保存后清空表单、刷新列表、状态栏「已保存」", detail)
    ok_shot, shot_info = shot(app, "F1-列表三笔.png")
    print("          截图: %s" % shot_info)

    # ---------------- F2 排序（参考项，D01/D02 在数据层已验） ----------------
    order = [item[0] for item in tree_rows(app)]
    detail = ["表格首列（日期）顺序 = %r" % (order,), "期望 ['2026-12-03','2026-12-02','2026-12-01']"]
    report("F2", order == ["2026-12-03", "2026-12-02", "2026-12-01"], "【参考】界面列表按日期倒序", detail)

    # ---------------- I01~I05 界面拦截 ----------------
    today = date.today()
    tomorrow = today + timedelta(days=1)
    cases = [
        ("I01", "weight", "0", "重量必须大于 0"),
        ("I02", "unit_price", "abc", "请输入有效数字"),
        ("I03", "buy_date", tomorrow.isoformat(), "日期不能晚于今天"),
        ("I04", "buy_date", "2026/12/06", "日期格式应为 YYYY-MM-DD"),
        ("I05", "freight", "-5", "运费不能为负数"),
    ]
    field_entry = {
        "buy_date": lambda: app.ent_date,
        "weight": lambda: app.ent_weight,
        "unit_price": lambda: app.ent_price,
        "freight": lambda: app.ent_freight,
    }
    for code, field, value, expected in cases:
        base = {
            "buy_date": "2026-12-01",
            "supplier": "测试供应商",
            "variety": "测试品种",
            "weight": "10",
            "unit_price": "2.00",
            "freight": "0",
            "note": "",
        }
        base[field] = value
        fill(app.ent_date, base["buy_date"])
        fill(app.ent_supplier, base["supplier"])
        fill(app.ent_variety, base["variety"])
        fill(app.ent_weight, base["weight"])
        fill(app.ent_price, base["unit_price"])
        fill(app.ent_freight, base["freight"])
        fill(app.ent_note, base["note"])
        before = len(tree_rows(app))
        prompts.clear()
        app.btn_save.invoke()
        pump(app, 2)
        after = len(tree_rows(app))
        status = label(app, app.lbl_status)
        captured = prompts[-1][2] if prompts else ""
        detail = [
            "把 %s 填成 %r（控件读回=%r），点「保存」" % (field, value, field_entry[field]().get()),
            "弹窗捕获 = %r" % (captured,),
            "状态栏 = %r" % status,
            "表格行数 %d → %d（必须相等）" % (before, after),
        ]
        ok = captured == expected and status == "校验失败：" + expected and before == after
        report(code, ok, "%s 界面拦截：%r → %r，不写入" % (code, value, expected), detail)
        if code == "I01":
            ok_shot, shot_info = shot(app, "I01-校验提示.png")
            print("          截图: %s" % shot_info)

    # ---------------- F3 筛选（参考项，E01~E03 在数据层已验） ----------------
    app.cb_supplier.set("张三姜行")
    app.btn_query.invoke()
    pump(app, 2)
    filtered = tree_rows(app)
    detail = [
        "下拉框供应商选中 = %r（读到 %r）" % ("张三姜行", app.cb_supplier.get()),
        "点「查询」后表格 = %r" % ([item[0] + "/" + item[1] for item in filtered],),
        "状态栏 = %r" % label(app, app.lbl_status),
    ]
    ok = len(filtered) == 2 and all(item[1] == "张三姜行" for item in filtered)
    report("F3", ok, "【参考】界面筛选：供应商下拉选中后只剩该供应商的 2 笔", detail)
    ok_shot, shot_info = shot(app, "F3-筛选结果.png")
    print("          截图: %s" % shot_info)

    # ---------------- F4 统计（参考项，F01/F02 在业务层已验） ----------------
    stats = {
        "笔数": label(app, app.lbl_count),
        "总重量": label(app, app.lbl_weight),
        "总成本": label(app, app.lbl_cost),
        "平均每斤": label(app, app.lbl_avg),
    }
    detail = [
        "筛选后四个统计标签 = %r" % (stats,),
        "手算：2 笔，150 斤，170.00+540.00=710.00 元，710÷150=4.7333→4.73",
        "全表应有 3 笔（证明统计跟筛选走）：先清条件再看",
    ]
    app.btn_clear.invoke()
    pump(app, 2)
    all_stats = {
        "笔数": label(app, app.lbl_count),
        "总重量": label(app, app.lbl_weight),
        "总成本": label(app, app.lbl_cost),
        "平均每斤": label(app, app.lbl_avg),
    }
    detail.append("清空条件后四个统计标签 = %r" % (all_stats,))
    detail.append("清空后表格行数 = %d" % len(tree_rows(app)))
    ok = (
        stats["笔数"] == "笔数：2"
        and stats["总重量"] == "总重量：150 斤"
        and stats["总成本"] == "总成本：710.00 元"
        and stats["平均每斤"] == "平均每斤：4.73"
        and all_stats["笔数"] == "笔数：3"
        and all_stats["总成本"] == "总成本：718.58 元"
    )
    report("F4", ok, "【参考】界面统计：筛选后只算 2 笔，清空条件回到 3 笔", detail)

    # ---------------- F6 导出当前筛选结果（参考项，H01~H06 在业务层已验） ----------------
    app.cb_supplier.set("李四农贸")
    app.btn_query.invoke()
    pump(app, 2)
    app.btn_export.invoke()
    pump(app, 2)
    status = label(app, app.lbl_status)
    path = app.last_csv
    detail = [
        "筛选后点「导出 CSV」，状态栏 = %r" % status,
        "导出路径 = %r" % path,
        "文件存在 = %s" % os.path.exists(path),
    ]
    ok = os.path.exists(path) and status.startswith("已导出（1 笔）")
    if ok:
        blob = open(path, "rb").read()
        text = blob.decode("utf-8-sig")
        parsed = list(csv.reader(text.split("\r\n")[:-1]))
        detail += [
            "文件头 3 字节 = %s" % blob[:3].hex(" ").upper(),
            "CSV 内容 = %r" % (parsed,),
            "数据行数 = %d（必须只导筛选结果 1 笔）" % (len(parsed) - 1),
        ]
        ok = ok and len(parsed) == 2 and parsed[1][1] == "李四农贸"
    app.btn_clear.invoke()
    pump(app, 2)
    report("F6", ok, "【参考】界面导出只导当前筛选结果，状态栏显示完整路径", detail)

    # ---------------- G01 删除确认框显示日期+供应商 ----------------
    target = app.tree.get_children()[0]
    click_row(app, target)
    chosen = app.chosen_row() or {}
    ok_shot, shot_info = shot(app, "G01-选中待删.png")
    prompts.clear()
    answer["ok"] = False
    app.btn_remove.invoke()
    pump(app, 2)
    ask_prompt = [item for item in prompts if item[0] == "ask"]
    message = ask_prompt[-1][2] if ask_prompt else ""
    detail = [
        "点击表格第一行（iid=%r），读到 = %r" % (target, (chosen.get("buy_date"), chosen.get("supplier"))),
        "选中行高亮截图: %s" % shot_info,
        "弹窗调用 = %r" % (ask_prompt[-1][:2] if ask_prompt else None,),
        "弹窗正文 = %r" % (message,),
        "正文含日期 %r = %s；含供应商 %r = %s"
        % (
            chosen.get("buy_date"),
            chosen.get("buy_date", "?") in message,
            chosen.get("supplier"),
            chosen.get("supplier", "?") in message,
        ),
        "取消后状态栏 = %r" % label(app, app.lbl_status),
    ]
    ok = (
        bool(ask_prompt)
        and ask_prompt[-1][0] == "ask"
        and chosen.get("buy_date", "?") in message
        and chosen.get("supplier", "?") in message
    )
    report("G01", ok, "选中一行点删除 → 弹确认框，正文显示该笔日期+供应商", detail)

    # ---------------- G02 点取消 → 没删 ----------------
    rows_after_cancel = tree_rows(app)
    detail = [
        "确认框返回 False（点「取消」）",
        "删除前表格行数 = 3；取消后 = %d" % len(rows_after_cancel),
        "取消后表格内容 = %r" % ([item[0] + "/" + item[1] for item in rows_after_cancel],),
        "状态栏 = %r" % label(app, app.lbl_status),
        "数据库记录数 = %d" % app.service.count(),
    ]
    ok = len(rows_after_cancel) == 3 and app.service.count() == 3 and label(app, app.lbl_status) == "已取消删除"
    report("G02", ok, "确认框点「取消」→ 记录没被删，列表不变", detail)

    # 真正删一笔，验证确认后确实删
    answer["ok"] = True
    app.btn_remove.invoke()
    pump(app, 2)
    after_delete = tree_rows(app)
    detail = [
        "确认框返回 True（点「确定」）",
        "删除后表格行数 = %d，内容 = %r" % (len(after_delete), [item[0] + "/" + item[1] for item in after_delete]),
        "状态栏 = %r；数据库记录数 = %d" % (label(app, app.lbl_status), app.service.count()),
    ]
    print("          [补充] 确认后删除：%s" % detail)
    ok_shot, shot_info = shot(app, "G03-删除后.png")
    print("          截图: %s" % shot_info)

    # ---------------- A01 界面路径：关窗重开数据还在（参考项） ----------------
    app.service.close()
    app.destroy()
    app2, prompts2, answer2 = build_app(db, WORK)
    rows2 = tree_rows(app2)
    detail = [
        "关闭窗口 → 重新 data.connect 同一库 → 新开窗口",
        "重开前表格内容（删剩 2 笔）= 已记录，重开后表格行数 = %d" % len(rows2),
        "重开后表格内容 = %r" % ([item[0] + "/" + item[1] + "/" + item[3] + "/" + item[6] for item in rows2],),
        "统计标签 = %r" % ([label(app2, app2.lbl_count), label(app2, app2.lbl_cost)],),
    ]
    ok_shot, shot_info = shot(app2, "A01-重开后.png")
    detail.append("截图: %s" % shot_info)
    ok = len(rows2) == 2 and rows2[0][0] == "2026-12-02" and rows2[0][6] == "8.58" and ok_shot
    report("A01-UI", ok, "【参考】界面新增 → 关窗 → 重开 → 数值完全一致", detail)

    app2.service.close()
    app2.destroy()

    # ---------------- K01-BAT 双击 .bat 起窗口（参考项） ----------------
    bat = os.path.join(ROOT, "启动-进货台账.bat")
    bat_db = os.path.join(WORK, "bat.db")
    default_db = os.path.join(ROOT, "ginger_ledger", "ginger_ledger.db")
    default_before = os.path.exists(default_db)
    env = dict(os.environ)
    env["GINGER_DB"] = bat_db
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.Popen(
        ["cmd", "/c", bat],
        cwd=ROOT,
        env=env,
        creationflags=0x08000000 | 0x00000200,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    found = []
    deadline = time.time() + 30
    while time.time() < deadline:
        found = windows_titled("生姜进货台账")
        if found:
            break
        time.sleep(0.5)
    time.sleep(0.5)
    kill = subprocess.run(
        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=0x08000000,
    )
    time.sleep(1.0)
    after_kill = windows_titled("生姜进货台账")
    detail = [
        "命令: cmd /c %r（cwd=%s，GINGER_DB=%s）" % (os.path.basename(bat), ROOT, bat_db),
        "EnumWindows 找到的窗口 = %r（标题, 类名, 可见）" % (found,),
        "启动后指定库已建 = %s" % os.path.exists(bat_db),
        "程序目录默认库被生成 = %s（必须 False；启动前存在=%s）" % (os.path.exists(default_db), default_before),
        "taskkill 返回码 = %d（0 = 成功清理）" % kill.returncode,
        "清理后残留窗口 = %r" % (after_kill,),
    ]
    ok = (
        bool(found)
        and "生姜进货台账" in found[0][0]
        and found[0][1] == "TkTopLevel"
        and found[0][2]
        and os.path.exists(bat_db)
        and os.path.exists(default_db) == default_before
        and not after_kill
    )
    report("K01-BAT", ok, "【参考】双击 .bat 真的起窗口（EnumWindows 取证），标题含「生姜进货台账」", detail)

    print("-" * 78)
    failed = [code for code, ok in RESULTS if not ok]
    print("本脚本执行 %d 项：PASS %d / FAIL %d" % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    print("含参考项（F1/F2/F3/F4/F6/A01-UI），其中计入 35 条的是 K01 / G01 / G02 / I01~I05")
    if failed:
        print("失败项: %r" % (failed,))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
