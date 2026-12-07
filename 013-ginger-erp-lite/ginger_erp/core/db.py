# -*- coding: utf-8 -*-
"""数据库层：路径解析、建表、事务、审计、备份/恢复、只读保护。

硬约束（ACCEPTANCE K04）：本模块不 import tkinter。
"""

import contextlib
import datetime
import hashlib
import json
import os
import re
import sqlite3
import sys

SCHEMA_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS purchases (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        buy_date    TEXT NOT NULL,
        supplier    TEXT NOT NULL,
        variety     TEXT NOT NULL,
        weight_jin  TEXT NOT NULL,
        unit_price  TEXT NOT NULL,
        freight     TEXT NOT NULL DEFAULT '0',
        loss_rate   TEXT NOT NULL DEFAULT '0',
        note        TEXT,
        created_at  TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS sales (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        sell_date   TEXT NOT NULL,
        customer    TEXT NOT NULL,
        variety     TEXT NOT NULL,
        weight_jin  TEXT NOT NULL,
        unit_price  TEXT NOT NULL,
        note        TEXT,
        created_at  TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS audit_log (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        at          TEXT NOT NULL,
        action      TEXT NOT NULL,
        target      TEXT NOT NULL,
        detail      TEXT,
        affected    INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS app_meta (
        key   TEXT PRIMARY KEY,
        value TEXT
    )""",
    'CREATE INDEX IF NOT EXISTS idx_p_date     ON purchases(buy_date)',
    'CREATE INDEX IF NOT EXISTS idx_p_supplier ON purchases(supplier)',
    'CREATE INDEX IF NOT EXISTS idx_p_variety  ON purchases(variety)',
    'CREATE INDEX IF NOT EXISTS idx_s_date     ON sales(sell_date)',
    'CREATE INDEX IF NOT EXISTS idx_s_customer ON sales(customer)',
    'CREATE INDEX IF NOT EXISTS idx_s_variety  ON sales(variety)',
]

REQUIRED_TABLES = {
    'purchases': {'id', 'buy_date', 'supplier', 'variety', 'weight_jin',
                  'unit_price', 'freight', 'loss_rate', 'note', 'created_at'},
    'sales': {'id', 'sell_date', 'customer', 'variety', 'weight_jin',
              'unit_price', 'note', 'created_at'},
    'audit_log': {'id', 'at', 'action', 'target', 'detail', 'affected'},
}

BACKUP_RE = re.compile(r'^ledger_\d{8}_\d{6}(?:_\d+)?\.db$')

READONLY_MESSAGE = '数据库处于异常状态，请人工处理'


class DbError(Exception):
    """启动阶段的致命错误，带进程退出码（SPEC §7.1）。"""

    def __init__(self, message, exit_code=1):
        Exception.__init__(self, message)
        self.message = message
        self.exit_code = exit_code


class ReadOnlyError(Exception):
    """只读保护模式下拒绝写入（SPEC §9.2.6）。"""


class RestoreError(Exception):
    pass


# --------------------------------------------------------------------------
# 路径
# --------------------------------------------------------------------------
def program_dir():
    """程序目录：含 ginger_erp/ 的那一层。"""
    here = os.path.abspath(__file__)
    return os.path.dirname(os.path.dirname(os.path.dirname(here)))


def resolve_db_path(env=None, cwd=None):
    """SPEC §7.1：绝对路径直接用；相对路径按 cwd 解析；无则程序目录。"""
    env = os.environ if env is None else env
    cwd = os.getcwd() if cwd is None else cwd
    raw = (env.get('GINGER_ERP_DB') or '').strip()
    if raw:
        path = raw if os.path.isabs(raw) else os.path.join(cwd, raw)
    else:
        path = os.path.join(program_dir(), 'ginger_erp.db')
    return os.path.abspath(path)


def resolve_backup_dir(env=None, db_path=None):
    """备份目录：GINGER_ERP_BACKUP_DIR 优先，否则 <程序目录>/backups。"""
    env = os.environ if env is None else env
    raw = (env.get('GINGER_ERP_BACKUP_DIR') or '').strip()
    if raw:
        return os.path.abspath(raw)
    if db_path:
        return os.path.join(program_dir(), 'backups')
    return os.path.join(program_dir(), 'backups')


def now_str():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def stamp():
    return datetime.datetime.now().strftime('%Y%m%d_%H%M%S')


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


# --------------------------------------------------------------------------
# 备份文件校验（SPEC §9.2.3 两层）
# --------------------------------------------------------------------------
def validate_db_file(path):
    """返回 (ok, reason)。integrity_check + 本系统账本结构校验。"""
    if not os.path.isfile(path):
        return False, '文件不存在'
    try:
        conn = sqlite3.connect(path)
    except sqlite3.Error as exc:
        return False, '无法打开：%s' % exc
    try:
        try:
            row = conn.execute('PRAGMA integrity_check').fetchone()
        except sqlite3.Error as exc:
            return False, '完整性校验失败：%s' % exc
        if row is None or row[0] != 'ok':
            return False, '完整性校验失败：%s' % (row[0] if row else '无返回')
        for table in sorted(REQUIRED_TABLES):
            found = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table,)).fetchone()
            if not found:
                return False, '缺少表 %s' % table
            columns = set(info[1] for info in
                          conn.execute('PRAGMA table_info("%s")' % table).fetchall())
            missing = REQUIRED_TABLES[table] - columns
            if missing:
                return False, '表 %s 缺少列 %s' % (table, ','.join(sorted(missing)))
        return True, 'ok'
    finally:
        conn.close()


# --------------------------------------------------------------------------
# 审计
# --------------------------------------------------------------------------
def write_audit(conn, action, target, detail='', affected=None):
    """业务写入同一事务内调用（SPEC §9.3）。"""
    conn.execute(
        'INSERT INTO audit_log (at, action, target, detail, affected) VALUES (?,?,?,?,?)',
        (now_str(), action, target, detail, affected))


def get_meta(conn, key, default=None):
    row = conn.execute('SELECT value FROM app_meta WHERE key = ?', (key,)).fetchone()
    if row is None:
        return default
    return row[0]


def set_meta(conn, key, value):
    conn.execute(
        'INSERT INTO app_meta (key, value) VALUES (?, ?) '
        'ON CONFLICT(key) DO UPDATE SET value = excluded.value',
        (key, value))


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
class Database(object):
    def __init__(self, path, backup_dir=None):
        self.path = os.path.abspath(path)
        self.backup_dir = os.path.abspath(
            backup_dir if backup_dir else resolve_backup_dir())
        self._conn = None
        self._depth = 0
        self.read_only = False
        self.read_only_reason = ''
        self.warnings = []

    # -- 连接 -------------------------------------------------------------
    def connect(self):
        """返回连接对象（K02 插桩点：测试可替换本方法）。"""
        if self._conn is None:
            self._conn = sqlite3.connect(self.path, timeout=15, isolation_level=None)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def close(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def _reopen(self):
        self.close()
        conn = self.connect()
        for sql in SCHEMA_STATEMENTS:
            conn.execute(sql)
        return conn

    # -- 启动 -------------------------------------------------------------
    def open(self):
        directory = os.path.dirname(self.path)
        if not os.path.isdir(directory):
            raise DbError('数据库目录不存在：%s' % directory, 2)
        if os.path.exists(self.path):
            if not os.access(self.path, os.W_OK):
                raise DbError('数据库文件不可写：%s' % self.path, 3)
            ok, reason = validate_db_file(self.path)
            if not ok:
                raise DbError('数据库损坏或不是本系统账本：%s（%s）'
                              % (self.path, reason), 4)
        else:
            if not os.access(directory, os.W_OK):
                raise DbError('数据库目录不可写：%s' % directory, 3)
        self._reopen()
        return self

    def close_and_exit(self, code):
        self.close()
        return code

    # -- 事务 -------------------------------------------------------------
    @contextlib.contextmanager
    def transaction(self):
        self.ensure_writable()
        conn = self.connect()
        self._depth += 1
        outer = self._depth == 1
        try:
            if outer:
                conn.execute('BEGIN IMMEDIATE')
            yield conn
            if outer:
                conn.execute('COMMIT')
        except BaseException:
            if outer:
                try:
                    conn.execute('ROLLBACK')
                except Exception:
                    pass
            raise
        finally:
            self._depth -= 1

    @contextlib.contextmanager
    def read(self):
        yield self.connect()

    # -- 只读保护 ---------------------------------------------------------
    def enter_read_only(self, reason):
        self.read_only = True
        self.read_only_reason = reason
        sys.stderr.write('[只读保护] %s\n' % reason)
        sys.stderr.flush()

    def ensure_writable(self):
        if self.read_only:
            raise ReadOnlyError(READONLY_MESSAGE)

    # -- 备份 -------------------------------------------------------------
    def _audit_safe(self, action, target, detail, affected):
        """审计失败不得中断主流程（备份是辅助动作）。"""
        try:
            with self.transaction() as conn:
                write_audit(conn, action, target, detail, affected)
        except Exception:
            pass

    def _copy_db(self, src_path, dst_path):
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(dst_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

    def _ensure_backup_dir(self):
        if not os.path.isdir(self.backup_dir):
            os.makedirs(self.backup_dir)
        if not os.access(self.backup_dir, os.W_OK):
            raise OSError('备份目录不可写：%s' % self.backup_dir)

    def _new_pre_restore_path(self):
        """F15c：循环找未占用名字，绝不覆盖已有历史 preRestore。"""
        text = stamp()
        path = os.path.join(self.backup_dir, 'ledger_preRestore_%s.db' % text)
        suffix = 1
        while os.path.exists(path):
            path = os.path.join(
                self.backup_dir, 'ledger_preRestore_%s_%d.db' % (text, suffix))
            suffix += 1
        return path

    def _partial_overwrite_from(self, source_path):
        """故障注入辅助（F10）：把来源文件开头一段覆盖到主库，模拟写回中途失败。"""
        with open(source_path, 'rb') as src:
            chunk = src.read(8192)
        with open(self.path, 'r+b') as dst:
            dst.seek(0)
            dst.write(chunk)
            dst.flush()
            os.fsync(dst.fileno())

    def make_backup(self, auto=True):
        """生成一致性备份；返回 (path, error_message)。失败不影响主流程。"""
        if self.read_only:
            return None, '备份失败：%s' % READONLY_MESSAGE
        try:
            self._ensure_backup_dir()
            path = os.path.join(self.backup_dir, 'ledger_%s.db' % stamp())
            suffix = 1
            while os.path.exists(path):
                path = os.path.join(
                    self.backup_dir, 'ledger_%s_%d.db' % (stamp(), suffix))
                suffix += 1
            self._copy_db(self.path, path)
            ok, reason = validate_db_file(path)
            if not ok:
                try:
                    os.remove(path)
                except OSError:
                    pass
                message = '备份校验失败：%s' % reason
                self._audit_safe('backup_failed', 'db', message, 0)
                self.warnings.append(message)
                return None, message
            self._audit_safe('backup', 'db', path, 1)
            self.cleanup_backups()
            return path, None
        except Exception as exc:
            message = '备份失败：%s' % exc
            self._audit_safe('backup_failed', 'db', str(exc), 0)
            self.warnings.append(message)
            return None, message

    def cleanup_backups(self, keep=7):
        """只清理 ledger_YYYYMMDD_HHMMSS.db 普通备份；preRestore 永不删。"""
        try:
            names = os.listdir(self.backup_dir)
        except OSError:
            return []
        candidates = [name for name in names
                      if BACKUP_RE.match(name)
                      and not name.startswith('ledger_preRestore_')]
        candidates.sort(reverse=True)
        removed = []
        for name in candidates[keep:]:
            try:
                os.remove(os.path.join(self.backup_dir, name))
                removed.append(name)
            except OSError:
                pass
        return removed

    def maybe_auto_backup(self):
        """每天一次自动备份（F18：同一天启动多次只备份一次）。"""
        today = datetime.date.today().strftime('%Y%m%d')
        try:
            with self.read() as conn:
                last = get_meta(conn, 'last_auto_backup', '')
        except Exception:
            last = ''
        today_backup = False
        try:
            today_backup = any(
                name.startswith('ledger_%s_' % today) and name.endswith('.db')
                for name in os.listdir(self.backup_dir))
        except OSError:
            today_backup = False
        if last == today and today_backup:
            return None, None
        path, error = self.make_backup(auto=True)
        if path:
            try:
                with self.transaction() as conn:
                    set_meta(conn, 'last_auto_backup', today)
            except Exception:
                pass
        return path, error

    # -- 异常退出标记（SPEC §9.2.6） --------------------------------------
    def _abnormal_marker(self):
        return self.path + '.abnormal'

    def mark_abnormal_exit(self, reason):
        try:
            with open(self._abnormal_marker(), 'w', encoding='utf-8') as handle:
                handle.write(str(reason))
        except OSError:
            pass

    def consume_abnormal_exit(self):
        path = self._abnormal_marker()
        if not os.path.exists(path):
            return None
        try:
            with open(path, 'r', encoding='utf-8') as handle:
                reason = handle.read().strip()
        except OSError:
            reason = ''
        try:
            os.remove(path)
        except OSError:
            pass
        return reason or '上次运行异常退出'

    # -- 恢复（SPEC §9.2.4 / §9.2.5） -------------------------------------
    def _restore_fail(self, message, pre_path, read_only):
        return {'ok': False, 'message': message, 'pre_restore': pre_path,
                'read_only': read_only}

    def _rollback(self, pre_path, cause):
        try:
            self.close()
            self._copy_db(pre_path, self.path)
        except Exception as exc:
            self.enter_read_only('回滚失败：%s（原始错误：%s）' % (exc, cause))
            return {'ok': False, 'read_only': True, 'pre_restore': pre_path,
                    'message': '回滚失败，已进入只读保护模式：%s' % cause}
        try:
            self._reopen()
            ok, reason = validate_db_file(self.path)
            if not ok:
                raise RuntimeError(reason)
        except Exception as exc:
            self.enter_read_only('回滚后双重校验失败：%s' % exc)
            return {'ok': False, 'read_only': True, 'pre_restore': pre_path,
                    'message': '回滚后校验失败，已进入只读保护模式：%s' % cause}
        return {'ok': False, 'read_only': False, 'pre_restore': pre_path,
                'message': '恢复失败，已回滚到恢复前状态（%s）' % cause}

    def _append_restore_log(self, source_path, pre_path, reason):
        try:
            self._ensure_backup_dir()
            name = 'restore-log-%s.txt' % datetime.date.today().strftime('%Y%m%d')
            path = os.path.join(self.backup_dir, name)
            line = '%s\t来源=%s\t恢复前备份=%s\tDB审计失败=%s\n' % (
                now_str(), source_path, pre_path, reason)
            with open(path, 'a', encoding='utf-8') as handle:
                handle.write(line)
            return path, None
        except Exception as exc:
            return None, exc

    def restore(self, source_path, fault=None):
        """执行恢复第 2~8 步；第 1 步确认框、第 9 步界面刷新由调用方负责。

        ``fault`` 为故障注入钩子（测试用），取值：
        None / 'copy_back'（第 6 步写回中途失败，主库已被部分覆盖）/
        'reopen'（第 7 步失败）/ 'audit'（第 8 步 DB 日志失败）。
        降级日志写入失败不靠 fault 跳过，而是由真实文件系统错误触发（F14b）。
        """
        self.ensure_writable()
        source_path = os.path.abspath(source_path)

        # 第 2 步：校验待恢复文件（主库未动）
        if not os.path.isfile(source_path):
            return self._restore_fail('待恢复文件不存在：%s' % source_path, None, False)
        ok, reason = validate_db_file(source_path)
        if not ok:
            return self._restore_fail(
                '该文件不是本系统的账本（%s）' % reason, None, False)

        # 第 3 步：关闭所有连接
        self.close()

        # 第 4 步：生成 preRestore 保命备份
        try:
            self._ensure_backup_dir()
            pre_path = self._new_pre_restore_path()
            self._copy_db(self.path, pre_path)
        except Exception as exc:
            self._reopen()
            return self._restore_fail('生成恢复前备份失败：%s' % exc, None, False)

        # 第 5 步：对 preRestore 做双重校验
        ok, reason = validate_db_file(pre_path)
        if not ok:
            try:
                os.remove(pre_path)
            except OSError:
                pass
            self._reopen()
            return self._restore_fail(
                '恢复前备份校验失败（已删除本次无效备份）：%s' % reason, None, False)

        # 第 6 步：写回主库
        try:
            if fault == 'copy_back':
                # F10：先让主库真的被覆盖一部分，再抛异常 → 证明确实回滚了已改动的主库
                self._partial_overwrite_from(source_path)
                raise RuntimeError('故障注入：第 6 步写回主库中途失败（主库已被部分覆盖）')
            self._copy_db(source_path, self.path)
        except Exception as exc:
            return self._rollback(pre_path, '第 6 步写回主库失败：%s' % exc)

        # 第 7 步：重连 + 完整性自检
        try:
            if fault == 'reopen':
                raise RuntimeError('故障注入：第 7 步重连后自检失败')
            self._reopen()
            ok, reason = validate_db_file(self.path)
            if not ok:
                raise RuntimeError(reason)
        except Exception as exc:
            return self._rollback(pre_path, '第 7 步恢复后自检失败：%s' % exc)

        # 第 8 步：恢复后写审计
        detail = json.dumps({'source': source_path, 'pre_restore': pre_path},
                            ensure_ascii=False)
        try:
            if fault == 'audit':
                raise RuntimeError('故障注入：审计日志写入失败')
            with self.transaction() as conn:
                write_audit(conn, 'restore', 'db', detail, 1)
        except Exception as exc:
            # F14b：这里必须是真实的降级日志写入尝试。目录/权限问题会让它真失败，
            # 失败后才进入只读保护（不再次回滚）。
            log_path, error = self._append_restore_log(
                source_path, pre_path, str(exc))
            if log_path is None:
                self.enter_read_only(
                    '恢复成功但审计日志与降级日志均写入失败（磁盘/权限问题）：%s' % error)
                return {'ok': True, 'read_only': True, 'pre_restore': pre_path,
                        'message': '恢复成功，但审计日志与降级日志均写入失败，已进入只读保护模式'}
            return {'ok': True, 'read_only': False, 'pre_restore': pre_path,
                    'degraded_log': log_path,
                    'message': '已恢复但审计日志写入失败，已记录到文件'}

        return {'ok': True, 'read_only': False, 'pre_restore': pre_path,
                'message': '恢复成功'}

    def audit_rows(self, limit=200):
        with self.read() as conn:
            return conn.execute(
                'SELECT id, at, action, target, detail, affected '
                'FROM audit_log ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
