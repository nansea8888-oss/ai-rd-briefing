# -*- coding: utf-8 -*-
"""通用界面控件（只做布局，不含业务与 SQL）。"""

from tkinter import ttk

STATUS_COLORS = {
    'info': '#333333',
    'warn': '#B36B00',
    'error': '#B00020',
}


class DataTable(ttk.Frame):
    """带滚动条的 Treeview 封装。"""

    def __init__(self, master, height=12, scale=1.0):
        ttk.Frame.__init__(self, master)
        self.scale = scale
        self.tree = ttk.Treeview(self, show='headings', height=height,
                                 selectmode='browse')
        ybar = ttk.Scrollbar(self, orient='vertical', command=self.tree.yview)
        xbar = ttk.Scrollbar(self, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        ybar.grid(row=0, column=1, sticky='ns')
        xbar.grid(row=1, column=0, sticky='ew')
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure('estimated', foreground='#C87000')
        self.tree.tag_configure('unknown', foreground='#B00020')
        self.tree.tag_configure('warn', foreground='#B36B00')
        self.tree.tag_configure('negative', foreground='#B00020')

    def set_columns(self, specs):
        """specs: [(key, heading, width, anchor)]"""
        keys = [spec[0] for spec in specs]
        self.tree['columns'] = keys
        for spec in specs:
            key = spec[0]
            heading = spec[1]
            width = spec[2] if len(spec) > 2 else 90
            anchor = spec[3] if len(spec) > 3 else 'center'
            self.tree.heading(key, text=heading)
            self.tree.column(key, width=int(width * self.scale),
                             anchor=anchor, stretch=False)

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def add(self, values, tag=None):
        if tag:
            return self.tree.insert('', 'end', values=values, tags=(tag,))
        return self.tree.insert('', 'end', values=values)

    def refresh(self):
        self.tree.update_idletasks()

    def selected(self):
        return self.tree.selection()

    def selected_values(self):
        items = self.tree.selection()
        if not items:
            return None
        return self.tree.item(items[0], 'values')

    def count(self):
        return len(self.tree.get_children())


def labeled_entry(parent, row, column, label, var, width=18):
    ttk.Label(parent, text=label).grid(row=row, column=column, sticky='e',
                                       padx=(6, 2), pady=3)
    entry = ttk.Entry(parent, textvariable=var, width=width)
    entry.grid(row=row, column=column + 1, sticky='w', padx=(0, 8), pady=3)
    return entry


def labeled_combo(parent, row, column, label, var, values, width=16):
    ttk.Label(parent, text=label).grid(row=row, column=column, sticky='e',
                                       padx=(6, 2), pady=3)
    combo = ttk.Combobox(parent, textvariable=var, values=list(values),
                         width=width, state='readonly')
    combo.grid(row=row, column=column + 1, sticky='w', padx=(0, 8), pady=3)
    return combo
