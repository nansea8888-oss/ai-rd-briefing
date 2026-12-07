"""架构与约束自测：J01 J02 J03 K02 K03（共 5 条）+ 若干加严扫描。

运行：python tests/test_constraints.py
扫描对象是**源码文本**，不 import 产品模块（避免自己证明自己）。
"""

import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "ginger_ledger")
RESULTS = []

FILES = {
    "data": os.path.join(PKG, "data.py"),
    "logic": os.path.join(PKG, "logic.py"),
    "ui": os.path.join(PKG, "ui.py"),
    "main": os.path.join(PKG, "main.py"),
    "init": os.path.join(PKG, "__init__.py"),
    "mainmod": os.path.join(PKG, "__main__.py"),
}

SQL_STATEMENT = re.compile(
    r"(?is)\b(?:"
    r"select\b[\s\S]{0,300}?\bfrom\b"
    r"|insert\s+into\b"
    r"|update\s+\w+\s+set\b"
    r"|delete\s+from\b"
    r"|create\s+(?:table|index|view)\b"
    r"|drop\s+(?:table|index|view)\b"
    r"|alter\s+table\b"
    r")"
)
SQL_UPPER = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|FROM|WHERE|JOIN|GROUP BY|ORDER BY)\b")
DB_API = re.compile(r"\b(sqlite3|execute|executemany|fetchone|fetchall|cursor|row_factory|executescript)\b")
SQL_WORDS = re.compile(r"(select|insert|update|delete|create)", re.I)

WRITE_ATTRS = {
    "write",
    "writelines",
    "write_text",
    "write_bytes",
    "remove",
    "unlink",
    "rename",
    "replace",
    "makedirs",
    "mkdir",
    "rmdir",
    "rmtree",
    "copy",
    "copyfile",
    "copytree",
    "move",
}
NET_MODULES = {
    "socket",
    "urllib",
    "urllib2",
    "http",
    "requests",
    "httpx",
    "aiohttp",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "asyncio",
    "ssl",
    "webbrowser",
}


def report(code, ok, title, detail=None):
    RESULTS.append((code, ok))
    print("[%s] %s  %s" % (code, "PASS" if ok else "FAIL", title))
    for line in detail or []:
        print("          " + line)


def read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def line_hits(text, pattern):
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in pattern.finditer(line):
            hits.append((number, match.group(0), line.strip()))
    return hits


def imports_of(path):
    tree = ast.parse(read_text(path), filename=path)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            found.append((node.lineno, node.module or ""))
    return found


class CallScan(ast.NodeVisitor):
    """找出所有「可能写文件」的调用，并记录它所在的函数。"""

    def __init__(self):
        self.stack = []
        self.hits = []

    def _enclosing(self):
        return ".".join(self.stack) if self.stack else "<module>"

    def visit_FunctionDef(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_AsyncFunctionDef(self, node):
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_Call(self, node):
        func = node.func
        name = ""
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute):
            name = func.attr
        if name == "open" or name in WRITE_ATTRS:
            self.hits.append((node.lineno, name, self._enclosing()))
        self.generic_visit(node)


# --------------------------------------------------------------------------
def test_j01():
    path = FILES["ui"]
    text = read_text(path)
    lines = text.splitlines()
    statements = line_hits(text, SQL_STATEMENT)
    uppercase = line_hits(text, SQL_UPPER)
    db_api = line_hits(text, DB_API)
    words = [
        (number, line.strip())
        for number, line in enumerate(lines, 1)
        if SQL_WORDS.search(line)
    ]
    allowed = [item for item in words if "tree.insert(" in item[1]]
    detail = [
        "扫描文件: %s（%d 行，%d 字节）" % (path, len(lines), len(text.encode("utf-8"))),
        "① 数据库语句模式（select..from / insert into / update..set / delete from / create table|index / drop / alter）: %d 处"
        % len(statements),
        "② 大写 SQL 关键字独立词（SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|FROM|WHERE|JOIN|ORDER BY|GROUP BY）: %d 处"
        % len(uppercase),
        "③ 数据库驱动/调用词（sqlite3|execute|cursor|commit|fetch*|row_factory）: %d 处" % len(db_api),
        "④ 大小写不敏感的 select|insert|update|delete|create 命中行: %d 处" % len(words),
    ]
    for number, snippet in words:
        detail.append("   L%-4d %s" % (number, snippet[:96]))
    detail.append("   其中属于 tkinter 表格追加行（tree.insert）: %d 处，其余: %d 处" % (len(allowed), len(words) - len(allowed)))
    detail.append("⑤ 文件写入调用open( 出现次数: %d" % len(re.findall(r"\bopen\s*\(", text)))
    detail.append("⑥ import 语句: %r" % ([name for _, name in imports_of(path)],))
    ok = (
        not statements
        and not uppercase
        and not db_api
        and len(words) == len(allowed) == 1
        and not re.search(r"\bopen\s*\(", text)
    )
    report("J01", ok, "ui.py 没有任何数据库语句/数据库关键字/数据库调用，也没有 open()", detail)


