"""Python 控制台皮肤（默认）。

棋盘用 pandas DataFrame 风格输出，带 ANSI 256 色，横轴 a-i 在下方
（bottom=BLACK 时棋盘旋转 180°：黑在下、红在上，横轴变成 i-a）：

    >>> g.df
     9   r  n  b  a  k  a  b  n  r
     8   .  .  .  .  .  .  .  .  .
     7   .  c  .  .  .  .  .  c  .
     ...
     0   R  N  B  A  K  A  B  N  R
        a  b  c  d  e  f  g  h  i

查看命令（在 >>> 提示符下直接敲）：

    g.df / df              整盘
    g.loc[2] / loc 2       某一行
    g['e'] / col e         某一列
    g.loc[2,'e'] / at 2 e  单格
    g.pieces() / pieces    棋子清单（可加 r / b）
    g.info() / info        棋盘结构
    g.hist() / hist        着法历史
    g.head(5) / head 5     最近 5 步
    g.shape                维度
"""

from unicodedata import east_asian_width

from .board import RED, BLACK, CN_NAME, iccs, in_check

SKIN_LIST = ['python', 'term']
DEFAULT_SKIN = 'python'

PALETTE = {
    'prompt': 114,   # 绿
    'red': 203,      # 红方棋子
    'black': 110,    # 黑方棋子
    'dim': 240,      # 空位 / 次要
    'str': 179,      # 字符串
    'num': 150,      # 数字
    'key': 141,      # 关键字 / 类名
    'ok': 78,        # True / 通过
}

COLS = 'abcdefghi'


def paint(key, text, color=True):
    if not color:
        return text
    return '\033[38;5;%dm%s\033[0m' % (PALETTE[key], text)


def prompt(color=True):
    return paint('prompt', '>>> ', color)


def _w(s):
    w = 0
    for ch in s:
        w += 2 if east_asian_width(ch) in 'WF' else 1
    return w


def _pad(s, width):
    return s + ' ' * max(0, width - _w(s))


def _rpad(s, width):
    return ' ' * max(0, width - _w(s)) + s


def _rows(board, bottom=RED):
    """按视角取 10 行字符：bottom=RED 红在下（rank 9 在最上），BLACK 旋转 180°。"""
    if bottom == BLACK:
        return [''.join(board[rank * 9 + f] for f in range(8, -1, -1))
                for rank in range(10)]
    return [''.join(board[rank * 9 + f] for f in range(9))
            for rank in range(9, -1, -1)]


def _cell(ch, color=True):
    if ch == '.':
        return paint('dim', '.', color)
    return paint('red' if ch.isupper() else 'black', ch, color)


def _cn(ch, color=True):
    name = CN_NAME[ch]
    return paint('red' if ch.isupper() else 'black', name, color)


# ------------------------------------------------------------------ #
# DataFrame 风格的各张表
# ------------------------------------------------------------------ #

def render_df(grid, color=True, bottom=RED):
    if bottom == BLACK:
        ranks = list(range(10))
        cols = COLS[::-1]
    else:
        ranks = list(range(9, -1, -1))
        cols = COLS
    out = []
    for i, row in enumerate(grid):
        out.append(' %d  ' % ranks[i] + ''.join('  ' + _cell(ch, color) for ch in row))
    out.append('    ' + ''.join('  ' + paint('dim', c, color) for c in cols))
    return '\n'.join(out)


def render_loc(grid, rank, color=True):
    row = grid[9 - rank]
    out = []
    for f, ch in enumerate(row):
        out.append('%-4s %s' % (COLS[f], _cell(ch, color)))
    out.append('Name: %s, dtype: object' % paint('num', rank, color))
    return '\n'.join(out)


def render_col(grid, col, color=True):
    f = COLS.index(col)
    out = []
    for i, row in enumerate(grid):
        out.append('%-4d %s' % (9 - i, _cell(row[f], color)))
    out.append('Name: %s, dtype: object' % paint('str', col, color))
    return '\n'.join(out)


def render_at(grid, rank, col, color=True):
    ch = grid[9 - rank][COLS.index(col)]
    if ch == '.':
        return paint('dim', "'.'", color)
    return paint('red' if ch.isupper() else 'black', "'%s'" % ch, color)


