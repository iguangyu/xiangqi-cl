"""走法生成。

gen()   伪合法着法：只管棋子怎么走，不管走完会不会送将。
legal() 真合法着法：在 gen() 的基础上滤掉送将（含将帅照面）。

分开写是为了能单独用 gen() 跑 perft —— perft 的标准数字就是按
"伪合法 + 走完自查" 的口径统计的。
"""

from .board import (
    EMPTY, RED, BLACK, DIRS, HORSE_STEPS, ELEPHANT_STEPS, ADVISOR_STEPS,
    in_palace, is_red, make, unmake, in_check,
)


def gen(board, side):
    """生成 side 一方的伪合法着法，返回 [(from, to), ...]。"""
    red = (side == RED)
    out = []
    for a in range(90):
        ch = board[a]
        if ch == EMPTY or ch.isupper() != red:
            continue
        f, r = a % 9, a // 9
        u = ch.upper()

        if u == 'C':
            _slide(board, a, f, r, red, out, cannon=False)
        elif u == 'P':
            _slide(board, a, f, r, red, out, cannon=True)
        elif u == 'M':
            _horse(board, a, f, r, red, out)
        elif u == 'X':
            _elephant(board, a, f, r, red, out)
        elif u == 'S':
            _advisor(board, a, f, r, red, out)
        elif u == 'K':
            _king(board, a, f, r, red, out)
        elif u == 'B':
            _pawn(board, a, f, r, red, out)
    return out


def _slide(board, a, f, r, red, out, cannon):
    for df, dr in DIRS:
        nf, nr = f + df, r + dr
        jumped = False
        while 0 <= nf < 9 and 0 <= nr < 10:
            t = nr * 9 + nf
            ch = board[t]
            if not cannon:
                if ch == EMPTY:
                    out.append((a, t))
                else:
                    if ch.isupper() != red:
                        out.append((a, t))
                    break
            else:
                if not jumped:
                    if ch == EMPTY:
                        out.append((a, t))
                    else:
                        jumped = True
                else:
                    if ch != EMPTY:
                        if ch.isupper() != red:
                            out.append((a, t))
                        break
            nf += df
            nr += dr


def _horse(board, a, f, r, red, out):
    for df, dr in HORSE_STEPS:
        nf, nr = f + df, r + dr
        if not (0 <= nf < 9 and 0 <= nr < 10):
            continue
        if abs(df) == 2:
            lf, lr = f + df // 2, r
        else:
            lf, lr = f, r + dr // 2
        if board[lr * 9 + lf] != EMPTY:
            continue
        ch = board[nr * 9 + nf]
        if ch == EMPTY or ch.isupper() != red:
            out.append((a, nr * 9 + nf))


def _elephant(board, a, f, r, red, out):
    for df, dr in ELEPHANT_STEPS:
        nf, nr = f + df, r + dr
        if not (0 <= nf < 9 and 0 <= nr < 10):
            continue
        if red and nr > 4:
            continue
        if not red and nr < 5:
            continue
        if board[(r + dr // 2) * 9 + (f + df // 2)] != EMPTY:
            continue
        ch = board[nr * 9 + nf]
        if ch == EMPTY or ch.isupper() != red:
            out.append((a, nr * 9 + nf))


def _advisor(board, a, f, r, red, out):
    for df, dr in ADVISOR_STEPS:
        nf, nr = f + df, r + dr
        if not in_palace(nf, nr, RED if red else BLACK):
            continue
        ch = board[nr * 9 + nf]
        if ch == EMPTY or ch.isupper() != red:
            out.append((a, nr * 9 + nf))


def _king(board, a, f, r, red, out):
    for df, dr in DIRS:
        nf, nr = f + df, r + dr
        if not in_palace(nf, nr, RED if red else BLACK):
            continue
        ch = board[nr * 9 + nf]
        if ch == EMPTY or ch.isupper() != red:
            out.append((a, nr * 9 + nf))


def _pawn(board, a, f, r, red, out):
    if red:
        if r + 1 <= 9:
            t = (r + 1) * 9 + f
            ch = board[t]
            if ch == EMPTY or not ch.isupper():
                out.append((a, t))
        if r >= 5:                      # 过河才能横走
            for nf in (f - 1, f + 1):
                if 0 <= nf < 9:
                    t = r * 9 + nf
                    ch = board[t]
                    if ch == EMPTY or not ch.isupper():
                        out.append((a, t))
    else:
        if r - 1 >= 0:
            t = (r - 1) * 9 + f
            ch = board[t]
            if ch == EMPTY or ch.isupper():
                out.append((a, t))
        if r <= 4:
            for nf in (f - 1, f + 1):
                if 0 <= nf < 9:
                    t = r * 9 + nf
                    ch = board[t]
                    if ch == EMPTY or ch.isupper():
                        out.append((a, t))


def legal(board, side):
    """真合法着法。走完之后自己不能被将军（含照面）。"""
    out = []
    for mv in gen(board, side):
        cap, piece = make(board, mv)
        ok = not in_check(board, side)
        unmake(board, mv, cap, piece)
        if ok:
            out.append(mv)
    return out


def is_legal(board, side, mv):
    a, b = mv
    if board[a] == EMPTY or board[a].isupper() != (side == RED):
        return False
    if mv not in gen(board, side):
        return False
    cap, piece = make(board, mv)
    ok = not in_check(board, side)
    unmake(board, mv, cap, piece)
    return ok


def perft(board, side, depth):
    """标准节点计数，用来校验走法生成。"""
    if depth == 0:
        return 1
    total = 0
    for mv in gen(board, side):
        cap, piece = make(board, mv)
        if not in_check(board, side):
            total += perft(board, side ^ 1, depth - 1)
        unmake(board, mv, cap, piece)
    return total
