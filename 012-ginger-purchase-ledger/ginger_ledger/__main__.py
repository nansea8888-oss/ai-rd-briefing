"""让 `python -m ginger_ledger` 也能启动。"""

import sys

from .main import main

if __name__ == "__main__":
    sys.exit(main())