def render_pieces(grid, side_filter=None, color=True):
    rows = []
    for i, row in enumerate(grid):
        rank = 9 - i
        for f, ch in enumerate(row):
            if ch == '.':
                continue
            side = 'r' if ch.isupper() else 'b'
            if side_filter and side != side_filter:
                continue
            rows.append((side, ch, f, rank))
    out = ['  %s %s %s %s %s' % (
        _rpad('side', 4), _pad('piece', 5), _rpad('file', 4),
        _rpad('rank', 4), 'pos')]
    for idx, (side, ch, f, rank) in enumerate(rows):
        out.append('%2d  %s %s %s %s %s' % (
            idx,
            paint('red' if side == 'r' else 'black', side, color),
            _cn(ch, color) + ' ' * max(0, 4 - _w(CN_NAME[ch])),
            COLS[f] + ' ' * 3,
            str(rank) + ' ' * 3,
            iccs(rank * 9 + f)))
    out.append('%d rows' % len(rows))
    return '\n'.join(out)


def render_info(grid, color=True):
    out = [paint('key', "<class 'xq.game.Game'>", color)]
    out.append('Index: 10 entries, 9 to 0')
    out.append('Data columns (total 9 columns):')
    out.append(' #   Column  Non-Null Count  Dtype')
    for i, c in enumerate(COLS):
        out.append(' %d   %-7s 10 non-null     object' % (i, c))
    out.append('dtypes: object(9)')
    return '\n'.join(out)


def render_hist(history, color=True, n=None):
    recs = history if n is None else history[-n:]
    out = ['  ply side  move   piece  capture']
    for i, rec in enumerate(recs):
        mv = iccs(rec['mv'][0]) + iccs(rec['mv'][1])
        side = 'r' if rec['side'] == RED else 'b'
        cap = rec['cap']
        cap_s = 'None' if cap == '.' else cap
        out.append('%5d %4s %5s %7s %8s' % (
            i + 1, paint('red' if side == 'r' else 'black', side, color),
            paint('str', mv, color), rec['piece'], cap_s))
    out.append('%d rows' % len(recs))
    return '\n'.join(out)


# ------------------------------------------------------------------ #
# 命令分发
# ------------------------------------------------------------------ #

def show(cmd, game, color=True, bottom=RED):
    kind = cmd[0]
    if kind == 'df':
        return render_df(_rows(game.board, bottom), color, bottom)
    grid = _rows(game.board)
    if kind == 'loc':
        return render_loc(grid, cmd[1], color)
    if kind == 'col':
        return render_col(grid, cmd[1], color)
    if kind == 'at':
        return render_at(grid, cmd[1], cmd[2], color)
    if kind == 'pieces':
        return render_pieces(grid, cmd[1], color)
    if kind == 'info':
        return render_info(grid, color)
    if kind == 'hist':
        return render_hist(game.history, color)
    if kind == 'head':
        return render_hist(game.history, color, cmd[1])
    if kind == 'shape':
        return paint('str', '(10, 9)', color)
    return ''


# ------------------------------------------------------------------ #
# 每帧输出
# ------------------------------------------------------------------ #

class Session:
    def __init__(self):
        self.started = False
        self.last_ply = -1

    def reset(self):
        self.started = False
        self.last_ply = -1


def render_frame(game, last, color=True, session=None, bottom=RED):
    """走子后自动输出：Move(...) + 整盘 DataFrame（按 bottom 的视角）。"""
    if session is not None and session.last_ply == len(game.history):
        return None
    grid = _rows(game.board, bottom)
    out = []
    if session is not None and not session.started:
        out.append(prompt(color) + 'import xq')
        out.append(prompt(color) + 'g = xq.Game()')
        out.append(prompt(color) + 'g.df')
        session.started = True
    else:
        mv = (iccs(last[0]) + iccs(last[1])) if last else '?'
        out.append(prompt(color) + "g.move('%s')" % mv)
        turn = 'r' if game.side == RED else 'b'
        check = in_check(game.board, game.side)
        out.append("Move(from_='%s', to_='%s', turn='%s', ply=%d, check=%s)" % (
            iccs(last[0]), iccs(last[1]), turn, len(game.history),
            str(check).lower()))
        out.append(prompt(color) + 'g.df')
    out.append(render_df(grid, color, bottom))
    if session is not None:
        session.last_ply = len(game.history)
    return '\n'.join(out)


def message(skin, text):
    if any(ord(c) > 126 for c in text):
        return ''
    return '# ' + text


def help_text(color=True):
    lines = [
        'g.df                 整盘（pandas 风格）',
        "g.loc[2] / loc 2     看第 2 行",
        "g['e'] / col e       看 e 列",
        "g.loc[2,'e']         看单格",
        'g.pieces() / pieces  棋子清单（可加 r / b）',
        'g.info()             棋盘结构',
        'g.hist()             着法历史',
        'g.head(5)            最近 5 步',
        'g.shape              维度',
        'h2e2 / 炮二平五       走子',
    ]
    return '\n'.join('# ' + l for l in lines)
