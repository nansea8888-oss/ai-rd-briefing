# -*- coding: utf-8 -*-
"""真实 Windows 原生对话框取证（ACCEPTANCE §13：原生确认框不替换）。

做法（与 012 项目已验证过的 ui_fix_probe.py 一致）：
  1. 真实调用按钮（app.btn_remove.invoke()），让 messagebox.askyesno 真的弹出（阻塞）
  2. 另一个线程用 Win32 EnumWindows 找 class='#32770' 的原生对话框
  3. PrintWindow 截图（证明真的弹过）
  4. EnumChildWindows 按文字找「是/确定」「否/取消」
  5. SendMessageW(hwnd, BM_CLICK=0x00F5, 0, 0) 真实点击
  6. 调用方断言点击后的业务结果

本模块只提供取证原语，不做断言。
"""

import ctypes
import os
import struct
import threading
import time
import zlib
from ctypes import wintypes

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

DIALOG_CLASS = '#32770'
BM_CLICK = 0x00F5

user32.EnumWindows.argtypes = [ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM), wintypes.LPARAM]
user32.EnumChildWindows.argtypes = [wintypes.HWND, ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM), wintypes.LPARAM]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,
                                            ctypes.POINTER(wintypes.DWORD)]
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = wintypes.LPARAM
user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetDlgItem.restype = wintypes.HWND


class RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long),
                ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


def _class_name(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value


def _window_text(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def find_dialog(pid=None, timeout=20.0):
    """找本进程的可见 #32770 对话框；返回 (hwnd, 用时秒)。"""
    pid = os.getpid() if pid is None else pid
    found = []
    started = time.time()

    def callback(hwnd, _lparam):
        if _class_name(hwnd) != DIALOG_CLASS or not user32.IsWindowVisible(hwnd):
            return True
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            found.append(hwnd)
        return True

    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(callback)
    while time.time() - started < timeout:
        found[:] = []
        user32.EnumWindows(proc, 0)
        if found:
            return found[0], time.time() - started
        time.sleep(0.05)
    return 0, time.time() - started


def dialog_children(hwnd):
    """返回 [(hwnd, class, text)]，只列直接子控件。"""
    rows = []

    def callback(child, _lparam):
        if user32.GetParent(child) == hwnd:
            rows.append((child, _class_name(child), _window_text(child)))
        return True

    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(callback)
    user32.EnumChildWindows(hwnd, proc, 0)
    return rows


def _normalize(text):
    return text.replace('&', '').replace('(', '').replace(')', '').strip().upper()


YES_WORDS = ('是', '确定', 'YES', 'OK')
NO_WORDS = ('否', '取消', 'NO', 'CANCEL')


def find_button(hwnd, answer):
    """按文字找「是/确定」或「否/取消」按钮；找不到退回对话框标准 ID。"""
    words = YES_WORDS if answer == 'yes' else NO_WORDS
    for child, cls, text in dialog_children(hwnd):
        if cls != 'Button':
            continue
        normalized = _normalize(text)
        for word in words:
            if normalized.startswith(word):
                return child, text
    button_id = 6 if answer == 'yes' else 7      # IDYES / IDNO
    handle = user32.GetDlgItem(hwnd, button_id)
    if not handle:
        button_id = 1 if answer == 'yes' else 2  # IDOK / IDCANCEL
        handle = user32.GetDlgItem(hwnd, button_id)
    return handle, '(id=%d)' % button_id


def bm_click(hwnd):
    """BM_CLICK：按钮的原生点击消息，等同于物理点击。"""
    user32.SendMessageW(hwnd, BM_CLICK, 0, 0)


def _write_png(path, width, height, bgra):
    """纯标准库写 PNG（不依赖 Pillow，保证 3.9~3.13 都能截图取证）。"""
    rows = []
    stride = width * 4
    for y in range(height):
        start = y * stride
        row = bgra[start:start + stride]
        rgb = bytearray(width * 3)
        for x in range(width):
            b, g, r = row[x * 4], row[x * 4 + 1], row[x * 4 + 2]
            rgb[x * 3] = r
            rgb[x * 3 + 1] = g
            rgb[x * 3 + 2] = b
        rows.append(b'\x00' + bytes(rgb))
    raw = zlib.compress(b''.join(rows), 6)

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    directory = os.path.dirname(path)
    if directory:
        try:
            os.makedirs(directory, exist_ok=True)
        except OSError:
            pass
    with open(path, 'wb') as handle:
        handle.write(b'\x89PNG\r\n\x1a\n')
        handle.write(chunk(b'IHDR', header))
        handle.write(chunk(b'IDAT', raw))
        handle.write(chunk(b'IEND', b''))
    return path


def screenshot(hwnd, path):
    """PrintWindow 截图（不受窗口遮挡影响）。返回路径或 None。"""
    rc = RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
        return None
    width = rc.right - rc.left
    height = rc.bottom - rc.top
    if width <= 0 or height <= 0:
        return None
    window_dc = user32.GetWindowDC(hwnd)
    mem_dc = gdi32.CreateCompatibleDC(window_dc)
    bitmap = gdi32.CreateCompatibleBitmap(window_dc, width, height)
    try:
        gdi32.SelectObject(mem_dc, bitmap)
        user32.PrintWindow(hwnd, mem_dc, 2)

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

        info = BITMAPINFOHEADER()
        info.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        info.biWidth, info.biHeight = width, -height
        info.biPlanes, info.biBitCount, info.biCompression = 1, 32, 0
        buffer = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(mem_dc, bitmap, 0, height, buffer,
                        ctypes.byref(info), 0)
        return _write_png(path, width, height, buffer.raw)
    finally:
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(hwnd, window_dc)


def top_hwnd(widget):
    """从 Tk 控件拿到顶层窗口句柄。"""
    handle = int(widget.winfo_id())
    parent = user32.GetParent(handle)
    while parent:
        handle = parent
        parent = user32.GetParent(handle)
    return handle


def run_confirm(action, answer, screenshot_path=None, timeout=20.0):
    """真实触发一次原生确认框并点击 answer（'yes' / 'no'）。

    action 会在当前线程执行并阻塞在模态框上；另一个线程负责取证与点击。
    返回 dict：hwnd/title/texts/button/screenshot/clicked/elapsed。
    """
    result = {'answer': answer, 'clicked': False}

    def worker():
        hwnd, elapsed = find_dialog(timeout=timeout)
        result['elapsed'] = elapsed
        if not hwnd:
            result['error'] = 'native dialog not found'
            return
        result['hwnd'] = int(hwnd)
        result['class'] = _class_name(hwnd)
        result['title'] = _window_text(hwnd)
        result['children'] = [(cls, text) for _h, cls, text in
                              dialog_children(hwnd) if text]
        time.sleep(0.35)
        if screenshot_path:
            result['screenshot'] = screenshot(hwnd, screenshot_path)
            time.sleep(0.2)
        button, button_text = find_button(hwnd, answer)
        result['button_text'] = button_text
        if button:
            bm_click(button)
            result['clicked'] = True

    thread = threading.Thread(target=worker)
    thread.daemon = True
    thread.start()
    time.sleep(0.4)
    started = time.time()
    action()
    result['action_seconds'] = round(time.time() - started, 3)
    thread.join(timeout=timeout)
    return result


def capture_window(widget, path):
    """截整窗（Tk 顶层窗口）。"""
    return screenshot(top_hwnd(widget), path)
