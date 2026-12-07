"""入口：确定数据库路径 → 初始化 → 打开窗口。

启动失败一律写 stderr 并返回非 0 退出码（SPEC v0.2 §4.1）：
- 2 数据库目录不存在 / 路径非法
- 3 无法写入数据库
- 4 数据库初始化失败
"""

import sys

from . import data, logic, ui

EXIT_OK = 0
EXIT_PATH = 2
EXIT_WRITE = 3
EXIT_INIT = 4
EXIT_UI = 5


def bootstrap(environ=None):
    """启动前两步：定路径 + 建连接/建表。失败抛 data 层异常。"""
    db_path = data.resolve_db_path(environ)
    conn = data.connect(db_path)
    return conn, db_path


def main(argv=None):
    try:
        conn, db_path = bootstrap()
    except data.DbPathError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_PATH
    except data.DbWriteError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_WRITE
    except data.DbInitError as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_INIT

    service = logic.LedgerService(conn)
    try:
        app = ui.LedgerApp(service, db_path=db_path, export_dir=data.program_dir())
    except Exception as exc:  # noqa: BLE001 - 界面起不来也要给非 0
        print("界面启动失败：%s" % exc, file=sys.stderr)
        return EXIT_UI
    app.mainloop()
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
