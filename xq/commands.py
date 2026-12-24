"""输入解析：pandas 风格查看命令 + 走子/本地命令。

main.py 的本地对局和联机客户端共用这里的解析，
所以两边能敲的命令完全一致。
"""

import re

from .board import parse_sq
from .notation import parse as parse_cn


def _parse_view(low):
    """pandas 风格的查看命令。"""
    if low in ('df', 'g', 'g.df', 'g.grid', 'board', 'grid'):
        return ('df',)
    m = re.match(r"^(?:g\.|df\.)?loc\[(\d)(?:\s*,\s*['\"]?([a-i])['\"]?)?\]$", low)
    if m:
        if m.group(2):
            return ('at', int(m.group(1)), m.group(2))
        return ('loc', int(m.group(1)))
    m = re.match(r"^(?:g\.?|df\.?)?\[['\"]?([a-i])['\"]?\]$", low)
    if m:
        return ('col', m.group(1))
    m = re.match(r"^(?:g|df)\.([a-i])$", low)
    if m:
        return ('col', m.group(1))
    if low in ('pieces', 'pieces()', 'g.pieces', 'g.pieces()'):
        return ('pieces', None)
    m = re.match(r"^(?:g\.)?pieces\(\s*['\"]?([rb])['\"]?\s*\)$", low)
    if m:
        return ('pieces', m.group(1))
    m = re.match(r"^(?:g\.)?pieces\s+([rb])$", low)
    if m:
        return ('pieces', m.group(1))
    m = re.match(r"^(?:g\.)?info\(\)$", low)
    if m:
        return ('info',)
    m = re.match(r"^(?:g\.)?hist\(\)$", low)
    if m:
        return ('hist',)
    m = re.match(r"^(?:g\.)?head\((\d+)\)$", low)
    if m:
        return ('head', int(m.group(1)))
    if low in ('shape', 'g.shape'):
        return ('shape',)
    m = re.match(r"^loc\s+(\d)$", low)
    if m:
        return ('loc', int(m.group(1)))
    m = re.match(r"^col\s+([a-i])$", low)
    if m:
        return ('col', m.group(1))
    m = re.match(r"^at\s+(\d)\s+([a-i])$", low)
    if m:
        return ('at', int(m.group(1)), m.group(2))
    m = re.match(r"^head\s+(\d+)$", low)
    if m:
        return ('head', int(m.group(1)))
    if low == 'pieces':
        return ('pieces', None)
    if low == 'info':
        return ('info',)
    if low == 'hist':
        return ('hist',)
    if low == 'shape':
        return ('shape',)
    return None


def parse_input(line, game):
    s = line.strip()
    if not s:
        return ('noop',)
    low = s.lower()

    if low in ('q', 'quit', 'exit'):
        return ('quit',)
    if low in ('u', 'undo'):
        return ('undo',)
    if low in ('n', 'new'):
        return ('new',)
    if low in ('?', 'help', '规则'):
        return ('help',)
    if low in ('h', 'hint', '提示'):
        return ('hint',)
    if low in ('moves', 'm', 'ls', '着法', '合法着法'):
        return ('moves',)
    if low in ('f', 'fen'):
        return ('fen',)
    if low == 'reveal':
        return ('reveal',)
    if low == 'redraw':
        return ('redraw',)
    if low == 'skin' or low.startswith('skin '):
        parts = s.split()
        return ('skin', parts[1].lower() if len(parts) > 1 else None)
    v = _parse_view(low)
    if v is not None:
        return ('view', v)

    m = re.match(r'^(?:mv\s+)?([a-i][0-9])[\s,\-]+([a-i][0-9])$', low)
    if m:
        return ('move', (parse_sq(m.group(1)), parse_sq(m.group(2))))
    m = re.match(r'^(?:mv\s+)?([a-i][0-9])([a-i][0-9])$', low)
    if m:
        return ('move', (parse_sq(m.group(1)), parse_sq(m.group(2))))
    m = re.match(r'^([a-i][0-9])$', low)
    if m:
        return ('coord', parse_sq(m.group(1)))
    if s.isdigit():
        return ('num', int(s))

    try:
        return ('move', parse_cn(s, game.board, game.side))
    except Exception as e:
        return ('err', str(e))
