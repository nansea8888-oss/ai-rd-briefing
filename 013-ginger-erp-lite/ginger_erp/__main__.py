# -*- coding: utf-8 -*-
"""python -m ginger_erp 入口。"""

import sys

from .main import main

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
