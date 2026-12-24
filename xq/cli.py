#!/usr/bin/env python3
"""终端中国象棋 —— 命令行入口（pip 安装后的 xiangqi-cl 命令）。

    xiangqi-cl                 你执红，电脑执黑，搜索深度 4
    xiangqi-cl --depth 5       电脑更强，也更慢
    xiangqi-cl --black         你执黑，电脑先走
    xiangqi-cl --ascii         棋子用 RNBAKABNR 字母，老终端用
    xiangqi-cl --fen "<FEN>"   从指定局面开始

联机（一个 ip:port 就是一个房间）：
    xiangqi-cl --serve --port 8080          本机开一个房间（服务端不占座位）
    xiangqi-cl --serve --ports 10000-12000  一次开一片房间，每个端口一个
    xiangqi-cl --join 192.168.1.10:8080     连进这个房间

（仓库里也可以直接 python main.py，参数完全一样。）

输入：
    h2e2  或  mv h2 e2  或  h2-e2      走子（ICCS 坐标，a0 是红方左下角）
    炮二平五                            中文记谱
    h / hint    让电脑给个建议
    u / undo    悔棋（退回到你走之前；仅单机）
    n / new     重开（仅单机）
    f / fen     打印当前 FEN
    resign      认输（仅联机）
    ? / help    帮助
    q / quit    退出
"""

import argparse
import sys
import time

from . import __version__, ai, skins
from .board import RED, BLACK, iccs, to_fen
from .commands import parse_input, _parse_view  # noqa: F401
from .console import enable_ansi, force_utf8, draw
from .game import Game
from .notation import to_cn
from .render import render, unicode_ok


HELP = """
  走子      h2e2   或   mv h2 e2   或   h2-e2
            中文记谱：炮二平五 / 马8进7 / 车一进一
  命令      h      提示（让电脑帮你想一步）
            u      悔棋（仅单机）
            n      重开（仅单机）
            f      打印 FEN
            resign 认输（仅联机）
            ?      帮助
            q      退出

  伪装      skin <名>  换皮肤：python（默认）/ term
            reveal     看原生棋盘
            redraw     重画

  查看      g.df / df         整盘（pandas 风格）
            g.loc[2] / loc 2  某一行
            g['e'] / col e    某一列
            g.pieces()        棋子清单（可加 r / b）
            g.info()          棋盘结构
            g.hist()          着法历史
            g.head(5)         最近 5 步
            g.shape           维度

  坐标      a0 是红方左下角，i9 是黑方右上角。
            文件 a-i 从左到右，行 0-9 从红方底线数起。
"""


def undo(game, human):
    """退回到轮到你走。最多撤两步。"""
    n = 0
    while n < 2 and game.history:
        game.pop()
        n += 1
    if game.side != human and game.history:
        game.pop()


def parse_ports(s):
    """'8080' / '8080,8081' / '10000-12000' -> [8080] / [8080, 8081] / [10000..12000]"""
    out = []
    for part in str(s or '').split(','):
        p = part.strip()
        if not p:
            continue
        if '-' in p:
            a, b = p.split('-', 1)
            try:
                a, b = int(a), int(b)
            except ValueError:
                continue
            for i in range(min(a, b), max(a, b) + 1):
                if 0 < i < 65536:
                    out.append(i)
        else:
            try:
                n = int(p)
            except ValueError:
                continue
            if 0 < n < 65536:
                out.append(n)
    return out


