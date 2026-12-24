"""perft 校验：走法生成错了，这里一定对不上。

初始局面的标准数字（社区通用口径，伪合法 + 走完自查送将）：
    depth 1 = 44
    depth 2 = 1920
    depth 3 = 79666
    depth 4 = 3290240
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xq.board import start_board, RED
from xq.moves import perft

EXPECT = {1: 44, 2: 1920, 3: 79666, 4: 3290240}


def run(max_depth=3):
    bad = 0
    for d in range(1, max_depth + 1):
        board = start_board()
        t0 = time.time()
        n = perft(board, RED, d)
        dt = time.time() - t0
        ok = (n == EXPECT[d])
        if not ok:
            bad += 1
        print('depth %d  nodes=%-9d expect=%-9d %s  %.2fs'
              % (d, n, EXPECT[d], 'OK' if ok else 'FAIL', dt))
    return bad


if __name__ == '__main__':
    depth = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    sys.exit(1 if run(depth) else 0)
