#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-01 自测脚本：逐条跑 ACCEPTANCE 的 17 条，打印**实际输出**。

运行：
    python _过程/evidence/selftest_t01.py

说明：
- 全程 socket 被替换成会抛异常的假实现（E02 零网络的真实验证），程序照常算完。
- 只调用 ginger_calc 的公开接口，不复制公式，避免"自测套自测"。
"""

import socket
import sys
import tempfile
import traceback
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


# ---------------------------------------------------------------- E02：先把网络焊死
def kill_network():
    def guard(*_args, **_kwargs):
        raise RuntimeError("检测到网络调用")

    socket.socket = guard
    socket.create_connection = guard
    socket.socketpair = guard


kill_network()

import ginger_calc as gc  # noqa: E402  （网络已在导入前禁用）

RESULTS = []


def record(item, scenario, actual, ok):
    RESULTS.append((item, scenario, actual, ok))
    print(f"{item} | {scenario}")
    print(f"     实际：{actual}")
    print(f"     判定：{'PASS' if ok else 'FAIL'}")
    print()


def show(result):
    """把一次计算的界面显示值拼成一行。"""
    return " ／ ".join(f"{label}={text}" for _key, label, text in result.display())


def call(**inputs):
    return gc.compute(**inputs)


def expect_error(**inputs):
    """跑一条应报错的输入，返回 (提示语, 是否抛错)。"""
    try:
        call(**inputs)
    except gc.InputError as exc:
        return str(exc), True
    return "（没有报错，居然算出结果了）", False


A01 = dict(qty="1000", price="3", loss_rate="5", freight="240",
           other_cost="0", margin_rate="20", market_price="")


def main():
    print("=" * 78)
    print("生姜价格计算器 · T-01 自测（对照 ACCEPTANCE.md 17 条）")
    print("=" * 78)
    print()

    # ---------- A01
    r = call(**A01)
    actual = show(r)
    ok = (r.sellable == Decimal("950") and r.total_cost == Decimal("3240")
          and gc.fmt_money(r.unit_cost) == "3.41" and gc.fmt_money(r.target_price) == "4.09"
          and gc.fmt_money(r.expected_profit) == "648.00")
    record("A01", "进货1000斤×3元，损5%，运240，利20%", actual, ok)
    print(f"     未舍入原值：可卖={r.sellable} 总成本={r.total_cost}")
    print(f"                单位成本={r.unit_cost} 目标售价={r.target_price}")
    print()

    # ---------- A02
    r = call(qty="100", price="5", loss_rate="0", freight="0",
             other_cost="0", margin_rate="20", market_price="")
    text = show(r)
    ok = (text.count("实际可卖=100.00 斤") == 1 and "单位成本=5.00 元/斤" in text
          and "目标售价=6.00 元/斤（赚 20%）" in text and "预计毛利=100.00 元" in text)
    record("A02", "进货100斤×5元，损0%，无费用，利20%", text, ok)

    # ---------- A03
    r = call(qty="100", price="4", loss_rate="50", freight="0",
             other_cost="0", margin_rate="0", market_price="")
    text = show(r)
    ok = ("实际可卖=50.00 斤" in text and "总成本=400.00 元" in text
          and "单位成本=8.00 元/斤" in text)
    record("A03", "进货100斤×4元，损50%，利0%", text, ok)

    # ---------- A04
    r04 = call(**dict(A01, market_price="5"))
    text = show(r04)
    ok = ("每斤利润=1.59 元" in text and "总利润=1,510.00 元" in text
          and "实际利润率=46.6%（成本利润率）" in text)
    record("A04", "A01 + 市场售价5.00", text, ok)

    # ---------- A05
    r05 = call(**dict(A01, market_price="3"))
    text = show(r05)
    ok = ("每斤利润=-0.41 元" in text and "总利润=-390.00 元" in text
          and "实际利润率=-12.0%（成本利润率）" in text)
    record("A05", "A01 + 市场售价3.00（亏损）",
           text + f" ／ is_loss={r05.is_loss}（界面→三项红色 #{gc.LOSS_COLOR[1:]}）", ok)

    # ---------- B01
    r = call(**A01)
    exact = r.expected_profit
    wrong = (gc.round2(r.target_price) - gc.round2(r.unit_cost)) * r.sellable
    ok = (gc.fmt_money(exact) == "648.00" and gc.fmt_money(exact) != "646.00")
    record("B01", "A01 看预计毛利，验证没有提前舍入",
           f"预计毛利精确值={exact} → 显示 {gc.fmt_money(exact)}；"
           f"若先舍入单价再算会得 {gc.fmt_money(wrong)}（错误值，本程序未采用）", ok)

    # ---------- B02
    r = call(**A01)
    ok = (r.expected_profit == r.total_cost * Decimal("0.20") == Decimal("648"))
    record("B02", "A01 目标利润率口径：总成本3240×20%",
           f"总成本 {r.total_cost} × 20% = {r.expected_profit}；"
           f"（若按销售额口径会得 4750×20% = {r04.market_price * r04.sellable * Decimal('0.2')}）", ok)

    # ---------- B03
    r = call(**dict(A01, market_price="5"))
    revenue = r.market_price * r.sellable
    ok = (gc.fmt_rate(r.margin) == "46.6"
          and gc.fmt_rate(r.margin) != gc.fmt_rate(r.total_profit / revenue * gc.HUNDRED))
    record("B03", "A04 实际利润率口径：1510÷3240",
           f"总利润 {r.total_profit} ÷ 总成本 {r.total_cost} × 100 = {r.margin} → 显示 {gc.fmt_rate(r.margin)}%；"
           f"（销售毛利率口径 1510÷{revenue} = {gc.fmt_rate(r.total_profit / revenue * gc.HUNDRED)}%，未采用）", ok)

    # ---------- C01
    msg, raised = expect_error(qty="0", price="3", loss_rate="5", freight="240",
                              other_cost="0", margin_rate="20", market_price="")
    record("C01", "进货量=0",
           f"提示「{msg}」，未计算（抛 InputError: {raised}）", raised and msg == gc.MSG_QTY)

    # ---------- C02
    msg, raised = expect_error(qty="1000", price="3", loss_rate="100", freight="240",
                               other_cost="0", margin_rate="20", market_price="")
    record("C02", "损耗率=100%",
           f"提示「{msg}」，未计算（抛 InputError: {raised}）", raised and msg == gc.MSG_LOSS_FULL)

    # ---------- C03
    msg, raised = expect_error(qty="1000", price="-3", loss_rate="5", freight="240",
                               other_cost="0", margin_rate="20", market_price="")
    record("C03", "进货单价=-3",
           f"提示「{msg}」，未计算（抛 InputError: {raised}）", raised and msg == gc.MSG_PRICE)

    # ---------- C04
    msgs = []
    ok = True
    for bad in ("", "   ", "abc", "1.2.3", "nan", "inf"):
        msg, raised = expect_error(qty=bad, price="3", loss_rate="5", freight="0",
                                   other_cost="0", margin_rate="20", market_price="")
        msgs.append(f"进货量='{bad}'→「{msg}」")
        ok = ok and raised and msg == gc.MSG_INVALID
    record("C04", "空值 / 非数字", "；".join(msgs) + "（均未计算、未崩溃）", ok)

    # ---------- C05
    r = call(qty="100", price="0", loss_rate="0", freight="0",
             other_cost="0", margin_rate="20", market_price="5")
    text = show(r)
    joined = " ".join(t for _k, _l, t in r.display())
    ok = ("实际可卖=100.00 斤" in text and "总利润=500.00 元" in text
          and "每斤利润=5.00 元" in text
          and "实际利润率=无法计算（总成本为 0）" in text
          and not any(bad in joined for bad in ("Infinity", "NaN", "∞", "inf")))
    record("C05", "100斤／单价0／损0／运0／其他0／售价5（总成本=0）", text, ok)

    # ---------- D01
    detail, ok = gui_probe()
    record("D01", "双击能跑：真实创建 tkinter 窗口", detail, ok)

    # ---------- D02
    detail, ok = gui_recalc()
    record("D02", "改输入重算：A01 → 售价5 → 售价3 → 进货量0", detail, ok)

    # ---------- E01
    detail, ok = no_data_files()
    record("E01", "零数据落盘：连算 3 次后比对目录", detail, ok)

    # ---------- E02
    detail, ok = network_probe()
    record("E02", "零网络：socket 全程停用", detail, ok)

    # ---------- 汇总
    print("=" * 78)
    passed = sum(1 for _i, _s, _a, ok in RESULTS if ok)
    print(f"汇总：{passed}/{len(RESULTS)} PASS")
    for item, _scenario, _actual, ok in RESULTS:
        print(f"  {item}: {'PASS' if ok else 'FAIL'}")
    print("=" * 78)
    return 0 if passed == len(RESULTS) else 1


# ---------------------------------------------------------------- D01 / D02
def gui_probe():
    if gc.tk is None:
        return "本机没有 tkinter", False
    try:
        root = gc.tk.Tk()
    except gc.tk.TclError as exc:
        return f"无法创建窗口：{exc}", False
    try:
        app = gc.GingerApp(root)
        root.update()                      # 真正画出来
        children = root.winfo_children()
        detail = (f"窗口标题='{root.title()}' 尺寸={root.winfo_width()}x{root.winfo_height()} "
                  f"已显示={bool(root.winfo_ismapped())} 顶层控件数={len(children)} "
                  f"输入框数={len(app.vars)} 结果行数={len(app.values)} "
                  f"默认值：损耗率={app.vars['loss_rate'].get()}% 利润率={app.vars['margin_rate'].get()}%")
        ok = (bool(root.winfo_ismapped()) and root.title() == "生姜价格计算器"
              and len(app.vars) == 7)
        return detail, ok
    finally:
        root.destroy()


def gui_recalc():
    if gc.tk is None:
        return "本机没有 tkinter", False
    try:
        root = gc.tk.Tk()
    except gc.tk.TclError as exc:
        return f"无法创建窗口：{exc}", False
    try:
        root.withdraw()
        app = gc.GingerApp(root)

        def fill(**kw):
            base = dict(A01)
            base.update(kw)
            for key, value in base.items():
                app.vars[key].set(value)

        def snap():
            keys = ("total_cost", "unit_cost", "target_price", "expected_profit",
                    "total_profit", "margin")
            parts = [f"{k}={app.values[k].cget('text')}" for k in keys]
            colors = {k: app.values[k].cget("fg") for k in ("total_profit", "margin")}
            return " ".join(parts) + f" 颜色={colors}"

        fill()
        app.on_calc()
        step1 = snap()
        fill(market_price="5")
        app.on_calc()
        step2 = snap()
        fill(market_price="3")
        app.on_calc()
        step3 = snap()
        fill(qty="0")
        app.on_calc()
        status = app.status.cget("text")
        cleared = app.values["total_cost"].cget("text")
        ok = ("648.00" in step1 and "1,510.00" in step2 and "-390.00" in step3
              and gc.LOSS_COLOR in step3 and status == "进货量必须大于 0"
              and cleared == "—")
        detail = (f"①A01→{step1}\n     ②加售价5→{step2}\n     ③售价3→{step3}\n"
                  f"     ④进货量0→状态栏「{status}」，结果已清空为「{cleared}」")
        return detail, ok
    finally:
        root.destroy()


# ---------------------------------------------------------------- E01 / E02
def snapshot_project():
    files = set()
    for path in ROOT.rglob("*"):
        if path.is_file() and ".git" not in path.parts and "__pycache__" not in path.parts:
            files.add(str(path.relative_to(ROOT)))
    return files


def no_data_files():
    before = snapshot_project()
    temp_before = {p.name for p in Path(tempfile.gettempdir()).glob("*ginger*")}
    for market in ("", "5", "3"):
        call(**dict(A01, market_price=market))
    after = snapshot_project()
    temp_after = {p.name for p in Path(tempfile.gettempdir()).glob("*ginger*")}
    detail = (f"计算前项目文件 {len(before)} 个，计算后 {len(after)} 个，差异={sorted(after - before) or '无'}；"
              f"临时目录 *ginger* 文件差异={sorted(temp_after - temp_before) or '无'}")
    ok = before == after and temp_before == temp_after
    return detail, ok


def network_probe():
    used = "无法创建 socket"
    try:
        socket.socket()
    except RuntimeError as exc:
        used = str(exc)
    r = call(**A01)
    source = Path(gc.__file__).read_text(encoding="utf-8")
    hits = [m for m in ("urllib", "requests", "http.client", "ftplib", "socket")
            if f"import {m}" in source or f"from {m}" in source]
    detail = (f"socket.socket() → {used}；在断网状态下 A01 仍算出 单位成本={gc.fmt_money(r.unit_cost)} "
              f"目标售价={gc.fmt_money(r.target_price)}；源码中网络相关 import={hits or '无'}")
    ok = used == "检测到网络调用" and gc.fmt_money(r.expected_profit) == "648.00" and not hits
    return detail, ok


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:  # pragma: no cover
        traceback.print_exc()
        sys.exit(2)
