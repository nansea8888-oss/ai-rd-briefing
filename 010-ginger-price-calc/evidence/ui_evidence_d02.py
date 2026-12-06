#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
D02 UI 交互证据生成器

为什么需要这个：
    ChatGPT 复审明确要求「必须实际操作 tkinter 控件，不能只调用 compute()」。
    上轮证据只证明了计算函数能连续调用，没证明界面。

本脚本做什么：
    1. 建真实 tkinter 窗口（GingerApp）
    2. 用 Entry 控件的方法改输入（delete + insert），不是改 StringVar 了事
    3. 用 Button.invoke() 真实触发「计算」
    4. 读界面上 Label 的实际文字（cget('text')）
    5. 读 Label 的实际颜色（cget('fg')），验证亏损标红
    6. 每一步截图存档

运行：
    python ui_evidence_d02.py
输出：
    _过程/evidence/D02-UI/  下的截图 + 控制台输出（重定向保存）
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, PROJ)

import tkinter as tk
from ginger_calc import GingerApp, LOSS_COLOR, TEXT_COLOR

OUT = os.path.join(PROJ, '_过程', 'evidence', 'D02-UI')
os.makedirs(OUT, exist_ok=True)

# 找控件：GingerApp 里 Entry 存在 form 的 children 中，Button 是 root 的直接子控件
def find_entries(app):
    """按 INPUT_FIELDS 的顺序返回 Entry 控件列表"""
    from ginger_calc import INPUT_FIELDS
    entries = []
    # form 是 LabelFrame（root 的第 1 行）
    forms = [w for w in app.root.winfo_children() if isinstance(w, tk.LabelFrame)]
    form = None
    for f in forms:
        if '输入' in str(f.cget('text')):
            form = f
            break
    if form is None:
        raise RuntimeError('找不到输入区 LabelFrame')
    # 按 grid row 排序取 Entry
    rows = {}
    for w in form.winfo_children():
        if isinstance(w, tk.Entry):
            info = w.grid_info()
            rows[int(info['row'])] = w
    for r in sorted(rows):
        entries.append(rows[r])
    return entries


def find_calc_button(app):
    for w in app.root.winfo_children():
        if isinstance(w, tk.Button) and '算' in str(w.cget('text')):
            return w
    raise RuntimeError('找不到计算按钮')


def set_entry(entry, value):
    """真实操作 Entry 控件：先清空再插入"""
    entry.delete(0, tk.END)
    entry.insert(0, str(value))
    entry.update()


def snapshot(root, name):
    """截图：用 Windows 的 PrintWindow 抓 tkinter 窗口"""
    try:
        import ctypes
        from ctypes import wintypes
        root.update()
        time.sleep(0.35)
        root.update()

        hwnd = int(root.winfo_id())
        # tkinter 的 winfo_id 是子窗口，要往上找顶层
        user32 = ctypes.windll.user32
        top = user32.GetParent(hwnd)
        if top:
            hwnd = top

        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w <= 0 or h <= 0:
            return None

        hdc = user32.GetWindowDC(hwnd)
        gdi32 = ctypes.windll.gdi32
        mem_dc = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
        gdi32.SelectObject(mem_dc, bmp)
        # PW_RENDERFULLCONTENT = 2
        user32.PrintWindow(hwnd, mem_dc, 2)

        # 用 PIL 保存（如果没装 PIL，退回 BMP 手写）
        try:
            from PIL import Image
            class BITMAPINFOHEADER(ctypes.Structure):
                _fields_ = [
                    ('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG), ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD),
                ]
            bi = BITMAPINFOHEADER()
            bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bi.biWidth = w
            bi.biHeight = -h
            bi.biPlanes = 1
            bi.biBitCount = 32
            bi.biCompression = 0
            buf = ctypes.create_string_buffer(w * h * 4)
            gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bi), 0)
            img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1)
            img = img.convert('RGB')
            path = os.path.join(OUT, name + '.png')
            img.save(path)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(hwnd, hdc)
            return path
        except ImportError:
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(hwnd, hdc)
            return None
    except Exception as e:
        print('  [截图失败] ' + str(e))
        return None


def read_labels(app):
    """读界面上所有结果 Label 的实际文字和颜色"""
    out = {}
    for key, widget in app.values.items():
        try:
            out[key] = {
                'text': widget.cget('text'),
                'fg': str(widget.cget('fg')),
            }
        except Exception as e:
            out[key] = {'error': str(e)}
    return out


