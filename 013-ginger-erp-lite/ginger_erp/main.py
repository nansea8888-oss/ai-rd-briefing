# -*- coding: utf-8 -*-
"""程序入口：路径解析 → 数据库自检 → 自动备份 → 启动界面。

退出码（SPEC §7.1）：2 目录不存在 / 3 文件不可写 / 4 数据库损坏。
"""

import os
import sys
import time

from .core import db as dbmod


def create_database(env=None):
    env = os.environ if env is None else env
    path = dbmod.resolve_db_path(env)
    backup_dir = dbmod.resolve_backup_dir(env)
    database = dbmod.Database(path, backup_dir)
    database.open()
    # A05：同一次运行内打印解析后的绝对路径
    print('数据库：%s' % database.path)
    print('备份目录：%s' % database.backup_dir)
    sys.stdout.flush()
    database.maybe_auto_backup()
    return database


def _write_ready_marker():
    marker = os.environ.get('GINGER_ERP_READY_FILE')
    if not marker:
        return
    try:
        with open(marker, 'w', encoding='utf-8') as handle:
            handle.write('%r\n' % time.time())
    except OSError:
        pass


def main(argv=None):
    try:
        database = create_database()
    except dbmod.DbError as exc:
        sys.stderr.write('%s\n' % exc.message)
        sys.stderr.flush()
        return exc.exit_code

    from .ui.app import App

    previous = database.consume_abnormal_exit()
    app = App(database)
    if previous:
        sys.stderr.write('上次运行异常退出：%s\n' % previous)
        sys.stderr.flush()
        app.set_status('⚠ 上次运行异常退出：%s' % previous, 'error')
    app.run(on_ready=_write_ready_marker)
    if database.read_only:
        database.mark_abnormal_exit('只读保护模式：%s' % database.read_only_reason)
        return 5
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
