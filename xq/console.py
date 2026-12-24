"""控制台公共工具：编码/ANSI 初始化、清屏、画一屏。

本地对局（main.py）和联机客户端共用，保证两种模式画面一致。
"""

import os
import sys

from unicodedata import east_asian_width

from . import skins
from .board import RED, iccs
from .notation import to_cn
from .render import render


def enable_ansi():
    if os.name != 'nt':
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetConsoleMode(k.GetStdHandle(-11), 7)
    except Exception:
        pass


def force_utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            enc = (s.encoding or '').lower().replace('-', '')
            if enc not in ('utf8', 'utf8mb4'):
                s.reconfigure(encoding='utf-8')
        except Exception:
            pass


def clear():
    if not sys.stdout.isatty():
        print()
        return
    sys.stdout.write('\033[2J\033[H')
    sys.stdout.flush()


# ------------------------------------------------------------------ #
# 合法着法列表（编号选择走法用）
# ------------------------------------------------------------------ #

def _pad_cn(s, width):
    w = sum(2 if east_asian_width(c) in 'WF' else 1 for c in s)
    return s + ' ' * max(0, width - w)


def sorted_moves(game):
    """当前一方的全部合法着法，按 (起点, 终点) 排序，编号从 1 开始。"""
    return sorted(game.legal(), key=lambda mv: (mv[0], mv[1]))


def sorted_targets(game, sel):
    """选中棋子 sel 的全部合法目标格，按格子编号排序。"""
    return sorted(game.moves_from(sel))


def move_line(game, num, mv):
    cn = to_cn(game.board, mv, game.side)
    return ' %2d  %s  %s' % (num, _pad_cn(cn, 10), iccs(mv[0]) + iccs(mv[1]))


def format_moves(game, moves=None):
    """把合法着法排成编号表格，返回行列表。"""
    if moves is None:
        moves = sorted_moves(game)
    lines = ['  #  move      iccs']
    for i, mv in enumerate(moves, 1):
        lines.append(move_line(game, i, mv))
    lines.append('%d rows' % len(moves))
    return lines


def format_candidates(game, moves, nums):
    """只列出全局编号为 nums 的几个候选着法。"""
    return [move_line(game, n, moves[n - 1]) for n in nums]


def targets_text(game, sel):
    """选中棋子后可走目标的编号文字：'1=b1 2=c2 ...'。"""
    tg = sorted_targets(game, sel)
    return ' '.join('%d=%s' % (i, iccs(t)) for i, t in enumerate(tg, 1))


def draw(game, opts, last=None, note='', sel=None, targets=None, sess=None,
         raw_note=False, bottom=RED):
    """画一屏。raw_note=True 时 python 皮肤也把提示打成 # 注释（联机通知用）。

    bottom 是视角：RED 红在下（默认），BLACK 黑在下（棋盘旋转 180°）。
    """
    if opts.skin != 'term':
        text = skins.render_frame(game, last, opts.color, sess,
                                  bottom=bottom, sel=sel, targets=targets)
        if text:
            print(text)
        if note:
            msg = skins.message(opts.skin, note)
            if msg:
                print(msg)
            elif raw_note:
                print('# ' + note)
        return

    clear()
    print()
    print(render(game.board, game.side, sel, targets, last,
                 opts.ascii, not opts.no_color, bottom=bottom))
    print()
    print('  ' + game.status())
    if game.history:
        tail = game.history[-8:]
        print('  最近  ' + ' / '.join(rec['cn'] for rec in tail))
    if note:
        print()
        print('  ' + note)
    print()