def main():
    print('=' * 70)
    print('D02 UI 交互证据 —— 真实操作 tkinter 控件')
    print('=' * 70)
    print()

    root = tk.Tk()
    root.geometry('+100+80')
    app = GingerApp(root)
    root.update()
    time.sleep(0.5)
    root.update()

    entries = find_entries(app)
    btn = find_calc_button(app)
    print('找到控件：')
    print('  输入框 %d 个' % len(entries))
    print('  计算按钮：%s（command=%s）' % (btn.cget('text'), btn.cget('command') is not None))
    print()

    # 字段顺序来自 INPUT_FIELDS
    from ginger_calc import INPUT_FIELDS
    keys = [f[0] for f in INPUT_FIELDS]
    print('字段顺序: ' + ', '.join(keys))
    print()

    shots = []

    # ---------- 场景 1：A01 ----------
    print('─' * 70)
    print('【场景 1】输入 A01 数据，点「计算」')
    print('─' * 70)
    vals1 = {'qty': '1000', 'price': '3', 'loss_rate': '5', 'freight': '240', 'other_cost': '0',
             'margin_rate': '20', 'market_price': ''}
    for i, k in enumerate(keys):
        v = vals1.get(k, '')
        set_entry(entries[i], v)
        print('  输入 [%s] = %r  (Entry 实际值: %r)' % (k, v, entries[i].get()))
    print()
    print('  点击「计算」按钮（Button.invoke）…')
    btn.invoke()
    root.update()
    time.sleep(0.5)
    root.update()

    labels = read_labels(app)
    print('  界面上显示的结果：')
    for k, v in labels.items():
        print('    %-16s = %r' % (k, v.get('text')))
    print()
    p = snapshot(root, '01-A01-basic')
    if p:
        shots.append(p)
        print('  截图: ' + os.path.basename(p))
    print()

    ok_a01 = labels.get('expected_profit', {}).get('text', '').find('648') >= 0
    print('  A01 判定: 预计毛利显示 %r → %s' % (
        labels.get('expected_profit', {}).get('text'), 'PASS' if ok_a01 else 'FAIL'))
    print()

    # ---------- 场景 2：市场售价 5 ----------
    print('─' * 70)
    print('【场景 2】修改市场售价 = 5，再点「计算」')
    print('─' * 70)
    set_entry(entries[keys.index('market_price')], '5')
    print('  输入 [market_price] = "5"  (Entry 实际值: %r)' % entries[keys.index('market_price')].get())
    print('  点击「计算」…')
    btn.invoke()
    root.update()
    time.sleep(0.5)
    root.update()

    labels2 = read_labels(app)
    print('  界面上显示的结果：')
    for k, v in labels2.items():
        print('    %-16s = %r  fg=%s' % (k, v.get('text'), v.get('fg')))
    print()
    p = snapshot(root, '02-market-5')
    if p:
        shots.append(p)
        print('  截图: ' + os.path.basename(p))
    print()

    tp = labels2.get('total_profit', {}).get('text', '')
    ok5 = '1,510' in tp or '1510' in tp
    print('  A04 判定: 总利润显示 %r → %s' % (tp, 'PASS' if ok5 else 'FAIL'))
    print()

    # ---------- 场景 3：市场售价 3（亏损）----------
    print('─' * 70)
    print('【场景 3】修改市场售价 = 3，点「计算」（应亏损标红）')
    print('─' * 70)
    set_entry(entries[keys.index('market_price')], '3')
    print('  输入 [market_price] = "3"  (Entry 实际值: %r)' % entries[keys.index('market_price')].get())
    print('  点击「计算」…')
    btn.invoke()
    root.update()
    time.sleep(0.5)
    root.update()

    labels3 = read_labels(app)
    print('  界面上显示的结果：')
    loss_keys = ('profit_per_jin', 'total_profit', 'margin')
    for k, v in labels3.items():
        mark = '  ← 应标红' if k in loss_keys else ''
        print('    %-16s = %r  fg=%s%s' % (k, v.get('text'), v.get('fg'), mark))
    print()
    p = snapshot(root, '03-market-3-loss')
    if p:
        shots.append(p)
        print('  截图: ' + os.path.basename(p))
    print()

    tpl = labels3.get('total_profit', {}).get('text', '')
    ok3 = '-390' in tpl.replace(',', '')
    red_count = sum(1 for k in loss_keys if 'c00000' in str(labels3.get(k, {}).get('fg', '')).lower()
                    or '192, 0, 0' in str(labels3.get(k, {}).get('fg', '')))
    print('  A05 判定:')
    print('    总利润显示 %r → %s' % (tpl, 'PASS' if ok3 else 'FAIL'))
    print('    三项标红数量 %d/3 → %s' % (red_count, 'PASS' if red_count == 3 else 'FAIL'))
    print()

    # ---------- 场景 4：校验 ----------
    print('─' * 70)
    print('【场景 4】进货量改成 0，点「计算」（应提示、清空结果）')
    print('─' * 70)
    set_entry(entries[keys.index('qty')], '0')
    btn.invoke()
    root.update()
    time.sleep(0.4)
    root.update()
    status_text = app.status.cget('text')
    labels4 = read_labels(app)
    print('  界面状态栏: %r' % status_text)
    print('  总成本显示: %r' % labels4.get('total_cost', {}).get('text'))
    p = snapshot(root, '04-validation-zero')
    if p:
        shots.append(p)
        print('  截图: ' + os.path.basename(p))
    print('  C01 判定: %s' % ('PASS' if '大于 0' in status_text else 'FAIL'))
    print()

    # ---------- 汇总 ----------
    print('=' * 70)
    print('汇总')
    print('=' * 70)
    print('  A01 预计毛利 648    : %s' % ('PASS' if ok_a01 else 'FAIL'))
    print('  A04 总利润 1510     : %s' % ('PASS' if ok5 else 'FAIL'))
    print('  A05 总利润 -390     : %s' % ('PASS' if ok3 else 'FAIL'))
    print('  A05 三项标红        : %s (%d/3)' % ('PASS' if red_count == 3 else 'FAIL', red_count))
    print('  C01 进货量0 提示    : %s' % ('PASS' if '大于 0' in status_text else 'FAIL'))
    print()
    print('  截图文件:')
    for s in shots:
        print('    ' + s)
    print()

    all_pass = ok_a01 and ok5 and ok3 and red_count == 3 and ('大于 0' in status_text)
    print('  最终: ' + ('ALL PASS' if all_pass else 'HAS FAIL'))
    print()

    root.destroy()
    return 0 if all_pass else 1


if __name__ == '__main__':
    sys.exit(main())