def test_j02():
    path = FILES["data"]
    text = read_text(path)
    hits = line_hits(text, re.compile(r"tkinter|Tkinter|tk\.", re.I))
    detail = [
        "扫描文件: %s" % path,
        "tkinter / tk. 命中: %d 处" % len(hits),
        "import 语句: %r" % ([name for _, name in imports_of(path)],),
        "建表语句中的列类型: %r"
        % (
            re.findall(
                r"(weight_jin|unit_price|freight)\s+(\w+)",
                text,
            ),
        ),
    ]
    ok = not hits
    report("J02", ok, "data.py 不含 tkinter", detail)


def test_j03():
    path = FILES["logic"]
    text = read_text(path)
    scanner = CallScan()
    scanner.visit(ast.parse(text, filename=path))
    hits = scanner.hits
    detail = [
        "扫描文件: %s（AST 语法树遍历，不靠正则）" % path,
        "找到的写文件类调用（open / write* / remove / rename / makedirs / rmtree ...）共 %d 处:" % len(hits),
    ]
    for lineno, name, enclosing in hits:
        detail.append("   L%-4d %-12s 所在函数: %s" % (lineno, name, enclosing))
    modules = [name for _, name in imports_of(path)]
    detail.append("import 语句: %r" % (modules,))
    detail.append("sqlite3 是否被导入: %s（必须 False）" % ("sqlite3" in modules))
    ok = bool(hits) and all(enclosing == "export_csv" for _, _, enclosing in hits) and "sqlite3" not in modules
    report("J03", ok, "logic.py 除了 export_csv 里的 open()，没有其他文件写入", detail)


def test_k02():
    detail = []
    bad = []
    for label, path in FILES.items():
        if not os.path.exists(path):
            detail.append("%-6s 缺失: %s" % (label, path))
            continue
        modules = [name.split(".")[0] for _, name in imports_of(path)]
        detail.append("%-6s imports = %r" % (label, modules))
        for module in modules:
            if module in NET_MODULES:
                bad.append((label, module))
    detail.append("命中网络模块: %r（必须为空）" % (bad,))
    report("K02", not bad, "全部源码无 socket / urllib / http / requests 等网络 import", detail)


def test_k03():
    path = os.path.join(ROOT, "README.md")
    exists = os.path.exists(path)
    text = read_text(path) if exists else ""
    detail = [
        "README.md 存在: %s（%d 字节）" % (exists, len(text.encode("utf-8"))),
        "含 'Python 3.9+': %s" % ("Python 3.9+" in text),
        "含 '不需要 pip' 或 '无需 pip': %s" % (("不需要 pip" in text) or ("无需 pip" in text)),
    ]
    report("K03", exists and "Python 3.9+" in text and (("不需要 pip" in text) or ("无需 pip" in text)),
           "README 写明需要 Python 3.9+，不需要 pip", detail)


# --------------------------------------------------------------------------
# 加严扫描（不计入 35 条，作为补充证据）
# --------------------------------------------------------------------------
def extra_scans():
    print("-" * 78)
    print("补充扫描（不计入 35 条）")
    numeric = re.compile(r"\bREAL\b|\bfloat\s*\(|\bSUM\s*\(|\bAVG\s*\(|\bround\s*\(")
    for label in ("data", "logic"):
        path = FILES[label]
        text = read_text(path)
        hits = line_hits(text, numeric)
        print("  [%s] REAL/float(/SUM(/AVG(/round( 命中 %d 处 %r" % (label, len(hits), hits[:5]))
    ui_text = read_text(FILES["ui"])
    print("  [ui] 文件写入类调用 %r" % ([h for h in re.findall(r"\b(open|write|writelines)\s*\(", ui_text)],))
    print("  [ui] 导入模块 = %r" % ([name for _, name in imports_of(FILES["ui"])],))


def main():
    print("=" * 78)
    print("架构与约束自测（J01 J02 J03 K02 K03）")
    print("=" * 78)
    for test in (test_j01, test_j02, test_j03, test_k02, test_k03):
        try:
            test()
        except Exception as exc:  # noqa: BLE001
            print("[异常] %s: %r" % (test.__name__, exc))
            RESULTS.append((test.__name__, False))
    extra_scans()
    failed = [code for code, ok in RESULTS if not ok]
    print("-" * 78)
    print("合计 %d 条：PASS %d / FAIL %d" % (len(RESULTS), len(RESULTS) - len(failed), len(failed)))
    if failed:
        print("失败项: %r" % (failed,))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
