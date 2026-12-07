#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
补证 E01 / E03 / G01 / G02 —— 真实 UI 操作，绝不 mock。

ChatGPT 盲审判 FAIL 的理由：
  E01 缺日期起止控件实际操作证据
  E03 缺三个筛选条件同时操作的界面证据
  G01 确认框被测试记录器替换，未实际显示原生确认框
  G02 未实际操作原生确认框的取消按钮

本脚本：
  · 真实操作 app.ent_start / app.ent_end / app.var_filter_supplier / app.var_filter_variety
  · 真实调用 app.btn_query.invoke()
  · 读 app.tree 的实际行
  · **不替换 app.ask_user**，让 messagebox.askokcancel 真的弹出
  · 用 Win32 找 #32770 原生对话框，截图，发 BM_CLICK 点「取消」
"""
import os
import sys
import time
import threading
import tempfile
import shutil
import ctypes
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, PROJ)

import tkinter as tk
from tkinter import ttk

OUT = os.path.join(PROJ, '_过程', 'evidence', 'FIX')
os.makedirs(OUT, exist_ok=True)

TMP = tempfile.mkdtemp(prefix='ginger_fix_')
DB = os.path.join(TMP, 'fix.db')

from ginger_ledger import data, logic, ui
from ginger_ledger import main as appmain

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32


class RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long),
                ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


def find_native_dialog(timeout=12.0, pid=None):
    """找本进程的原生对话框（#32770）"""
    pid = pid or os.getpid()
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lparam):
        buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, buf, 64)
        if buf.value == '#32770' and user32.IsWindowVisible(hwnd):
            p = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid:
                found.append(hwnd)
        return True

    deadline = time.time() + timeout
    while time.time() < deadline:
        found.clear()
        user32.EnumWindows(cb, 0)
        if found:
            return found[0]
        time.sleep(0.1)
    return 0


def win_title(hwnd):
    b = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, b, 512)
    return b.value


def win_children_text(hwnd):
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, lp):
        if user32.GetParent(h) == hwnd:
            b = ctypes.create_unicode_buffer(1024)
            user32.GetWindowTextW(h, b, 1024)
            t = b.value.strip()
            if t:
                out.append(t)
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return out


def find_child_button(hwnd, text):
    hits = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, lp):
        if user32.GetParent(h) == hwnd:
            b = ctypes.create_unicode_buffer(128)
            user32.GetWindowTextW(h, b, 128)
            if b.value.strip() == text:
                hits.append(h)
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return hits[0] if hits else 0


def bm_click(hwnd):
    """BM_CLICK = 0x00F5，按钮的原生点击消息，等同物理点击"""
    user32.SendMessageW(hwnd, 0x00F5, 0, 0)


def shot(hwnd, name):
    """PrintWindow 抓窗口（不受遮挡影响）"""
    try:
        from PIL import Image
        user32.ShowWindow(hwnd, 5)  # SW_SHOW
        time.sleep(0.25)
        rc = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rc))
        w, h = rc.right - rc.left, rc.bottom - rc.top
        if w <= 0 or h <= 0:
            return None
        hdc = user32.GetWindowDC(hwnd)
        mem = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        gdi32.SelectObject(mem, bmp)
        user32.PrintWindow(hwnd, mem, 2)

        class BIH(ctypes.Structure):
            _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                        ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                        ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                        ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                        ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                        ('biClrImportant', wintypes.DWORD)]
        bi = BIH()
        bi.biSize = ctypes.sizeof(BIH)
        bi.biWidth, bi.biHeight = w, -h
        bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
        img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
        path = os.path.join(OUT, name + '.png')
        img.save(path)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, hdc)
        return path
    except Exception as e:
        print('  [截图失败] ' + str(e))
        return None


def top_hwnd(widget):
    """拿到 tk 控件的顶层窗口句柄"""
    h = int(widget.winfo_id())
    p = user32.GetParent(h)
    while p:
        h = p
        p = user32.GetParent(h)
    return h


