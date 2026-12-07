# -*- coding: utf-8 -*-
"""R06 界面取证探针：D06/D07 颜色实测 + F16 恢复后报表截图。

不 mock 任何东西；真实建窗口、真实点按钮、PrintWindow 截整窗，
再用 PIL 数目标颜色的像素数（颜色值来自 ttk tag 配置，不是“看起来像”）。

输出：_过程/evidence/013-developer/fix1/
运行：python tests/ui_evidence_probe.py
"""

import os
import sys
import time

from PIL import Image

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJ not in sys.path:
    sys.path.insert(0, PROJ)

from ginger_erp.ui.app import App                       # noqa: E402
from tests.helpers import TempEnv                       # noqa: E402
from tests.native_dialog import capture_window          # noqa: E402

OUT = os.path.join(PROJ, '_过程', 'evidence', '013-developer', 'fix1')
os.makedirs(OUT, exist_ok=True)

ORANGE = (0xC8, 0x70, 0x00)   # ESTIMATED
RED = (0xB0, 0x00, 0x20)      # UNKNOWN / 错误


def set_entry(entry, value):
    entry.delete(0, 'end')
    entry.insert(0, str(value))


def count_color(image, rgb, tolerance=10):
    pixels = image.convert('RGB').load()
    width, height = image.size
    hits = 0
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            if (abs(r - rgb[0]) <= tolerance
                    and abs(g - rgb[1]) <= tolerance
                    and abs(b - rgb[2]) <= tolerance):
                hits += 1
    return hits


def show(app, tab):
    app.notebook.select(tab)
    app.update()
    time.sleep(0.3)
    app.update()


def capture(app, name):
    path = os.path.join(OUT, name + '.png')
    app.geometry('+40+40')
    app.update()
    result = capture_window(app, path)
    assert result and os.path.exists(path), '截图失败：%s' % path
    image = Image.open(path).convert('RGB')
    colors = len(set(image.getdata()))
    print('  截图 %s  %dx%d  %d 字节  颜色数=%d'
          % (os.path.basename(path), image.size[0], image.size[1],
             os.path.getsize(path), colors))
    assert image.size[0] > 600 and image.size[1] > 400, '截图尺寸异常'
    assert colors > 30, '截图疑似空白'
    return path, image


def probe_d06():
    print('\n【D06】进100@2 → 卖150@5（部分超卖）→ ESTIMATED 橙色')
    env = TempEnv()
    app = App(env.db)
    try:
        env.add_purchase('2026-05-01', '张三', '小黄姜', '100', '2')
        env.add_sale('2026-05-02', '李四', '小黄姜', '150', '5')
        app.sale_tab.refresh()
        show(app, app.sale_tab)
        tree = app.sale_tab.table.tree
        item = tree.get_children()[0]
        values = tree.item(item, 'values')
        tags = tree.item(item, 'tags')
        color = tree.tag_configure('estimated')['foreground']
        print('  行=%s' % (values,))
        print('  tag=%s tag颜色=%s' % (tags, color))
        assert 'estimated' in tags
        assert values[8] == '450.00（估算）'
        assert color.upper() == '#C87000'
        path, image = capture(app, 'R06-D06-ESTIMATED橙色')
        hits = count_color(image, ORANGE)
        print('  实际渲染像素：橙色像素=%d' % hits)
        assert hits > 50, '截图里没有 ESTIMATED 橙色文字像素'
        return hits
    finally:
        app.destroy()
        env.close()


def probe_d07():
    print('\n【D07】无进货 → 直接卖 100@3 → UNKNOWN 红色')
    env = TempEnv()
    app = App(env.db)
    try:
        env.add_sale('2026-05-03', '王五', '小黄姜', '100', '3')
        app.sale_tab.refresh()
        show(app, app.sale_tab)
        tree = app.sale_tab.table.tree
        item = tree.get_children()[0]
        values = tree.item(item, 'values')
        tags = tree.item(item, 'tags')
        color = tree.tag_configure('unknown')['foreground']
        print('  行=%s' % (values,))
        print('  tag=%s tag颜色=%s' % (tags, color))
        assert 'unknown' in tags
        assert values[8] == '300.00（成本未知）'
        assert color.upper() == '#B00020'
        path, image = capture(app, 'R06-D07-UNKNOWN红色')
        hits = count_color(image, RED)
        print('  实际渲染像素：红色像素=%d' % hits)
        assert hits > 50, '截图里没有 UNKNOWN 红色文字像素'
        return hits
    finally:
        app.destroy()
        env.close()


def probe_f16():
    print('\n【F16】恢复后报表现场截图（4 个报表页共用表，重载后不得留旧数）')
    env = TempEnv()
    app = App(env.db)
    try:
        env.add_purchase('2026-03-05', '张三', '小黄姜', '100', '3')
        env.add_sale('2026-03-20', '王五', '小黄姜', '60', '5')
        backup, error = env.db.make_backup()
        assert error is None and backup
        set_entry(app.report_tab.entry_month, '2026-03')
        app.report_tab.btn_month.invoke()
        show(app, app.report_tab)
        rows = {}
        for item in app.report_tab.table.tree.get_children():
            values = app.report_tab.table.tree.item(item, 'values')
            rows[values[0]] = values[1]
        before = dict(rows)
        print('  恢复前报表=%s' % before)
        assert before['月销售额'] == '300.00'

        env.add_purchase('2026-03-25', '李四', '小黄姜', '100', '4')
        env.add_sale('2026-03-26', '赵六', '小黄姜', '50', '8')
        app.refresh_all()
        print('  恢复前脏数据报表=%s' % {k: v for k, v in
                                       [(i[0], i[1]) for i in
                                        [app.report_tab.table.tree.item(x, 'values')
                                         for x in app.report_tab.table.tree.get_children()]]})

        result = env.db.restore(backup)
        assert result['ok'], result
        app.after_restore(result)
        show(app, app.report_tab)
        after = {}
        for item in app.report_tab.table.tree.get_children():
            values = app.report_tab.table.tree.item(item, 'values')
            after[values[0]] = values[1]
        print('  恢复后报表=%s' % after)
        assert after['月销售额'] == '300.00'
        assert after == before, '恢复后报表应与恢复前（备份时点）一致'
        capture(app, 'R06-F16-恢复后报表重载')
        return after
    finally:
        app.destroy()
        env.close()


def main():
    print('=' * 72)
    print('R06 UI 取证：D06 / D07 / F16')
    print('=' * 72)
    d06 = probe_d06()
    d07 = probe_d07()
    f16 = probe_f16()
    print('\n汇总：D06 橙色像素=%d，D07 红色像素=%d，F16 报表=%s'
          % (d06, d07, f16))
    print('证据目录：%s' % OUT)
    for name in sorted(os.listdir(OUT)):
        print('  ' + name)
    return 0


if __name__ == '__main__':
    sys.exit(main())