def _local_ip():
    """猜一个本机局域网 IP，只用来打印连接提示。"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(('10.255.255.255', 1))
            ip = s.getsockname()[0]
            if ip and not ip.startswith('127.'):
                return ip
        finally:
            s.close()
    except OSError:
        pass
    return None


def run_serve(opts):
    from .net import server
    ports = parse_ports(opts.ports) if opts.ports else [opts.port]
    if not ports:
        print('  端口写法不对：' + str(opts.ports))
        return
    try:
        srv = server.start_servers(ports, host=opts.host, depth=opts.depth)
    except OSError as e:
        print('  房间启动失败（端口 %s）: %s' % (ports[0], e))
        return
    actual = srv.ports
    ip = opts.host if opts.host not in ('0.0.0.0', '') else (_local_ip() or '<本机IP>')
    if len(actual) == 1:
        print('  中国象棋 房间已开  端口 %d' % actual[0])
        print('  别人连进来： xiangqi-cl --join %s:%d' % (ip, actual[0]))
        print('             （仓库内： python main.py --join %s:%d）' % (ip, actual[0]))
    else:
        print('  中国象棋 房间 × %d  端口 %d-%d'
              % (len(actual), actual[0], actual[-1]))
        print('  别人连进来： xiangqi-cl --join %s:<端口>'
              '（每个端口一个独立房间）' % ip)
    print('  服务端不占座位 —— Ctrl+C 停止', flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print('\n  已停止')
    finally:
        srv.close()


def main():
    ap = argparse.ArgumentParser(
        description='终端中国象棋（单机 / 联机双人对战）',
        epilog='联机示例： xiangqi-cl --serve --port 8080   '
               '然后别人 xiangqi-cl --join <你的IP>:8080')
    ap.add_argument('--depth', type=int, default=4, help='电脑搜索深度（默认 4）')
    ap.add_argument('--ascii', action='store_true', help='棋子用字母显示')
    ap.add_argument('--no-color', action='store_true', help='关掉颜色')
    ap.add_argument('--fen', default=None, help='从指定 FEN 开局（单机）')
    ap.add_argument('--black', action='store_true', help='你执黑，电脑先走（单机）')
    ap.add_argument('--skin', default=skins.DEFAULT_SKIN, choices=skins.SKIN_LIST,
                    help='界面：python（默认，控制台风格）/ term（原生棋盘）')
    ap.add_argument('--skins', action='store_true', help='列出所有皮肤')
    ap.add_argument('--color', action='store_true', help='强制彩色输出（管道里也带颜色）')
    ap.add_argument('--serve', action='store_true',
                    help='开一个联机房间（一个端口一个房间，服务端不占座位）')
    ap.add_argument('--join', default=None, metavar='IP:PORT',
                    help='加入联机房间，如 192.168.1.10:8080')
    ap.add_argument('--port', type=int, default=8080, help='--serve 的端口（默认 8080）')
    ap.add_argument('--ports', default=None, metavar='A-B',
                    help='--serve 一次开一片端口，如 10000-12000')
    ap.add_argument('--host', default='0.0.0.0', help='--serve 监听地址（默认 0.0.0.0）')
    ap.add_argument('--name', default=None, help='联机昵称')
    ap.add_argument('-v', '--version', action='store_true', help='显示版本')
    opts = ap.parse_args()

    enable_ansi()
    force_utf8()
    if opts.version:
        print('xiangqi-cl ' + __version__)
        return
    if opts.skins:
        for k in skins.SKIN_LIST:
            print(k)
        return
    opts.color = (not opts.no_color) and (opts.color or sys.stdout.isatty())
    if not opts.ascii and not unicode_ok():
        opts.ascii = True

    if opts.serve:
        run_serve(opts)
        return
    if opts.join:
        from .net import client
        client.run_client(opts)
        return

    human = BLACK if opts.black else RED
    game = Game(opts.fen)
    last = None
    note = ''
    sel = None
    sess = skins.Session()

    while not game.over:
        if game.side == human:
            targets = set(game.moves_from(sel)) if sel is not None else None
            draw(game, opts, last, note, sel, targets, sess, bottom=human)
            note = ''
            if opts.skin == 'term':
                prompt_text = '  %s > ' % ('红方' if human == RED else '黑方')
            else:
                prompt_text = skins.prompt(opts.color)
            try:
                line = input(prompt_text)
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not sys.stdin.isatty():
                print()
            kind = parse_input(line, game)

            if kind[0] == 'quit':
                return
            if kind[0] == 'skin':
                if kind[1] is None:
                    print('  '.join(skins.SKIN_LIST))
                elif kind[1] not in skins.SKIN_LIST:
                    print(skins.message(opts.skin, 'no such skin: ' + kind[1]))
                else:
                    opts.skin = kind[1]
                    sess.reset()
                    note = 'skin -> ' + opts.skin
                continue
            if kind[0] == 'reveal':
                print(render(game.board, game.side, sel, targets, last,
                             opts.ascii, not opts.no_color, bottom=human))
                continue
            if kind[0] == 'redraw':
                sess.reset()
                note = ''
                continue
            if kind[0] == 'view':
                print(skins.show(kind[1], game, opts.color, bottom=human))
                continue
            if kind[0] == 'help':
                if opts.skin == 'term':
                    print(HELP)
                    input('  回车继续 ')
                else:
                    print(skins.help_text(opts.color))
                continue
            if kind[0] == 'fen':
                note = 'FEN  ' + to_fen(game.board, game.side)
                continue
            if kind[0] == 'undo':
                undo(game, human)
                last = None
                sel = None
                note = '已悔棋'
                continue
            if kind[0] == 'new':
                game = Game(opts.fen)
                last = None
                sel = None
                note = '新开一局'
                continue
            if kind[0] == 'hint':
                mv, sc = ai.choose(game.board, game.side, opts.depth)
                if mv:
                    note = '建议  %s   (%s%s)' % (
                        to_cn(game.board, mv, game.side), iccs(mv[0]), iccs(mv[1]))
                else:
                    note = '没棋可走了'
                continue
            if kind[0] == 'err':
                note = kind[1]
                continue
            if kind[0] == 'coord':
                idx = kind[1]
                if sel is not None and idx != sel:
                    try:
                        game.push((sel, idx))
                        last = (sel, idx)
                        sel = None
                    except ValueError as e:
                        note = str(e)
                    continue
                ch = game.at(idx)
                if ch == '.' or ch.isupper() != (game.side == RED):
                    sel = None
                    note = '这里没有你的棋子'
                elif idx == sel:
                    sel = None
                else:
                    sel = idx
                    note = '选中 %s，可走 %d 处，再敲目标格' % (
                        iccs(idx), len(game.moves_from(idx)))
                continue
            if kind[0] == 'move':
                try:
                    game.push(kind[1])
                    last = kind[1]
                    sel = None
                except ValueError as e:
                    note = str(e)
                continue
        else:
            sel = None
            draw(game, opts, last, note, None, None, sess, bottom=human)
            note = ''
            if opts.skin == 'term':
                print('  电脑思考中（深度 %d）...' % opts.depth)
            mv, sc = ai.choose(game.board, game.side, opts.depth)
            if mv is None:
                break
            cn = game.push(mv)
            last = mv
            note = '电脑走 ' + cn

    draw(game, opts, last, '', None, None, sess, bottom=human)
    if opts.skin == 'term':
        print('  ' + game.status())
        print()


if __name__ == '__main__':
    main()
