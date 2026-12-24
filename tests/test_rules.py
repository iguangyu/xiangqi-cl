"""规则与状态测试。跑法：

    python tests/test_rules.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xq.board import (start_board, to_fen, from_fen, parse_move, sq, RED, BLACK)
from xq.game import Game
from xq.moves import legal
from xq import ai

FAILED = []


def check(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        FAILED.append(msg)


def test_fen_roundtrip():
    b = start_board()
    check(from_fen(to_fen(b)) == b, 'FEN 往返不变')


def test_undo():
    g = Game()
    before = to_fen(g.board)
    g.push(parse_move('h2e2'))
    g.pop()
    check(to_fen(g.board) == before and g.side == RED, '悔棋恢复到原局面')


def test_cannon():
    # b2 红炮、b7 黑炮，中间全空 -> 炮不能直接吃，只能平移
    g = Game()
    moves = g.legal()
    check((sq(1, 2), sq(1, 7)) not in moves, '炮中间无子时不能吃子')

    # 在 b5 塞一个黑卒当炮架 -> 可以吃 b7 的炮
    g = Game('rnbakabnr/9/1c5c1/p1p1p1p1p/1p7/9/P1P1P1P1P/1C5C1/9/RNBAKABNR w')
    moves = g.legal()
    check((sq(1, 2), sq(1, 7)) in moves, '炮隔一个子可以吃子')

    # 两个子挡着就不能吃
    g = Game('rnbakabnr/9/1c5c1/p1p1p1p1p/1p7/1p7/P1P1P1P1P/1C5C1/9/RNBAKABNR w')
    moves = g.legal()
    check((sq(1, 2), sq(1, 7)) not in moves, '炮隔两个子不能吃子')


def test_flying_general():
    # e5 红兵挡在两将之间。兵往前走仍在 e 列，不照面；横走离开 e 列才照面。
    g = Game('4k4/9/9/9/4P4/9/9/9/9/4K4 w')
    moves = g.legal()
    check((sq(4, 5), sq(4, 6)) in moves, '兵往前走仍挡在两将之间 -> 合法')
    check((sq(4, 5), sq(3, 5)) not in moves, '横走离开 e 列导致照面 -> 非法')
    check((sq(4, 0), sq(3, 0)) in moves, '帅自己走开不算照面')


def test_horse_leg():
    # b1 空时马能走；b1 有兵时马腿被塞
    g = Game('4k4/9/9/9/4P4/9/9/9/9/1N2K4 w')
    check((sq(1, 0), sq(2, 2)) in g.legal(), '马腿空着时能走')
    g2 = Game('4k4/9/9/9/4P4/9/9/9/1P7/1N2K4 w')
    check((sq(1, 0), sq(2, 2)) not in g2.legal(), '马腿被塞住不能走')


def test_pawn_river():
    # 未过河的兵不能横走，过河后可以（黑将挪到 d 列，避免照面干扰）
    g = Game('3k5/9/9/9/9/9/4P4/9/9/4K4 w')       # 兵在 e3，未过河
    check((sq(4, 3), sq(3, 3)) not in g.legal(), '未过河的兵不能横走')
    g2 = Game('3k5/9/9/9/9/4P4/9/9/9/4K4 w')      # 兵在 e4，仍未过河
    check((sq(4, 4), sq(3, 4)) not in g2.legal(), '河界前一步仍不能横走')
    g4 = Game('3k5/9/9/9/4P4/9/9/9/9/4K4 w')      # 兵在 e5，已过河
    check((sq(4, 5), sq(3, 5)) in g4.legal(), '过河后可以横走')


def test_selfplay():
    # 深度 2 的 AI 互啄可能很快将死自己，这里只验证"每一步都合法、状态不被污染"
    g = Game()
    for _ in range(24):
        if g.over:
            break
        mv, _sc = ai.choose(g.board, g.side, 2)
        if mv is None:
            break
        g.push(mv)
    check(len(g.history) >= 6, '自对弈 %d 步，状态始终合法' % len(g.history))
    check(len(g.fens) == len(g.history) + 1, '局面历史长度对得上')
    check(g.board == from_fen(to_fen(g.board)), '走完棋盘没被搜索污染')


def main():
    print('规则测试')
    test_fen_roundtrip()
    test_undo()
    test_cannon()
    test_flying_general()
    test_horse_leg()
    test_pawn_river()
    test_selfplay()
    print()
    if FAILED:
        print('%d 项失败' % len(FAILED))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
