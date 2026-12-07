# -*- coding: utf-8 -*-
"""兼容性自测：对每个 Python 版本验证 3 件事（import / 窗口 / test_core）。

用法：python tests/compat_check.py [python_exe ...]
不传参数则测本机已知的 5 个版本。
"""

import ctypes
import os
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOW_TITLE = '生姜进销存管理系统'

DEFAULT_EXES = [
    r'E:\devkit\python39\python.exe',
    r'E:\AI模型\runtime\python310\python.exe',
    r'E:\devkit\python311\python.exe',
    r'E:\devkit\python312\python.exe',
    r'E:\devkit\python313\python.exe',
]


def visible_windows():
    user32 = ctypes.windll.user32
    proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    titles = []

    def callback(hwnd, _lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            if user32.IsWindowVisible(hwnd):
                titles.append(buf.value)
        return True

    user32.EnumWindows(proc_type(callback), 0)
    return titles


def check_version(exe):
    env = dict(os.environ)
    env['PYTHONPATH'] = ROOT
    result = {'exe': exe, 'ok': True}

    version = subprocess.run(
        [exe, '-c', 'import sys; print(sys.version.split()[0])'],
        capture_output=True, text=True, env=env, cwd=ROOT)
    result['version'] = version.stdout.strip() or version.stderr.strip()

    imported = subprocess.run(
        [exe, '-c', 'import ginger_erp; print(ginger_erp.__version__)'],
        capture_output=True, text=True, env=env, cwd=ROOT)
    result['import_ok'] = imported.returncode == 0
    result['import_out'] = imported.stdout.strip() or imported.stderr.strip()
    if not result['import_ok']:
        result['ok'] = False
        return result

    work = tempfile.mkdtemp(prefix='ginger_compat_')
    marker = os.path.join(work, 'ready.txt')
    env['GINGER_ERP_DB'] = os.path.join(work, 'compat.db')
    env['GINGER_ERP_BACKUP_DIR'] = os.path.join(work, 'backups')
    env['GINGER_ERP_READY_FILE'] = marker
    env['GINGER_ERP_OFFSCREEN'] = '1'
    start = time.perf_counter()
    proc = subprocess.Popen([exe, '-m', 'ginger_erp'], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    shown = None
    try:
        deadline = start + 20
        while time.perf_counter() < deadline:
            if os.path.exists(marker) and WINDOW_TITLE in visible_windows():
                shown = (time.perf_counter() - start) * 1000.0
                break
            time.sleep(0.02)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    result['gui_ms'] = shown
    result['gui_ok'] = shown is not None
    if not result['gui_ok']:
        result['ok'] = False

    tests = subprocess.run(
        [exe, '-m', 'unittest', 'tests.test_core'],
        capture_output=True, text=True, env=env, cwd=ROOT)
    tail = (tests.stderr or '').strip().splitlines()
    result['core_ok'] = tests.returncode == 0
    result['core_tail'] = tail[-1] if tail else ''
    if not result['core_ok']:
        result['ok'] = False
        result['core_log'] = (tests.stderr or '')[-800:]
    return result


def main(argv):
    exes = argv or DEFAULT_EXES
    failures = 0
    for exe in exes:
        if not os.path.exists(exe):
            print('%s MISSING' % exe)
            failures += 1
            continue
        info = check_version(exe)
        print('%s -> version=%s import=%s gui=%s test_core=%s'
              % (exe, info['version'], 'OK' if info['import_ok'] else 'FAIL',
                 ('OK %.1fms' % info['gui_ms']) if info.get('gui_ok') else 'FAIL',
                 info['core_tail'] if info['core_ok'] else 'FAIL'))
        if not info['ok']:
            failures += 1
            if 'core_log' in info:
                print(info['core_log'])
    return 0 if failures == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
