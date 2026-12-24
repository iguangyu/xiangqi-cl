"""命令行交互回归测试：除 q / quit 外任何输入都不应报错退出。

    python tests/test_cli.py
"""

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'main.py')
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
FAILED = []


def check(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        FAILED.append(msg)


def run_cli(lines, *args):
    inp = '\n'.join(lines) + '\n'
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    base = [sys.executable, MAIN, '--depth', '2']
    if '--color' not in args:
        base.append('--no-color')
    return subprocess.run(
        base + list(args),
        input=inp, capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=60, cwd=ROOT, env=env)


def test_python_skin():
    lines = [
        'h2e2', 'n', 'u', 'h2e2', 'u', 'moves',
        'df', 'loc 2', 'col e', 'at 2 e', 'pieces', 'pieces r',
        'info', 'hist', 'head 3', 'shape', 'f', 'h',
        'reveal', 'redraw', 'skin', 'skin nope', 'skin term',
        'skin python', '?', 'q',
    ]
    p = run_cli(lines)
    out = p.stdout + p.stderr
    check(p.returncode == 0,
          'python 皮肤：所有命令跑完正常退出（returncode=%s）' % p.returncode)
    check('Traceback' not in out, 'python 皮肤：没有 Traceback')
    check(out.count('>>> import xq') >= 2, 'n 新开一局后重新输出初始棋盘')
    check('Move(' in out, '走子后仍正常输出 Move(...)')
    check('FEN' in out, 'f 打印 FEN 正常')
    check('炮二平五' in out and 'h2e2' in out and 'rows' in out,
          'moves 列出合法着法（记谱 + 坐标）')


def test_errors_and_select():
    lines = ['h2e2', 'e2', 'e2', 'a5', 'e9', 'e2e5', 'foobar', 'q']
    p = run_cli(lines, '--color')
    out = p.stdout + p.stderr
    check(p.returncode == 0,
          '错误场景：程序不退出（returncode=%s）' % p.returncode)
    check('Traceback (most recent call last):' in out,
          '走错棋打印 Python traceback 风格报错')
    check('ValueError: illegal move: e2e5' in out,
          '非法着法英文报错 illegal move')
    check('ValueError: no legal move to a5' in out,
          '无棋可到的目标格英文报错 no legal move')
    check('ValueError: no legal move to e9' in out,
          '无棋可吃的对方棋子英文报错 no legal move')
    check('ValueError: invalid notation' in out,
          '乱输命令英文报错 invalid notation')
    check('selected e2,' in out, '选中棋子提示 selected 与编号目标')
    check('1=' in out, '选中后列出编号目标')
    check('\033[7m' in out, '选中棋子反色高亮')
    check('*' in out, '可走点打点显示')


def test_shortcuts():
    from xq.board import parse_sq
    from xq.game import Game
    from xq.console import sorted_moves, sorted_targets

    g0 = Game()
    mvs = sorted_moves(g0)
    n_h2e2 = mvs.index((parse_sq('h2'), parse_sq('e2'))) + 1
    first = mvs[0]
    first_iccs = '%s%s' % (__import__('xq').board.iccs(first[0]),
                           __import__('xq').board.iccs(first[1]))
    b2_first = sorted_targets(g0, parse_sq('b2'))[0]
    b2_iccs = 'b2' + __import__('xq').board.iccs(b2_first)

    lines = ['moves', '1', 'n', 'a1', 'n', 'e2', str(n_h2e2),
             'n', 'b2', '1', 'n', '99', 'e5', 'q']
    p = run_cli(lines)
    out = p.stdout + p.stderr
    check(p.returncode == 0, '快捷走法：程序正常退出（returncode=%s）' % p.returncode)
    check("g.move('%s')" % first_iccs in out, 'moves 后敲编号走子')
    check(out.count("g.move('a0a1')") >= 2, '只敲目标格 a1：唯一着法直接走')
    check('multiple moves can reach e2:' in out, '只敲 e2：多个着法列出编号')
    check("g.move('h2e2')" in out, '歧义目标格后敲编号走子')
    check('selected b2,' in out and '1=' in out, '选中棋子后列出编号目标')
    check("g.move('%s')" % b2_iccs in out, '选中棋子后敲编号走子')
    check('ValueError: invalid move number: 99' in out, '编号越界英文报错')
    check('ValueError: no legal move to e5' in out, '无棋可到英文报错')


def test_term_skin():
    lines = ['h2e2', 'h', 'f', 'n', 'u', '?', '', 'q']
    p = run_cli(lines, '--skin', 'term')
    out = p.stdout + p.stderr
    check(p.returncode == 0,
          'term 皮肤：所有命令跑完正常退出（returncode=%s）' % p.returncode)
    check('Traceback' not in out, 'term 皮肤：没有 Traceback')
    check('建议' in out, 'term 皮肤：h 提示正常输出')
    check('FEN' in out, 'term 皮肤：f 打印 FEN 正常')
    check('回车继续' in out, 'term 皮肤：? 帮助后回车继续正常')


def test_quit():
    for word in ('q', 'quit', 'exit'):
        p = run_cli([word])
        out = p.stdout + p.stderr
        check(p.returncode == 0 and 'Traceback' not in out,
              '%s 正常退出' % word)


def main():
    print('命令行回归测试')
    test_python_skin()
    test_errors_and_select()
    test_shortcuts()
    test_term_skin()
    test_quit()
    print()
    if FAILED:
        print('%d 项失败' % len(FAILED))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
