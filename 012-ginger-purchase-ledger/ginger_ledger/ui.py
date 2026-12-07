"""界面层：tkinter 控件与事件处理。

职责边界（SPEC v0.2 §2.1 / R01）：
- 本模块**不直接访问数据库**：不导入数据库驱动，没有任何数据库语句或数据库调用；
- 本模块**不打开、不写入任何文件**：没有文件句柄调用；
- 所有数据读写都经 logic.LedgerService；导出返回的路径只用于显示在状态栏。

表格刷新策略：每次刷新重建 Treeview（避免逐行删除造成残留），
因此界面层不需要调用任何「删除行」的接口。
"""

import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

from . import logic

TITLE = "生姜进货台账"
ALL = logic.ALL
DATE_HINT = date.today().isoformat()

COLUMNS = ("buy_date", "supplier", "variety", "weight", "price", "freight", "total")
HEADINGS = {
    "buy_date": "日期",
    "supplier": "供应商",
    "variety": "品种",
    "weight": "重量(斤)",
    "price": "单价(元/斤)",
    "freight": "运费(元)",
    "total": "总成本(元)",
}
WIDTHS = {
    "buy_date": 110,
    "supplier": 200,
    "variety": 150,
    "weight": 110,
    "price": 120,
    "freight": 110,
    "total": 130,
}


