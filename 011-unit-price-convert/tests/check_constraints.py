#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tests/check_constraints.py —— F01（零数据落盘）+ F02（零网络）取证

F01：记录程序目录 + %TEMP% 顶层文件清单 -> 通过 .bat 启动程序做 5 次换算 -> 再记录一次 -> 比对。
F02：① 源码（去掉注释/字符串后）扫描网络 import；
     ② 运行期把 socket 换成「炸弹」后仍能换算，且 sys.modules 里没有网络模块。

用法：python tests/check_constraints.py      退出码 0=全过，1=有 FAIL
"""

import io
import os
import subprocess
import sys
import tempfile
import time
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'unit_convert.py')
PROBE = os.path.join(ROOT, 'tests', 'ui_probe.py')
IGNORE_DIRS = {'.git', '_过程', '__pycache__', '.chrome-auto-profile'}

results = []


def record(item, ok, detail):
    results.append((item, ok, detail))
    print('%s %s: %s' % ('PASS' if ok else 'FAIL', item, detail))


def snapshot_root():
    out = set()
    for name in os.listdir(ROOT):
        path = os.path.join(ROOT, name)
        if name in IGNORE_DIRS:
            continue
        if os.path.isdir(path):
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
                for f in filenames:
                    out.add(os.path.relpath(os.path.join(dirpath, f), ROOT))
        else:
            out.add(name)
    return out


def snapshot_temp():
    out = set()
    for name in os.listdir(tempfile.gettempdir()):
        out.add(name)
    return out


def check_f01():
    before_root = snapshot_root()
    before_tmp = snapshot_temp()
    print('  root files before: %d, temp entries before: %d'
          % (len(before_root), len(before_tmp)))

    rc = subprocess.call([sys.executable, PROBE, '--calc-only'])
    print('  ui_probe --calc-only exit=%d' % rc)
    time.sleep(1.2)

    after_root = snapshot_root()
    after_tmp = snapshot_temp()
    new_root = sorted(after_root - before_root)
    new_tmp = sorted(after_tmp - before_tmp)
    record('F01 程序目录无新增文件', not new_root,
           '新增=%s (前后 %d -> %d 个文件)'
           % (new_root or '无', len(before_root), len(after_root)))
    record('F01 临时目录无新增文件', not new_tmp,
           '新增=%s (前后 %d -> %d 项)'
           % (new_tmp or '无', len(before_tmp), len(after_tmp)))


NETWORK_MODULES = ('socket', 'ssl', 'urllib', 'http', 'requests',
                   'ftplib', 'telnetlib', 'smtplib', 'asyncio', 'selectors')


def code_only(src):
    keep = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            continue
        keep.append(tok.string if tok.type in (tokenize.NAME, tokenize.OP,
                                               tokenize.NUMBER) else ' ')
    return ' '.join(keep)


def check_f02():
    with io.open(APP, 'r', encoding='utf-8') as fh:
        code = code_only(fh.read())
    hits = [m for m in ('socket', 'urllib', 'http', 'requests', 'urllib2',
                        'ssl') if m in code]
    record('F02 源码无网络 import', not hits, '命中=%s' % (hits or '无'))

    # ① 对照运行：只 import 程序本体，看它自己是否拉起任何网络模块
    control = r'''
import sys
base = set(sys.modules)
sys.path.insert(0, r"%s")
import unit_convert as uc
print("3.65元/公斤 ->", uc.compute("3.65", uc.UNIT_KG))
print("8元/斤      ->", uc.compute("8", uc.UNIT_JIN))
new = sorted(m for m in set(sys.modules) - base if m in %r)
print("import 程序后新加载的网络模块:", new)
sys.exit(1 if new else 0)
''' % (ROOT, NETWORK_MODULES)
    p1 = subprocess.run([sys.executable, '-c', control],
                        capture_output=True, text=True, encoding='utf-8')
    for line in ((p1.stdout or '') + (p1.stderr or '')).strip().splitlines():
        print('    ' + line)
    record('F02 导入程序不拉起网络模块', p1.returncode == 0,
           '子进程 exit=%d' % p1.returncode)

    # ② 炸弹运行：把 socket 换成会抛异常的桩，程序仍须能换算与校验
    bomb_code = r'''
import sys
import socket
class Boom(Exception):
    pass
def bomb(*a, **k):
    raise Boom("network disabled")
socket.socket = bomb
socket.create_connection = bomb
socket.socketpair = bomb
socket.getaddrinfo = bomb
sys.path.insert(0, r"%s")
import unit_convert as uc
print("3.65元/公斤 ->", uc.compute("3.65", uc.UNIT_KG))
print("1.005元/公斤 ->", uc.compute("1.005", uc.UNIT_KG))
print("8元/斤      ->", uc.compute("8", uc.UNIT_JIN))
print("abc        ->", end=" ")
try:
    uc.compute("abc", uc.UNIT_KG)
except uc.InputError as e:
    print("InputError:", e)
print("tkinter已导入:", uc.tk is not None)
print("OK")
''' % (ROOT,)
    p2 = subprocess.run([sys.executable, '-c', bomb_code],
                        capture_output=True, text=True, encoding='utf-8')
    out2 = ((p2.stdout or '') + (p2.stderr or '')).strip()
    for line in out2.splitlines():
        print('    ' + line)
    record('F02 socket 封死后仍能换算/校验',
           p2.returncode == 0 and out2.rstrip().endswith('OK'),
           '子进程 exit=%d' % p2.returncode)


if __name__ == '__main__':
    print('== F01 零数据落盘 ==')
    check_f01()
    print('\n== F02 零网络 ==')
    check_f02()
    failed = [r for r in results if not r[1]]
    print('\n合计 %d 项，FAIL %d 项' % (len(results), len(failed)))
    for item, ok, detail in results:
        print('  [%s] %s' % ('PASS' if ok else 'FAIL', item))
    sys.exit(1 if failed else 0)
