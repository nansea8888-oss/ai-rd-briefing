# -*- coding: utf-8 -*-
"""UI 探针入口（验收书里的 ui_probe）。

真实创建控件并操作：Entry.delete/insert、Button.invoke、Treeview 读行、Label.cget。
原生确认框不替换（test_native_dialogs：真弹 #32770 + PrintWindow 截图 + BM_CLICK）。
非法输入全部走真实保存控件（test_ui_validation）。

    python -m unittest tests.ui_probe -v
"""

from tests.test_native_dialogs import (  # noqa: F401
    PurchaseNativeDialogTest,
    RestoreNativeDialogTest,
    SaleNativeDialogTest,
)
from tests.test_ui import (  # noqa: F401
    CsvUiTest,
    InventoryUiTest,
    PurchaseUiTest,
    ReadOnlyUiTest,
    ReportRefreshAfterRestoreTest,
    ReportUiTest,
    RestoreUiTest,
    SaleUiTest,
    StartupWarningTest,
)
from tests.test_ui_validation import (  # noqa: F401
    KilogramUiTest,
    PurchaseValidationUiTest,
)
