"""终端棋盘渲染。

每格固定 2 列：中文棋子正好占 2 列，ASCII 模式用 "R " 补齐。
整盘宽度 31 列，不会撑破普通终端。

ANSI 转义只影响字符串长度，不影响显示宽度，所以拼接时不做 len() 对齐 ——
每个格子自己保证显示 2 列就够了。
"""

import sys

from .board import EMPTY, CN_NAME, FILES, RANKS, RED, BLACK

TOP = '   \u250c' + '\u2500\u2500\u252c' * 8 + '\u2500\u2500\u2510'
MID = '   \u251c' + '\u2500\u2500\u253c' * 8 + '\u2500\u2500\u2524'
BOT = '   \u2514' + '\u2500\u2500\u2534' * 8 + '\u2500\u2500\u2518'


def unicode_ok():
    """终端编码能不能输出中文。不能就退回 ASCII 棋子。"""
    enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
    try:
        '车'.encode(enc)
        return True
    except Exception:
        return False


def _paint(ch, red, color):
    if not color:
        return CN_NAME[ch]
    return ('\033[91m' if red else '\033[34m') + CN_NAME[ch] + '\033[0m'


def render(board, side=RED, sel=None, targets=None, last=None,
           ascii_mode=False, color=True, bottom=RED):
    """画一屏。

    sel      当前选中的格子（反色）
    targets  可落子格子的集合（打点）
    last     上一步的 (from, to)，起终点加下划线
    bottom   谁的视角在下：RED（默认，红在下）/ BLACK（黑在下，棋盘旋转 180°）
    """
    INV = '\033[7m' if color else ''
    UND = '\033[4m' if color else ''
    GRN = '\033[32m' if color else ''
    Z = '\033[0m' if color else ''
    target_set = set(targets or ())

    def cell(i):
        ch = board[i]
        if ch == EMPTY:
            txt = GRN + '. ' + Z if i in target_set else '  '
        elif ascii_mode:
            txt = (ch + ' ')
            if color:
                txt = ('\033[91m' if ch.isupper() else '\033[34m') + txt + Z
        else:
            txt = _paint(ch, ch.isupper(), color)
        if sel == i:
            txt = INV + txt + Z
        elif last and i in last:
            txt = UND + txt + Z
        return txt

    flip = (bottom == BLACK)
    files = list(range(FILES - 1, -1, -1)) if flip else list(range(FILES))
    ranks = list(range(RANKS)) if flip else list(range(RANKS - 1, -1, -1))

    out = []
    out.append(TOP)
    for ri, rank in enumerate(ranks):
        cells = [cell(rank * FILES + f) for f in files]
        out.append(' %d \u2502' % rank + '\u2502'.join(cells) + '\u2502')
        if ri < len(ranks) - 1:
            out.append(MID)
    out.append(BOT)
    out.append('    ' + '  '.join('abcdefghi'[f] for f in files))
    return '\n'.join(out)