class LedgerApp(tk.Tk):
    """主窗口。所有控件都挂成实例属性，便于自动化取证脚本真实操作。"""

    def __init__(self, service, db_path="", export_dir=None):
        super().__init__()
        self.service = service
        self.db_path = db_path or ""
        self.export_dir = export_dir
        self.rows = []
        self.view_by_iid = {}
        self.current_iid = ""
        self.last_csv = ""

        # 弹窗入口留成属性，自动化取证时可以替换成记录器（不影响真实手工使用）
        self.warn_user = messagebox.showwarning
        self.info_user = messagebox.showinfo
        self.ask_user = messagebox.askokcancel

        self.title(TITLE)
        self.geometry("1160x740")
        self.minsize(1000, 640)

        self.var_date = tk.StringVar(value=DATE_HINT)
        self.var_supplier = tk.StringVar()
        self.var_variety = tk.StringVar()
        self.var_weight = tk.StringVar()
        self.var_price = tk.StringVar()
        self.var_freight = tk.StringVar()
        self.var_note = tk.StringVar()

        self.var_start = tk.StringVar()
        self.var_end = tk.StringVar()
        self.var_filter_supplier = tk.StringVar(value=ALL)
        self.var_filter_variety = tk.StringVar(value=ALL)

        self.tree = None
        self._build()
        self.reload_options()
        self.refresh()
        self.set_status("就绪")

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self._build_form()
        self._build_filters()
        self._build_stats()
        self._build_table()
        self._build_status()

    def _build_form(self):
        frame = ttk.LabelFrame(self, text="新增记录（F1）")
        frame.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
        for column in range(8):
            frame.columnconfigure(column, weight=1 if column % 2 else 0)

        ttk.Label(frame, text="日期").grid(row=0, column=0, padx=(8, 4), pady=6, sticky="e")
        self.ent_date = ttk.Entry(frame, textvariable=self.var_date, width=12)
        self.ent_date.grid(row=0, column=1, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="供应商").grid(row=0, column=2, padx=(8, 4), pady=6, sticky="e")
        self.ent_supplier = ttk.Entry(frame, textvariable=self.var_supplier, width=20)
        self.ent_supplier.grid(row=0, column=3, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="品种").grid(row=0, column=4, padx=(8, 4), pady=6, sticky="e")
        self.ent_variety = ttk.Entry(frame, textvariable=self.var_variety, width=16)
        self.ent_variety.grid(row=0, column=5, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="重量(斤)").grid(row=1, column=0, padx=(8, 4), pady=6, sticky="e")
        self.ent_weight = ttk.Entry(frame, textvariable=self.var_weight, width=12)
        self.ent_weight.grid(row=1, column=1, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="单价(元/斤)").grid(row=1, column=2, padx=(8, 4), pady=6, sticky="e")
        self.ent_price = ttk.Entry(frame, textvariable=self.var_price, width=12)
        self.ent_price.grid(row=1, column=3, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="运费(元)").grid(row=1, column=4, padx=(8, 4), pady=6, sticky="e")
        self.ent_freight = ttk.Entry(frame, textvariable=self.var_freight, width=12)
        self.ent_freight.grid(row=1, column=5, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="备注").grid(row=2, column=0, padx=(8, 4), pady=6, sticky="e")
        self.ent_note = ttk.Entry(frame, textvariable=self.var_note, width=52)
        self.ent_note.grid(row=2, column=1, columnspan=5, padx=(0, 10), pady=6, sticky="we")

        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=6, columnspan=2, padx=(0, 8), pady=6, sticky="e")
        self.btn_save = ttk.Button(buttons, text="保存", command=self.on_save)
        self.btn_save.pack(side="left", padx=4)
        self.btn_reset = ttk.Button(buttons, text="清空表单", command=self.on_reset_form)
        self.btn_reset.pack(side="left", padx=4)

    def _build_filters(self):
        frame = ttk.LabelFrame(self, text="筛选查询（F3）")
        frame.grid(row=1, column=0, sticky="ew", padx=10, pady=4)

        ttk.Label(frame, text="起始日期").grid(row=0, column=0, padx=(8, 4), pady=6, sticky="e")
        self.ent_start = ttk.Entry(frame, textvariable=self.var_start, width=12)
        self.ent_start.grid(row=0, column=1, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="结束日期").grid(row=0, column=2, padx=(8, 4), pady=6, sticky="e")
        self.ent_end = ttk.Entry(frame, textvariable=self.var_end, width=12)
        self.ent_end.grid(row=0, column=3, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="供应商").grid(row=0, column=4, padx=(8, 4), pady=6, sticky="e")
        self.cb_supplier = ttk.Combobox(
            frame, textvariable=self.var_filter_supplier, width=18, state="readonly"
        )
        self.cb_supplier.grid(row=0, column=5, padx=(0, 10), pady=6, sticky="w")

        ttk.Label(frame, text="品种").grid(row=0, column=6, padx=(8, 4), pady=6, sticky="e")
        self.cb_variety = ttk.Combobox(
            frame, textvariable=self.var_filter_variety, width=16, state="readonly"
        )
        self.cb_variety.grid(row=0, column=7, padx=(0, 10), pady=6, sticky="w")

        buttons = ttk.Frame(frame)
        buttons.grid(row=0, column=8, padx=(4, 8), pady=6, sticky="e")
        self.btn_query = ttk.Button(buttons, text="查询", command=self.on_query)
        self.btn_query.pack(side="left", padx=4)
        self.btn_clear = ttk.Button(buttons, text="清空条件", command=self.on_clear_filter)
        self.btn_clear.pack(side="left", padx=4)
        self.btn_export = ttk.Button(buttons, text="导出 CSV", command=self.on_export)
        self.btn_export.pack(side="left", padx=4)
        self.btn_remove = ttk.Button(buttons, text="删除选中", command=self.on_remove)
        self.btn_remove.pack(side="left", padx=4)

    def _build_stats(self):
        frame = ttk.Frame(self)
        frame.grid(row=2, column=0, sticky="ew", padx=10, pady=4)
        self.lbl_count = ttk.Label(frame, text="笔数：0", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_count.pack(side="left", padx=(4, 18))
        self.lbl_weight = ttk.Label(frame, text="总重量：0 斤", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_weight.pack(side="left", padx=(0, 18))
        self.lbl_cost = ttk.Label(frame, text="总成本：0.00 元", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_cost.pack(side="left", padx=(0, 18))
        self.lbl_avg = ttk.Label(frame, text="平均每斤：—", font=("Microsoft YaHei UI", 10, "bold"))
        self.lbl_avg.pack(side="left")

    def _build_table(self):
        self.table_frame = ttk.Frame(self)
        self.table_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=4)
        self.table_frame.columnconfigure(0, weight=1)
        self.table_frame.rowconfigure(0, weight=1)
        self._render_rows([])

    def _build_status(self):
        self.lbl_status = ttk.Label(self, text="就绪", anchor="w", relief="sunken", padding=(6, 4))
        self.lbl_status.grid(row=4, column=0, sticky="ew", padx=10, pady=(4, 8))

    def _render_rows(self, rows):
        """重建表格（刷新时整表重画，不残留旧行）。"""
        for child in self.table_frame.winfo_children():
            child.destroy()
        self.view_by_iid = {}
        self.current_iid = ""

        tree = ttk.Treeview(self.table_frame, columns=COLUMNS, show="headings", height=16)
        for key in COLUMNS:
            tree.heading(key, text=HEADINGS[key])
            tree.column(key, width=WIDTHS[key], anchor="center", stretch=True)
        tree.tag_configure("odd", background="#f6f8fa")
        tree.tag_configure("chosen", background="#cfe3ff")

        scroll = ttk.Scrollbar(self.table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        tree.bind("<ButtonRelease-1>", self._on_row_click)
        for index, view in enumerate(rows):
            values = (
                view["buy_date"],
                view["supplier"],
                view["variety"],
                view["weight_text"],
                view["price_text"],
                view["freight_text"],
                view["total_text"],
            )
            tags = ("odd",) if index % 2 else ()
            iid = tree.insert("", "end", values=values, tags=tags)
            self.view_by_iid[iid] = view
        self.tree = tree

    # ------------------------------------------------------------------
    # 状态栏与提示
    # ------------------------------------------------------------------
    def set_status(self, text):
        self.lbl_status.configure(text=text)

    def _fail(self, message):
        self.set_status("校验失败：" + message)
        self.warn_user(TITLE, message, parent=self)

    # ------------------------------------------------------------------
    # 表单
    # ------------------------------------------------------------------
    def _form(self):
        return {
            "buy_date": self.var_date.get(),
            "supplier": self.var_supplier.get(),
            "variety": self.var_variety.get(),
            "weight": self.var_weight.get(),
            "unit_price": self.var_price.get(),
            "freight": self.var_freight.get(),
            "note": self.var_note.get(),
        }

    def on_reset_form(self):
        self.var_date.set(DATE_HINT)
        self.var_supplier.set("")
        self.var_variety.set("")
        self.var_weight.set("")
        self.var_price.set("")
        self.var_freight.set("")
        self.var_note.set("")
        self.set_status("表单已清空")

    def on_save(self):
        try:
            self.service.add(self._form())
        except logic.ValidationError as exc:
            self._fail(str(exc))
            return
        self.var_date.set(DATE_HINT)
        self.var_supplier.set("")
        self.var_variety.set("")
        self.var_weight.set("")
        self.var_price.set("")
        self.var_freight.set("")
        self.var_note.set("")
        self.reload_options()
        self.refresh()
        self.set_status("已保存")

    # ------------------------------------------------------------------
    # 筛选
    # ------------------------------------------------------------------
    def reload_options(self):
        suppliers = [ALL] + self.service.suppliers()
        varieties = [ALL] + self.service.varieties()
        self.cb_supplier.configure(values=suppliers)
        self.cb_variety.configure(values=varieties)
        if self.var_filter_supplier.get() not in suppliers:
            self.var_filter_supplier.set(ALL)
        if self.var_filter_variety.get() not in varieties:
            self.var_filter_variety.set(ALL)

    def current_filter(self):
        return {
            "start_date": self.var_start.get(),
            "end_date": self.var_end.get(),
            "supplier": self.var_filter_supplier.get(),
            "variety": self.var_filter_variety.get(),
        }

    def refresh(self):
        filters = self.current_filter()
        self.rows = self.service.rows(**filters)
        self._render_rows([logic.row_view(row) for row in self.rows])
        stats = self.service.stats(self.rows)
        self.lbl_count.configure(text="笔数：%s" % stats["count_text"])
        self.lbl_weight.configure(text="总重量：%s 斤" % stats["weight_text"])
        self.lbl_cost.configure(text="总成本：%s 元" % stats["cost_text"])
        self.lbl_avg.configure(text="平均每斤：%s" % stats["avg_text"])

    def on_query(self):
        self.refresh()
        self.set_status("查询完成：%d 笔" % len(self.rows))

    def on_clear_filter(self):
        self.var_start.set("")
        self.var_end.set("")
        self.var_filter_supplier.set(ALL)
        self.var_filter_variety.set(ALL)
        self.refresh()
        self.set_status("筛选条件已清空")

    # ------------------------------------------------------------------
    # 选择 / 删除
    # ------------------------------------------------------------------
    def _on_row_click(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if self.current_iid and self.current_iid in self.view_by_iid:
            self.tree.item(self.current_iid, tags=())
        self.current_iid = iid
        self.tree.focus(iid)
        self.tree.item(iid, tags=("chosen",))

    def chosen_row(self):
        return self.view_by_iid.get(self.current_iid)

    def on_remove(self):
        view = self.chosen_row()
        if view is None:
            self.set_status("请先选中一行")
            self.info_user(TITLE, "请先在列表里选中一行", parent=self)
            return
        message = (
            "确定删除这笔记录吗？\n"
            "日期：%s\n供应商：%s\n品种：%s\n总成本：%s 元"
            % (view["buy_date"], view["supplier"], view["variety"], view["total_text"])
        )
        if not self.ask_user("删除确认", message, parent=self):
            self.set_status("已取消删除")
            return
        self.service.remove(view["id"])
        self.reload_options()
        self.refresh()
        self.set_status("已删除")

    # ------------------------------------------------------------------
    # 导出
    # ------------------------------------------------------------------
    def on_export(self):
        try:
            path = self.service.export(self.rows, self.export_dir)
        except logic.ValidationError as exc:
            self.set_status(str(exc))
            self.warn_user(TITLE, str(exc), parent=self)
            return
        self.last_csv = path
        self.set_status("已导出（%d 笔）：%s" % (len(self.rows), path))
