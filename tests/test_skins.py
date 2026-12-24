"""python 皮肤测试：DataFrame 输出、pandas 风格命令、颜色开关。

    python tests/test_skins.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xq.board import parse_move
from xq.game import Game
from xq import skins

FAILED = []


def check(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        FAILED.append(msg)


def test_df():
    g = Game()
    txt = skins.show(('df',), g, color=False)
    lines = txt.splitlines()
    check(len(lines) == 11, 'df = 10 行 + 底部横轴，实际 %d 行' % len(lines))
    check(lines[-1].split() == list('abcdefghi'), '横轴 a-i 显示在下方')
    check(lines[0].split()[0] == '9' and lines[-2].split()[0] == '0',
          '行索引从 9 到 0')
    check('C' in lines[-2] and 'K' in lines[-2], '红方底线完整（红在下）')
    check('c' in lines[0] and 'k' in lines[0], '黑方底线完整（黑在上）')


def test_orientation():
    from xq.board import start_board, RED, BLACK
    from xq.render import render
    board = start_board()

    # 红方视角：红在下、黑在上，横轴 a-i
    txt = render(board, RED, color=False, ascii_mode=True, bottom=RED)
    lines = txt.splitlines()
    check(lines[0].startswith('   \u250c'),
          '红方视角：顶行是棋盘上框，横轴不画在上方')
    check(lines[-1].split() == list('abcdefghi'), '红方视角：横轴 a-i 在下方')
    top = lines[1].replace('\u2502', ' ').split()
    bot = lines[-3].replace('\u2502', ' ').split()
    check(top == ['9', 'c', 'm', 'x', 's', 'k', 's', 'x', 'm', 'c'],
          '红方视角：黑方底线在上方')
    check(bot == ['0', 'C', 'M', 'X', 'S', 'K', 'S', 'X', 'M', 'C'],
          '红方视角：红方底线在下方')

    # 黑方视角：棋盘旋转 180°，黑在下、红在上，横轴 i-a
    txt = render(board, RED, color=False, ascii_mode=True, bottom=BLACK)
    lines = txt.splitlines()
    check(lines[-1].split() == list('ihgfedcba'), '黑方视角：横轴 i-a 在下方')
    top = lines[1].replace('\u2502', ' ').split()
    bot = lines[-3].replace('\u2502', ' ').split()
    check(top == ['0', 'C', 'M', 'X', 'S', 'K', 'S', 'X', 'M', 'C'],
          '黑方视角：红方底线在上方')
    check(bot == ['9', 'c', 'm', 'x', 's', 'k', 's', 'x', 'm', 'c'],
          '黑方视角：黑方底线在下方')

    # 选中格高亮跟着旋转：b2 的红炮在黑方视角里是第 3 行（rank 2）
    txt = render(board, RED, sel=2 * 9 + 1, color=True, ascii_mode=True,
                 bottom=BLACK)
    lines = txt.splitlines()
    check('\033[7m\033[91mP ' in lines[5] and lines[5].count('\033[7m') == 1,
          '黑方视角：选中 b2 高亮在正确格子')


def test_df_black():
    from xq.board import BLACK
    g = Game()
    txt = skins.show(('df',), g, color=False, bottom=BLACK)
    lines = txt.splitlines()
    check(len(lines) == 11, '黑方视角 df 仍是 10 行 + 底部横轴')
    check(lines[-1].split() == list('ihgfedcba'), '黑方视角 df 横轴 i-a 在下方')
    check(lines[0].split()[0] == '0' and lines[-2].split()[0] == '9',
          '黑方视角 df 行索引从 0 到 9')
    check('C' in lines[0] and 'K' in lines[0], '黑方视角 df 红方在上方')
    check('c' in lines[-2] and 'k' in lines[-2], '黑方视角 df 黑方在下方')


def test_loc_col_at():
    g = Game()
    loc = skins.show(('loc', 2), g, color=False)
    check('Name: 2' in loc and 'P' in loc, 'loc[2] 含 b 列和炮 P')
    col = skins.show(('col', 'e'), g, color=False)
    check('Name: e' in col and 'k' in col and 'K' in col, 'col e 含双方将帅')
    at = skins.show(('at', 2, 'b'), g, color=False)
    check(at == "'P'", "at(2,b) 返回 'P'")


def test_letters():
    from xq.board import CN_NAME, start_board
    check(CN_NAME['P'] == '炮' and CN_NAME['p'] == '炮', '炮用 P/p')
    check(CN_NAME['B'] == '兵' and CN_NAME['b'] == '卒', '兵/卒用 B/b')
    check(all(k in CN_NAME for k in 'KSXMCPBksxmcpb'), '棋子字母表完整')
    b = start_board()
    check(''.join(b[0:9]) == 'CMXSKSXMC', '红方底线字母 CMXSKSXMC')
    check(''.join(b[81:90]) == 'cmxsksxmc', '黑方底线字母 cmxsksxmc')


def test_select_highlight():
    from xq.board import parse_sq, RED, BLACK
    g = Game()
    sel = parse_sq('b2')
    targets = g.moves_from(sel)
    sess = skins.Session()
    txt = skins.render_frame(g, None, color=True, session=sess,
                             bottom=RED, sel=sel, targets=targets)
    check(txt is not None and '[7m' in txt, 'python 皮肤：选中棋子反色高亮')
    check('[38;5;78m*[0m' in txt, 'python 皮肤：可走空位打点显示')
    check(skins.render_frame(g, None, color=True, session=sess,
                             bottom=RED, sel=sel, targets=targets) is None,
          'python 皮肤：选中状态没变不重复出图')
    txt2 = skins.render_frame(g, None, color=True, session=sess,
                              bottom=RED, sel=None, targets=None)
    check(txt2 is not None and '[7m' not in txt2, 'python 皮肤：取消选中后重画去掉高亮')
    sess_b = skins.Session()
    txt3 = skins.render_frame(g, None, color=True, session=sess_b,
                              bottom=BLACK, sel=sel, targets=targets)
    check('[7m' in txt3 and '[38;5;78m*[0m' in txt3,
          'python 皮肤：黑方视角选中/打点同样显示')


def test_error_text():
    t = skins.error_text('illegal move: h2e5')
    check('Traceback (most recent call last):' in t
          and 'File "<stdin>", line 1, in <module>' in t
          and 'ValueError: illegal move: h2e5' in t,
          '错误输出是 Python traceback 风格')


def test_pieces():
    g = Game()
    p = skins.show(('pieces', None), g, color=False)
    check('32 rows' in p, '初始局面 32 个棋子')
    pr = skins.show(('pieces', 'r'), g, color=False)
    check('16 rows' in pr, '红方 16 子')
    pb = skins.show(('pieces', 'b'), g, color=False)
    check('16 rows' in pb, '黑方 16 子')


def test_info_hist():
    g = Game()
    info = skins.show(('info',), g, color=False)
    check('10 entries' in info and '9 columns' in info, 'info 结构')
    g.push(parse_move('h2e2'))
    hist = skins.show(('hist',), g, color=False)
    check('h2e2' in hist, 'hist 含走子')
    head = skins.show(('head', 1), g, color=False)
    check('1 rows' in head, 'head(1) 只 1 行')


def test_color():
    g = Game()
    plain = skins.show(('df',), g, color=False)
    colored = skins.show(('df',), g, color=True)
    check('\033[' not in plain, 'color=False 没有转义序列')
    check('\033[38;5;203m' in colored, '红方棋子有颜色')
    check('\033[38;5;110m' in colored, '黑方棋子有颜色')
    check('\033[38;5;114m' in skins.prompt(True), '提示符有颜色')
    check('\033[' not in skins.prompt(False), '提示符 color=False 无色')


def test_parse():
    from xq.commands import _parse_view
    cases = [
        ('df', ('df',)),
        ('g.df', ('df',)),
        ('g.loc[2]', ('loc', 2)),
        ('loc 2', ('loc', 2)),
        ('g["e"]', ('col', 'e')),
        ('g.e', ('col', 'e')),
        ('col e', ('col', 'e')),
        ('g.loc[2,"e"]', ('at', 2, 'e')),
        ('at 2 e', ('at', 2, 'e')),
        ('g.pieces()', ('pieces', None)),
        ('g.pieces("r")', ('pieces', 'r')),
        ('g.info()', ('info',)),
        ('g.hist()', ('hist',)),
        ('g.head(3)', ('head', 3)),
        ('g.shape', ('shape',)),
    ]
    for text, want in cases:
        got = _parse_view(text)
        check(got == want, 'parse %-14s -> %s' % (text, got))


def main():
    print('python 皮肤测试')
    test_df()
    test_df_black()
    test_orientation()
    test_letters()
    test_select_highlight()
    test_error_text()
    test_loc_col_at()
    test_pieces()
    test_info_hist()
    test_color()
    test_parse()
    print()
    if FAILED:
        print('%d 项失败' % len(FAILED))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
