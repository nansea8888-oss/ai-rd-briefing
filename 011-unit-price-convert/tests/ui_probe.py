#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/ui_probe.py —— UI 类验收取证工具（E01 / E02 / D01~D03 / A / B / C）

做法：**不用函数调用冒充操作**，而是
  1. 用 os.startfile 打开 .bat（等价于双击，E01）；
  2. 用 Win32 SendInput 发真实键盘事件（打字、TAB 切换焦点、SPACE 选中单位、
     Ctrl+A / Delete 清空），窗口是真实前台窗口；
  3. 用 GetWindowRect + ImageGrab 截当前窗口的图，存到 _过程/evidence/screenshots。

用法：
    python tests/ui_probe.py              # 全流程 + 截图
    python tests/ui_probe.py --calc-only  # 只做 5 次换算，不截图（F01 取证用）

依赖 Python 3.9+；截图用到 Pillow（仅取证工具需要，主程序不需要）。
"""

import ctypes
import os
import sys
import time
from ctypes import wintypes

try:
    from PIL import Image
except ImportError:                                   # pragma: no cover
    Image = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAT = os.path.join(ROOT, '启动-斤公斤换算.bat')
SHOT_DIR = os.path.join(ROOT, '_过程', 'evidence', 'screenshots')
WINDOW_TITLE = '斤 ↔ 公斤 价格换算'

user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)

# ---------------------------------------------------------------- Win32 封装
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wintypes.WORD), ('wScan', wintypes.WORD),
                ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD),
                ('dwExtraInfo', ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG),
                ('mouseData', wintypes.DWORD), ('dwFlags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('dwExtraInfo', ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [('uMsg', wintypes.DWORD), ('wParamL', wintypes.WORD),
                ('wParamH', wintypes.WORD)]


class _INPUTunion(ctypes.Union):
    _fields_ = [('ki', KEYBDINPUT), ('mi', MOUSEINPUT), ('hi', HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [('type', wintypes.DWORD), ('u', _INPUTunion)]


INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_TAB, VK_SPACE, VK_RETURN = 0x09, 0x20, 0x0D
VK_BACK, VK_SHIFT = 0x08, 0x10


def _send(*inputs):
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    sent = user32.SendInput(n, ctypes.byref(arr), ctypes.sizeof(INPUT))
    if sent != n:
        raise OSError('SendInput failed: %d/%d (err=%d)'
                      % (sent, n, ctypes.get_last_error()))
    time.sleep(0.02)


def _key(vk, up=False, unicode_char=None):
    if unicode_char is None:
        # 必须带扫描码：只有 wVk 没 wScan 时，Tk 的按键映射会拿不到 keysym
        scan = user32.MapVirtualKeyW(vk, 0)
        ki = KEYBDINPUT(vk, scan, KEYEVENTF_KEYUP if up else 0, 0, 0)
    else:
        ki = KEYBDINPUT(0, ord(unicode_char),
                        KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0),
                        0, 0)
    return INPUT(INPUT_KEYBOARD, _INPUTunion(ki=ki))


FOCUS = {'hwnd': 0, 'relock': 0}


def ensure_focus():
    """每次操作前确认目标窗口是前台窗口，否则重新前置（否则按键会打到别人身上）。"""
    hwnd = FOCUS['hwnd']
    if not hwnd:
        return
    if user32.GetForegroundWindow() == hwnd:
        return
    FOCUS['relock'] += 1
    user32.ShowWindow(hwnd, 9)          # SW_RESTORE
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.25)
    if user32.GetForegroundWindow() != hwnd:
        tap(0x12)                       # ALT 解锁前台限制后再试一次
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.2)
    print('    (re-activate #%d -> foreground=%s)'
          % (FOCUS['relock'], user32.GetForegroundWindow() == hwnd))


def type_text(text):
    ensure_focus()
    for ch in text:
        _send(_key(0, unicode_char=ch), _key(0, up=True, unicode_char=ch))


def tap(vk, times=1):
    ensure_focus()
    for _ in range(times):
        _send(_key(vk), _key(vk, up=True))


def shift_tab():
    _send(_key(VK_SHIFT))
    tap(VK_TAB)
    _send(_key(VK_SHIFT, up=True))


def clear_entry():
    """Tk 的 Entry 不把 Ctrl+A 当全选，所以用退格清空（最稳）。"""
    tap(VK_BACK, 40)


# ---------------------------------------------------------------- 窗口工具
def find_window(timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        hwnd = user32.FindWindowW(None, WINDOW_TITLE)
        if hwnd:
            return hwnd
        time.sleep(0.2)
    return 0


def window_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def activate(hwnd):
    user32.ShowWindow(hwnd, 9)          # SW_RESTORE
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() != hwnd:
        # 前台锁：先敲一下 ALT 解锁再设一次
        tap(0x12)
        user32.SetForegroundWindow(hwnd)
    time.sleep(0.25)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError('窗口没能前置（可能有别的窗口抢焦点）')
    return True


def window_rect(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def shoot(hwnd, name):
    """用 PrintWindow 抓目标窗口自身的位图（不会被别的窗口遮挡）。"""
    ensure_focus()
    os.makedirs(SHOT_DIR, exist_ok=True)
    l, t, r, b = window_rect(hwnd)
    w, h = r - l, b - t
    hdc = user32.GetWindowDC(hwnd)
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(memdc, bmp)
    ok = user32.PrintWindow(hwnd, memdc, 2)      # PW_RENDERFULLCONTENT
    buf = ctypes.create_string_buffer(w * h * 4)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wintypes.DWORD), ('biWidth', wintypes.LONG),
                    ('biHeight', wintypes.LONG), ('biPlanes', wintypes.WORD),
                    ('biBitCount', wintypes.WORD),
                    ('biCompression', wintypes.DWORD),
                    ('biSizeImage', wintypes.DWORD),
                    ('biXPelsPerMeter', wintypes.LONG),
                    ('biYPelsPerMeter', wintypes.LONG),
                    ('biClrUsed', wintypes.DWORD),
                    ('biClrImportant', wintypes.DWORD)]

    bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0,
                          w * h * 4, 0, 0, 0, 0)
    gdi32.GetDIBits(memdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(hwnd, hdc)

    img = Image.frombytes('RGB', (w, h), buf.raw, 'raw', 'BGRX')
    path = os.path.join(SHOT_DIR, name + '.png')
    img.save(path)
    print('  [shot] %-28s %s (PrintWindow=%d)' % (name, path, ok))
    return path


def dpi_aware():
    """故意**不**声明 DPI 感知。

    本程序是 DPI-unaware 的 tkinter 程序，Windows 会给它做 DPI 虚拟化：
    只有取证进程也保持 unaware，GetWindowRect 拿到的尺寸才和目标窗口自身
    的 96dpi 绘制表面一致，PrintWindow 的位图才会填满、不被裁掉一圈。
    """
    return


# ---------------------------------------------------------------- 主流程
def launch():
    dpi_aware()
    print('[1] os.startfile(%r)  <- 等价于双击 .bat' % BAT)
    os.startfile(BAT)
    hwnd = find_window()
    if not hwnd:
        raise RuntimeError('窗口未出现')
    title = window_title(hwnd)
    print('[2] 找到窗口 hwnd=0x%X  标题=%r' % (hwnd, title))
    print('    标题含「斤」=%s  「公斤」=%s'
          % ('斤' in title, '公斤' in title))
    activate(hwnd)
    FOCUS['hwnd'] = hwnd
    print('    窗口已前置并取得焦点: %s' % (user32.GetForegroundWindow() == hwnd))
    return hwnd


def phase_ui():
    hwnd = launch()
    print('\n[E01] 窗口出现 & 标题检查完成')
    shoot(hwnd, 'E01-launch')

    print('\n[C01] 空输入')
    clear_entry()
    shoot(hwnd, 'C01-empty')

    print('\n[C02] abc')
    type_text('abc')
    shoot(hwnd, 'C02-abc')

    print('\n[C03] 0 / -5')
    clear_entry()
    type_text('0')
    shoot(hwnd, 'C03a-zero')
    clear_entry()
    type_text('-5')
    shoot(hwnd, 'C03b-negative')

    print('\n[C04] nan / inf / -inf')
    clear_entry()
    type_text('nan')
    shoot(hwnd, 'C04a-nan')
    clear_entry()
    type_text('inf')
    shoot(hwnd, 'C04b-inf')
    clear_entry()
    type_text('-inf')
    shoot(hwnd, 'C04c-minus-inf')

    print('\n[C05] 2000000')
    clear_entry()
    type_text('2000000')
    shoot(hwnd, 'C05-too-large')

    print('\n[A01] 8 元/公斤（默认单位 元/斤，先看 8.00/16.00）')
    clear_entry()
    type_text('8')
    shoot(hwnd, 'A01-pre-8-jin')
    tap(VK_TAB, 2)          # entry -> rb_jin -> rb_kg
    tap(VK_SPACE)           # 选中 元/公斤
    shoot(hwnd, 'A01-8-per-kg')

    print('\n[D02] 只切单位，价格不变')
    shift_tab()             # rb_kg -> rb_jin
    tap(VK_SPACE)           # 选中 元/斤
    shoot(hwnd, 'D02-switch-back-to-jin')

    print('\n[A02] 4 元/斤')
    shift_tab()             # rb_jin -> entry
    time.sleep(0.1)
    clear_entry()
    type_text('4')
    shoot(hwnd, 'A02-4-per-jin')

    print('\n[A03] 2.35 元/斤')
    clear_entry()
    type_text('2.35')
    shoot(hwnd, 'A03-2.35-per-jin')

    print('\n[A04 / B01] 3.65 元/公斤 -> 斤价 1.83')
    tap(VK_TAB, 2)
    tap(VK_SPACE)           # 选中 元/公斤
    shift_tab()
    shift_tab()             # rb_kg -> rb_jin -> entry
    time.sleep(0.1)
    clear_entry()
    type_text('3.65')
    shoot(hwnd, 'A04-B01-3.65-per-kg')

    print('\n[B02] 1.005 元/公斤 -> 斤价 0.50')
    clear_entry()
    type_text('1.005')
    shoot(hwnd, 'B02-1.005-per-kg')

    print('\n[D01] 只在输入框里改数字（不点任何按钮）')
    tap(VK_BACK)            # 1.005 -> 1.00
    shoot(hwnd, 'D01-edit-recalc-backspace')
    type_text('5')          # 1.00 -> 1.005
    shoot(hwnd, 'D01b-edit-recalc-retype')

    print('\n[D03] 先算出结果再清空输入框')
    clear_entry()
    shoot(hwnd, 'D03-cleared')

    print('\n[E02] 高亮：见 A01/A02/D02 三张图里当前单位那行加粗深色')
    l, t, r, b = window_rect(hwnd)
    print('    窗口几何: left=%d top=%d right=%d bottom=%d (%dx%d)'
          % (l, t, r, b, r - l, b - t))
    user32.PostMessageW(hwnd, 0x0010, 0, 0)   # WM_CLOSE，收尾避免留窗口
    return hwnd


def phase_calc_only(rounds=5):
    """F01 用：只做 5 次换算，全程不截图、不写任何文件。"""
    hwnd = launch()
    for i, text in enumerate(('8', '4', '2.35', '3.65', '1.005')[:rounds], 1):
        clear_entry()
        type_text(text)
        time.sleep(0.15)
        print('  calc %d: 输入 %s' % (i, text))
    user32.PostMessageW(hwnd, 0x0010, 0, 0)   # WM_CLOSE
    time.sleep(0.6)
    print('  窗口已关闭')
    return 0


if __name__ == '__main__':
    try:
        if '--calc-only' in sys.argv:
            sys.exit(phase_calc_only())
        phase_ui()
        print('\n全部步骤完成，截图目录：%s' % SHOT_DIR)
    except Exception as exc:
        print('FAILED: %s: %s' % (type(exc).__name__, exc))
        sys.exit(1)
