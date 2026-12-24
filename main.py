#!/usr/bin/env python3
"""仓库内直接运行： python main.py

pip 安装后直接用命令： xiangqi-cl （或者 python -m xq）
参数完全一样。
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from xq.cli import main

if __name__ == '__main__':
    main()
