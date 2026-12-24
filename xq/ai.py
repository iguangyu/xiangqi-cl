"""电脑对手：alpha-beta + 简单评估。

棋力定位是"能陪练"，不是引擎。评估比搜索深度更值得调：
子力 + 兵过河 + 马炮占中，深度 3 已经能挡住随手棋。

接口是 choose(board, side, depth) -> (mv, score)，
main.py 的 hint 和电脑走子都调它。
"""

import random

from .board import EMPTY, RED, make, unmake, in_check
from .moves import gen

VALUE = {'K': 6000, 'R': 900, 'C': 450, 'N': 400, 'B': 200, 'A': 200, 'P': 100}
MATE = 100000


def evaluate(board, side):
    """从 side 视角打分。"""
    score = 0
    for i in range(90):
        ch = board[i]
        if ch == EMPTY:
            continue
        u = ch.upper()
        v = VALUE[u]
        f, r = i % 9, i // 9
        if u == 'P':
            if ch.isupper():
                if r >= 5:
                    v += 40 + (r - 5) * 8
            else:
                if r <= 4:
                    v += 40 + (4 - r) * 8
        elif u in ('N', 'C'):
            v += (4 - abs(f - 4)) * 3
        elif u == 'R':
            v += (4 - abs(f - 4)) * 2
        score += v if ch.isupper() else -v
    return score if side == RED else -score


def _capture_score(board, mv):
    cap = board[mv[1]]
    return VALUE[cap.upper()] if cap != EMPTY else 0


def _order(board, moves):
    moves.sort(key=lambda m: _capture_score(board, m), reverse=True)
    return moves


def search(board, side, depth, alpha, beta):
    if depth <= 0:
        return evaluate(board, side), None

    best = None
    for mv in _order(board, gen(board, side)):
        cap, piece = make(board, mv)
        if in_check(board, side):
            unmake(board, mv, cap, piece)
            continue
        sc, _ = search(board, side ^ 1, depth - 1, -beta, -alpha)
        sc = -sc
        unmake(board, mv, cap, piece)
        if sc > alpha:
            alpha = sc
            best = mv
            if alpha >= beta:
                break

    if best is None:
        return -(MATE - depth), None      # 无子可动：将死或困毙，都算输
    return alpha, best


def choose(board, side, depth=3):
    """返回 (最佳着法, 分数)。无棋可走时着法为 None。"""
    moves = _order(board, gen(board, side))
    random.shuffle(moves)                  # 同分时别总走同一步
    moves.sort(key=lambda m: _capture_score(board, m), reverse=True)

    best = None
    alpha = -MATE * 2
    beta = MATE * 2
    for mv in moves:
        cap, piece = make(board, mv)
        if in_check(board, side):
            unmake(board, mv, cap, piece)
            continue
        sc, _ = search(board, side ^ 1, depth - 1, -beta, -alpha)
        sc = -sc
        unmake(board, mv, cap, piece)
        if sc > alpha:
            alpha = sc
            best = mv
    return best, alpha
