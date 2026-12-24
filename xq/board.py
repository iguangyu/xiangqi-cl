"""棋盘表示与基础查询。

坐标约定（全工程统一，改这里之前先看三遍）：

    file 0..8  ->  a..i      从左到右
    rank 0..9  ->  0..9      0 = 红方底线，9 = 黑方底线

    idx = rank * 9 + file

    a0 是红方左下角，也是 ICCS 记谱的起点。
    屏幕渲染时 rank 9 在最上面 —— 方向只在这一处反转。

棋子字母用拼音首字母（大小写区分红黑）：

    红  K 帅  S 仕  X 相  M 马  C 车  P 炮  B 兵
    黑  k 将  s 士  x 象  m 马  c 车  p 炮  b 卒

（帅/将取 K 是为了不和仕/士的 S 冲突。）
"""

EMPTY = '.'
RED, BLACK = 0, 1
FILES, RANKS = 9, 10
N_SQ = FILES * RANKS

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))
HORSE_STEPS = ((1, 2), (2, 1), (2, -1), (1, -2),
               (-1, -2), (-2, -1), (-2, 1), (-1, 2))
ELEPHANT_STEPS = ((2, 2), (2, -2), (-2, 2), (-2, -2))
ADVISOR_STEPS = ((1, 1), (1, -1), (-1, 1), (-1, -1))

START_FEN = 'cmxsksxmc/9/1p5p1/b1b1b1b1b/9/9/B1B1B1B1B/1P5P1/9/CMXSKSXMC w'

# 棋子中文名，渲染和记谱共用
CN_NAME = {
    'K': '帅', 'S': '仕', 'X': '相', 'M': '马', 'C': '车', 'P': '炮', 'B': '兵',
    'k': '将', 's': '士', 'x': '象', 'm': '马', 'c': '车', 'p': '炮', 'b': '卒',
}


def sq(f, r):
    return r * 9 + f


def file_of(idx):
    return idx % 9


def rank_of(idx):
    return idx // 9


def on_board(f, r):
    return 0 <= f < 9 and 0 <= r < 10


def is_red(ch):
    return ch != EMPTY and ch.isupper()


def is_black(ch):
    return ch != EMPTY and ch.islower()


def side_of(ch):
    return RED if ch.isupper() else BLACK


def in_palace(f, r, side):
    if not 3 <= f <= 5:
        return False
    return 0 <= r <= 2 if side == RED else 7 <= r <= 9


def iccs(idx):
    """idx -> 'a0' 这样的 ICCS 坐标。"""
    return chr(ord('a') + idx % 9) + str(idx // 9)


def parse_sq(s):
    """'a0' -> idx。大小写不敏感。"""
    s = s.strip().lower()
    if len(s) != 2:
        raise ValueError('invalid square %r: expected two characters like a0..i9' % s)
    f = ord(s[0]) - ord('a')
    r = ord(s[1]) - ord('0')
    if not on_board(f, r):
        raise ValueError('invalid square %r: out of range (a0..i9)' % s)
    return sq(f, r)


def parse_move(s):
    """'h2e2' / 'h2-e2' / 'h2 e2' -> (from, to)。"""
    t = s.replace('-', '').replace(' ', '').lower()
    if len(t) != 4:
        raise ValueError('invalid move %r: expected four characters like h2e2' % s)
    return parse_sq(t[:2]), parse_sq(t[2:])


def from_fen(fen):
    rows = fen.strip().split()[0].split('/')
    if len(rows) != 10:
        raise ValueError('FEN 要有 10 行，实际 %d 行' % len(rows))
    board = [EMPTY] * N_SQ
    for i, row in enumerate(rows):
        rank = 9 - i          # FEN 第一行是 rank 9
        f = 0
        for ch in row:
            if ch.isdigit():
                f += int(ch)
            elif ch in CN_NAME:
                if not 0 <= f < 9:
                    raise ValueError('FEN 第 %d 行超宽' % (i + 1))
                board[sq(f, rank)] = ch
                f += 1
            else:
                raise ValueError('FEN 里有不认识的字符：' + ch)
        if f != 9:
            raise ValueError('FEN 第 %d 行宽度是 %d，应为 9' % (i + 1, f))
    return board


def to_fen(board, side=RED):
    rows = []
    for rank in range(9, -1, -1):
        line = ''
        empty = 0
        for f in range(9):
            ch = board[sq(f, rank)]
            if ch == EMPTY:
                empty += 1
            else:
                if empty:
                    line += str(empty)
                    empty = 0
                line += ch
        if empty:
            line += str(empty)
        rows.append(line)
    return '/'.join(rows) + (' w' if side == RED else ' b')


def start_board():
    return from_fen(START_FEN)


def make(board, mv):
    """走一步，返回 (被吃子, 移动的棋子)，供 unmake 复原。"""
    a, b = mv
    cap = board[b]
    piece = board[a]
    board[b] = piece
    board[a] = EMPTY
    return cap, piece


def unmake(board, mv, cap, piece):
    a, b = mv
    board[a] = piece
    board[b] = cap


def find_king(board, side):
    target = 'K' if side == RED else 'k'
    for i in range(N_SQ):
        if board[i] == target:
            return i
    return -1


def in_check(board, side):
    """side 这一方的将是否正被攻击（含将帅照面）。"""
    k = find_king(board, side)
    if k < 0:
        return True
    kf, kr = k % 9, k // 9
    enemy_is_red = (side == BLACK)

    # 车 / 炮 / 照面：沿四条直线，第一个子决定是不是车或对方将，
    # 第二个子才可能是炮（炮必须隔一个子吃）。
    for df, dr in DIRS:
        f, r = kf + df, kr + dr
        first = None
        while 0 <= f < 9 and 0 <= r < 10:
            ch = board[r * 9 + f]
            if ch != EMPTY:
                if first is None:
                    first = ch
                    if ch.isupper() == enemy_is_red:
                        u = ch.upper()
                        if u == 'C':
                            return True
                        if u == 'K' and df == 0:
                            return True
                else:
                    if ch.isupper() == enemy_is_red and ch.upper() == 'P':
                        return True
                    break
            f += df
            r += dr

    # 马：反向查八个马位，再验马腿
    for df, dr in HORSE_STEPS:
        nf, nr = kf + df, kr + dr
        if not on_board(nf, nr):
            continue
        ch = board[nr * 9 + nf]
        if ch == EMPTY or ch.upper() != 'M' or ch.isupper() != enemy_is_red:
            continue
        if abs(df) == 2:
            lf, lr = nf - df // 2, nr
        else:
            lf, lr = nf, nr - dr // 2
        if board[lr * 9 + lf] == EMPTY:
            return True

    # 兵 / 卒
    if enemy_is_red:
        if kr - 1 >= 0 and board[(kr - 1) * 9 + kf] == 'B':
            return True
        if kr >= 5:
            if kf - 1 >= 0 and board[kr * 9 + kf - 1] == 'B':
                return True
            if kf + 1 < 9 and board[kr * 9 + kf + 1] == 'B':
                return True
    else:
        if kr + 1 <= 9 and board[(kr + 1) * 9 + kf] == 'b':
            return True
        if kr <= 4:
            if kf - 1 >= 0 and board[kr * 9 + kf - 1] == 'b':
                return True
            if kf + 1 < 9 and board[kr * 9 + kf + 1] == 'b':
                return True

    return False
