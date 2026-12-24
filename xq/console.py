"""控制台公共工具：编码/ANSI 初始化、清屏、画一屏。

本地对局（main.py）和联机客户端共用，保证两种模式画面一致。
"""

import os
import sys

from . import skins
from .board import RED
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


def draw(game, opts, last=None, note='', sel=None, targets=None, sess=None,
         raw_note=False, bottom=RED):
    """画一屏。raw_note=True 时 python 皮肤也把提示打成 # 注释（联机通知用）。

    bottom 是视角：RED 红在下（默认），BLACK 黑在下（棋盘旋转 180°）。
    """
    if opts.skin != 'term':
        text = skins.render_frame(game, last, opts.color, sess, bottom=bottom)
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
