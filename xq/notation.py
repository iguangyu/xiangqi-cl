"""中文记谱：解析与生成。

列号规则（两方都是从自己右手边数起）：

    红方  一..九  ->  file 8..0     num = 9 - file
    黑方  1..9    ->  file 0..8     num = file + 1

所以同一个 file，红黑两方的列号加起来正好是 10。
"""

import re

from .board import EMPTY, CN_NAME, RED, file_of, rank_of
from .moves import gen

NAME2TYPE = {
    '帅': 'K', '将': 'K', '仕': 'S', '士': 'S', '相': 'X', '象': 'X',
    '马': 'M', '馬': 'M', '车': 'C', '車': 'C', '炮': 'P', '砲': 'P',
    '兵': 'B', '卒': 'B',
}
CN_DIGIT = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
            '六': 6, '七': 7, '八': 8, '九': 9}
CN_CHARS = '一二三四五六七八九'
STRAIGHT = 'CPKB'          # 车/炮/帅/兵：进/退 报步数的兵种


def file_num(idx, side):
    f = file_of(idx)
    return 9 - f if side == RED else f + 1


def num_to_file(n, side):
    return 9 - n if side == RED else n - 1


def num_str(n, side):
    return CN_CHARS[n - 1] if side == RED else str(n)


def _read_num(s):
    if s in CN_DIGIT:
        return CN_DIGIT[s]
    if s.isdigit() and 1 <= int(s) <= 9:
        return int(s)
    raise ValueError('invalid number %r in notation' % s)


def parse(text, board, side):
    """把「炮二平五」解析成 (from, to)。解析不出唯一着法就抛错。"""
    t = re.sub(r'\s+', '', text)
    if len(t) != 4:
        raise ValueError('invalid notation %r: expected 4 characters' % text)

    name_cn, start_cn, act, val_cn = t[0], t[1], t[2], t[3]
    if name_cn not in NAME2TYPE:
        raise ValueError('invalid notation %r: unknown piece %r' % (text, name_cn))
    if act not in ('进', '退', '平'):
        raise ValueError('invalid notation %r: unknown action %r' % (text, act))

    ptype = NAME2TYPE[name_cn]
    start_num = _read_num(start_cn)
    val = _read_num(val_cn)
    red = (side == RED)

    cands = []
    for i in range(90):
        ch = board[i]
        if ch == EMPTY or ch.upper() != ptype or ch.isupper() != red:
            continue
        if file_num(i, side) == start_num:
            cands.append(i)

    if not cands:
        raise ValueError('illegal move: no matching piece for notation %r' % text)
    if len(cands) > 1:
        raise ValueError('ambiguous notation %r: two pieces on the same file, '
                         'use ICCS like h2e2' % text)

    a = cands[0]
    af, ar = file_of(a), rank_of(a)
    hits = []
    for mv in gen(board, side):
        if mv[0] != a:
            continue
        b = mv[1]
        bf, br = file_of(b), rank_of(b)
        if act == '平':
            if br == ar and bf == num_to_file(val, side):
                hits.append(mv)
        else:
            forward = (br > ar) if red else (br < ar)
            if act == '退':
                forward = not forward
            if not forward:
                continue
            if ptype in STRAIGHT:
                if bf == af and abs(br - ar) == val:
                    hits.append(mv)
            else:
                if bf == num_to_file(val, side):
                    hits.append(mv)

    if not hits:
        raise ValueError('illegal move: notation %r matches no legal move' % t)
    if len(hits) > 1:
        raise ValueError('ambiguous notation %r: matches several moves, '
                         'use ICCS like h2e2' % t)
    return hits[0]


def to_cn(board, mv, side):
    """把一步棋写成中文记谱。必须在走子之前调用。"""
    a, b = mv
    ch = board[a]
    af, ar = file_of(a), rank_of(a)
    bf, br = file_of(b), rank_of(b)
    name = CN_NAME[ch]
    start = num_str(file_num(a, side), side)

    if ar == br:
        return name + start + '平' + num_str(file_num(b, side), side)

    forward = (br > ar) if side == RED else (br < ar)
    act = '进' if forward else '退'
    if ch.upper() in STRAIGHT:
        return name + start + act + num_str(abs(br - ar), side)
    return name + start + act + num_str(file_num(b, side), side)