def main():
    print('=' * 72)
    print('补证 E01 / E03 / G01 / G02 —— 真实 UI 操作，不 mock')
    print('=' * 72)
    print('  临时库: ' + DB)
    print()

    ERRORS = []

    # ---------- 造服务 ----------
    conn = data.connect(DB)
    service = logic.LedgerService(conn)

    # ---------- 灌数据 ----------
    conn = data.connect(DB)
    data.add_purchase(conn, buy_date='2026-11-01', supplier='张三姜行', variety='小黄姜',
                      weight_raw='100', unit_price_raw='3.00', freight_raw='240', note='')
    data.add_purchase(conn, buy_date='2026-11-15', supplier='李四姜行', variety='大黄姜',
                      weight_raw='200', unit_price_raw='4.00', freight_raw='0', note='')
    data.add_purchase(conn, buy_date='2026-12-01', supplier='张三姜行', variety='大黄姜',
                      weight_raw='50', unit_price_raw='5.00', freight_raw='10', note='')
    print('  灌入 3 笔：2026-11-01/张三/小黄姜、2026-11-15/李四/大黄姜、2026-12-01/张三/大黄姜')
    print()

    # ---------- 建真实窗口 ----------
    app = ui.LedgerApp(service, db_path=DB, export_dir=OUT)
    app.geometry('+60+40')
    app.update()
    time.sleep(0.6)
    app.update()
    print('  窗口: title=%r' % app.title())
    print('  控件: ent_start=%s ent_end=%s tree=%s' % (
        bool(app.ent_start), bool(app.ent_end), bool(app.tree)))
    print()

    def rows():
        return [app.tree.item(i, 'values') for i in app.tree.get_children()]

    def set_entry(e, v):
        e.delete(0, tk.END)
        e.insert(0, str(v))
        e.update()

    # 先刷新成全部
    app.var_start.set('')
    app.var_end.set('')
    app.var_filter_supplier.set(ui.ALL)
    app.var_filter_variety.set(ui.ALL)
    app.btn_query.invoke()
    app.update()
    time.sleep(0.4)
    app.update()
    print('  初始表格行数: %d' % len(rows()))

    # ================= E01 =================
    print()
    print('─' * 72)
    print('【E01】真实操作起止日期控件 → 点查询 → 读表格')
    print('─' * 72)
    set_entry(app.ent_start, '2026-11-10')
    set_entry(app.ent_end, '2026-12-01')
    print('  起控件实际值: %r' % app.ent_start.get())
    print('  止控件实际值: %r' % app.ent_end.get())
    print('  → 真实调用 btn_query.invoke()')
    app.btn_query.invoke()
    app.update()
    time.sleep(0.5)
    app.update()
    r = rows()
    print('  表格实际 %d 行:' % len(r))
    for x in r:
        print('    ' + str(x))
    e01 = (len(r) == 2)
    print('  E01: ' + ('PASS' if e01 else 'FAIL') + '（期望 2 行：11-15、12-01）')
    if not e01:
        ERRORS.append('E01')
    p = shot(top_hwnd(app), 'E01-日期范围筛选-实际界面')
    if p:
        print('  截图: ' + os.path.basename(p))

    # ================= E03 =================
    print()
    print('─' * 72)
    print('【E03】三条件同时操作：日期 + 供应商 + 品种')
    print('─' * 72)
    set_entry(app.ent_start, '2026-11-01')
    set_entry(app.ent_end, '2026-12-31')
    app.var_filter_supplier.set('张三姜行')
    app.var_filter_variety.set('大黄姜')
    app.update()
    print('  起=%r 止=%r 供应商=%r 品种=%r' % (
        app.ent_start.get(), app.ent_end.get(),
        app.var_filter_supplier.get(), app.var_filter_variety.get()))
    print('  → 真实调用 btn_query.invoke()')
    app.btn_query.invoke()
    app.update()
    time.sleep(0.5)
    app.update()
    r = rows()
    print('  表格实际 %d 行:' % len(r))
    for x in r:
        print('    ' + str(x))
    e03 = (len(r) == 1 and '大黄姜' in str(r[0]) and '张三姜行' in str(r[0]))
    print('  E03: ' + ('PASS' if e03 else 'FAIL') + '（期望 1 行：12-01/张三姜行/大黄姜）')
    if not e03:
        ERRORS.append('E03')
    p = shot(top_hwnd(app), 'E03-三条件组合-实际界面')
    if p:
        print('  截图: ' + os.path.basename(p))

    # 恢复全部
    set_entry(app.ent_start, '')
    set_entry(app.ent_end, '')
    app.var_filter_supplier.set(ui.ALL)
    app.var_filter_variety.set(ui.ALL)
    app.btn_query.invoke()
    app.update()
    time.sleep(0.4)
    app.update()
    before = rows()
    print()
    print('  已清空筛选，当前 %d 行' % len(before))

    # ================= G01 / G02 =================
    print()
    print('─' * 72)
    print('【G01/G02】真实弹出原生确认框（不替换 ask_user）+ 截图 + 点取消')
    print('─' * 72)
    print('  确认当前 ask_user 是不是真的 messagebox.askokcancel:')
    print('    app.ask_user = %r' % (app.ask_user,))
    print('    是原生 messagebox: %s' % (app.ask_user.__module__ == 'tkinter.messagebox'))

    first = before[0]
    children = app.tree.get_children()
    # 真实点击第一行：用 bbox 算出该行的坐标，然后 event_generate 触发 <ButtonRelease-1>
    # （ui.py 的 _on_row_click 用 identify_row(event.y) 定位，必须真实事件）
    target = children[0]
    app.update()
    bbox = app.tree.bbox(target)
    if bbox:
        bx, by, bw, bh = bbox
        click_x, click_y = bx + bw // 2, by + bh // 2
    else:
        click_x, click_y = 60, 20
    print('  第一行 bbox=%r → 点击坐标 (%d, %d)' % (bbox, click_x, click_y))
    app.tree.event_generate('<Button-1>', x=click_x, y=click_y)
    app.tree.event_generate('<ButtonRelease-1>', x=click_x, y=click_y)
    app.update()
    time.sleep(0.4)
    app.update()
    print('  点击后 app.current_iid=%r  chosen_row=%r' % (
        app.current_iid, (app.chosen_row() or {}).get('buy_date') if hasattr(app, 'chosen_row') else None))
    print('  选中: ' + str(first))

    box = {}

    def worker():
        hwnd = find_native_dialog(timeout=15.0)
        if not hwnd:
            box['err'] = 'NOT_FOUND'
            return
        box['hwnd'] = hwnd
        box['title'] = win_title(hwnd)
        box['texts'] = win_children_text(hwnd)
        time.sleep(0.5)
        box['shot'] = shot(hwnd, 'G01-原生确认框-真实弹出')
        time.sleep(0.3)
        cancel = find_child_button(hwnd, '取消') or find_child_button(hwnd, 'Cancel')
        if cancel:
            box['cancel'] = cancel
            bm_click(cancel)
            box['clicked'] = True
        else:
            user32.PostMessageW(hwnd, 0x0100, 0x1B, 0x00010001)
            user32.PostMessageW(hwnd, 0x0101, 0x1B, 0x00010001)
            box['esc'] = True

    th = threading.Thread(target=worker, daemon=True)
    th.start()
    time.sleep(0.6)

    print('  → 真实调用 btn_remove.invoke()（会阻塞在模态框上）')
    app.btn_remove.invoke()
    th.join(timeout=20)
    app.update()
    time.sleep(0.6)
    app.update()

    print()
    print('  对话框 hwnd : %s' % box.get('hwnd', 0))
    print('  对话框标题  : %r' % box.get('title', ''))
    print('  对话框正文  : %r' % (box.get('texts') or []))
    print('  取消按钮句柄: %s' % box.get('cancel', 0))
    print('  已 BM_CLICK : %s' % bool(box.get('clicked') or box.get('esc')))
    if box.get('shot'):
        print('  截图        : ' + os.path.basename(box['shot']))

    after = rows()
    print('  删除前行数: %d  →  取消后行数: %d' % (len(before), len(after)))

    texts = box.get('texts') or []
    g01 = (box.get('hwnd', 0) != 0
           and app.ask_user.__module__ == 'tkinter.messagebox'
           and any(('2026' in t) for t in texts))
    print('  G01: ' + ('PASS' if g01 else 'FAIL') +
          '（要求：真原生框 + 正文含日期）')
    if not g01:
        ERRORS.append('G01')

    g02 = (len(after) == len(before) and bool(box.get('clicked') or box.get('esc')))
    print('  G02: ' + ('PASS' if g02 else 'FAIL') +
          '（要求：点了取消 + 行数不变）')
    if not g02:
        ERRORS.append('G02')

    # ================= 汇总 =================
    print()
    print('=' * 72)
    print('汇总')
    print('=' * 72)
    print('  E01 日期起止真实操作   : ' + ('PASS' if 'E01' not in ERRORS else 'FAIL'))
    print('  E03 三条件组合真实操作 : ' + ('PASS' if 'E03' not in ERRORS else 'FAIL'))
    print('  G01 原生确认框真实弹出 : ' + ('PASS' if 'G01' not in ERRORS else 'FAIL'))
    print('  G02 点取消不删除       : ' + ('PASS' if 'G02' not in ERRORS else 'FAIL'))
    print()
    if ERRORS:
        print('  失败: ' + ', '.join(ERRORS))
    else:
        print('  全部 PASS')
    print()
    print('  截图目录: ' + OUT)
    for f in sorted(os.listdir(OUT)):
        if f.endswith('.png'):
            print('    ' + f)

    try:
        app.destroy()
    except Exception:
        pass
    shutil.rmtree(TMP, ignore_errors=True)
    return 0 if not ERRORS else 1


if __name__ == '__main__':
    sys.exit(main())
