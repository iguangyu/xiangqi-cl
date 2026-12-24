"""联机客户端 —— 连上一个地址就是进入那个房间。

    python main.py --join 192.168.1.10:8080
    npx xiangqi-cl --join 192.168.1.10:8080

只有「走子」需要服务器。换皮肤 / reveal / redraw / 查看命令 / 提示 / 退出
都是纯本地的，任何时刻都能用 —— 哪怕是对方的回合。

网络收消息和键盘输入各跑一个后台线程，都往同一个事件队列里塞；
主线程负责事件循环和所有屏幕输出，所以不会出现两个线程抢着打印。
"""

import queue
import socket
import sys
import threading

from .. import ai, skins
from ..board import RED, BLACK, iccs, parse_sq, to_fen
from ..commands import parse_input, _parse_view
from ..console import (clear, sorted_moves, sorted_targets, format_moves,
                       format_candidates, targets_text)
from ..game import Game
from ..moves import is_legal
from ..notation import to_cn
from ..render import render
from .proto import Conn

ONLINE_HELP = """
  走子      h2e2   或   mv h2 e2   或   h2-e2
            中文记谱：炮二平五 / 马8进7 / 车一进一
            也可以先敲 h2 选中，再敲目标格
  省事      moves  列出全部合法着法（编号 + 记谱 + 坐标），敲编号走子
            只敲目标格（如 e2）：只有一个棋子能走到就直接走，
            多个会列出编号让你选；选中的棋子也可敲编号走
  命令      h      提示（让电脑帮你想一步，仅轮到你时）
            f      打印 FEN
            resign 认输
            s      大厅里：让电脑补位先开局
            q      退出房间
            ?      帮助

  伪装      skin <名>  换皮肤：python（默认）/ term
            reveal     看原生棋盘
            redraw     重画

  查看      g.df / df         整盘（pandas 风格）
            g.loc[2] / loc 2  某一行
            g['e'] / col e    某一列
            g.pieces()        棋子清单（可加 r / b）
            g.info() / g.hist() / g.head(5) / g.shape
            （任何时刻都能用，不用等你的回合）

  联机      每局结束稍等几秒自动开下一局；中途断线由电脑托管。
"""


def parse_addr(s):
    """'192.168.1.10:8080' / '192.168.1.10' -> (host, port)。"""
    v = str(s or '').strip()
    if not v:
        v = '127.0.0.1:8080'
    for pre in ('tcp://', 'ws://', 'http://'):
        if v.startswith(pre):
            v = v[len(pre):]
    if '/' in v:
        v = v.split('/', 1)[0]
    if ':' not in v:
        v += ':8080'
    host, port_s = v.rsplit(':', 1)
    try:
        port = int(port_s)
    except ValueError:
        raise ValueError('端口不对：' + port_s)
    if not 0 < port < 65536:
        raise ValueError('端口越界：' + port_s)
    return host or '127.0.0.1', port


def _ascii_or(s, fallback):
    s = str(s or '')
    return s if s and all(0x20 <= ord(c) <= 0x7e for c in s) else fallback


class ClientSession:
    def __init__(self, opts, addr):
        self.opts = opts
        self.addr = addr
        self.conn = None
        self.events = queue.Queue()
        self.seat = -1
        self.room = None
        self.game = None
        self.last = None
        self.sel = None
        self.sess = skins.Session()
        self.await_reply = False
        self.quitting = False
        self.leave_sent = False
        self.ready = False
        self.prompt_shown = False

    # ---------------- 输出 ----------------

    def _pre_output(self):
        """提示符还留在屏幕上时先换行，免得异步推送的内容接在提示符后面。"""
        if self.prompt_shown:
            sys.stdout.write('\n')
            sys.stdout.flush()
            self.prompt_shown = False

    def say(self, text):
        if not text:
            return
        self._pre_output()
        if self.opts.skin == 'term':
            print('  ' + text)
        else:
            print('# ' + text)

    def error(self, msg):
        """报错：python 皮肤打印 pandas/Python 风格的英文 traceback。"""
        self._pre_output()
        if self.opts.skin == 'term':
            print('  ValueError: ' + msg)
        else:
            print(skins.error_text(msg))

    def my_label(self):
        return '红方' if self.seat == RED else '黑方'

    def bottom(self):
        """视角：自己执哪方，哪方就在棋盘下方。"""
        return BLACK if self.seat == BLACK else RED

    def opp_name(self):
        room = self.room
        if room and 0 <= self.seat < 2:
            p = room['players'][1 - self.seat]
            if p:
                return p['name']
        return '对方'

    def show_prompt(self):
        if not self.ready:
            return
        if self.opts.skin == 'term':
            g = self.game
            if g is None:
                p = '\n  房间 > '
            elif g.over:
                p = '\n  本局结束 > '
            elif g.side == self.seat:
                p = '\n  %s > ' % self.my_label()
            else:
                p = '\n  等待 %s 走棋 > ' % self.opp_name()
            sys.stdout.write(p)
        else:
            sys.stdout.write(skins.prompt(self.opts.color))
        sys.stdout.flush()
        self.prompt_shown = True

    def render_lobby(self):
        room = self.room
        if not room:
            return
        self._pre_output()
        if self.opts.skin == 'term':
            clear()
            print()
            print(' 房间 %s   中国象棋 · 2 人' % self.addr)
            print(' ' + '\u2500' * 50)
            for i, label in enumerate(('红方', '黑方')):
                p = room['players'][i] if i < len(room['players']) else None
                if not p:
                    who = '空 · 等待加入'
                elif p.get('bot'):
                    who = p['name'] + '（电脑）'
                elif i == self.seat:
                    who = p['name'] + '（你）'
                else:
                    who = p['name']
                print('  %s   %s' % (label, who))
            print(' ' + '\u2500' * 50)
            if room['humans'] < 2:
                print(' 等待玩家 %d/2    朋友加入： npx xiangqi-cl --join %s'
                      % (room['humans'], self.addr))
                print(' 敲 s 让电脑补位先开局    q 退出')
            else:
                print(' 人齐了，马上开始…')
            print()
            return

        print('# room=%s game=xiangqi seats=2 ready=%d/2'
              % (self.addr, room['humans']))
        parts = []
        for i, label in enumerate(('red', 'black')):
            p = room['players'][i]
            if not p:
                parts.append(label + '=empty')
            elif p.get('bot'):
                parts.append(label + '=worker')
            elif i == self.seat:
                parts.append(label + '=self')
            else:
                parts.append(label + '=' + _ascii_or(p['name'], 'peer'))
        print('# seats=[' + ' '.join(parts) + ']')
        if room['humans'] < 2:
            print('# waiting for peers ... (s=fill worker, q=leave)')
        else:
            print('# lobby ready, starting ...')

    def render_game(self, note=''):
        g = self.game
        if g is None:
            return
        self._pre_output()
        targets = None
        if self.sel is not None:
            targets = set(g.moves_from(self.sel))
        if self.opts.skin == 'term':
            clear()
            print()
            print(render(g.board, g.side, self.sel, targets, self.last,
                         self.opts.ascii, not self.opts.no_color,
                         bottom=self.bottom()))
            print()
            print('  ' + g.status())
            room = self.room
            if room:
                parts = []
                for i, label in enumerate(('红方', '黑方')):
                    p = room['players'][i]
                    if p:
                        parts.append(label + ' ' + p['name'] +
                                     ('（你）' if i == self.seat else ''))
                print('  ' + '   '.join(parts))
            if g.history:
                print('  最近  ' + ' / '.join(rec['cn'] for rec in g.history[-8:]))
            if note:
                print('  ' + note)
            print()
            return

        text = skins.render_frame(g, self.last, self.opts.color, self.sess,
                                  bottom=self.bottom(), sel=self.sel,
                                  targets=targets)
        if text:
            print(text)
        if note:
            print('# ' + note)

    def print_help(self):
        self._pre_output()
        if self.opts.skin == 'term':
            print(ONLINE_HELP)
        else:
            for ln in ONLINE_HELP.strip('\n').splitlines():
                print('# ' + ln)

    # ---------------- 收发 ----------------

    def send(self, obj):
        self.conn.send(obj)

    def send_move(self, a, b):
        self.sel = None
        self.await_reply = True
        self.send({'t': 'move', 'from': iccs(a), 'to': iccs(b)})

    def quit(self):
        if self.quitting:
            return
        self.quitting = True
        self.leave_sent = True
        self.send({'t': 'leave'})
        self.conn.close()
        self.events.put(('quit', None))

    # ---------------- 后台线程 ----------------

    def _reader(self):
        try:
            while True:
                msg = self.conn.recv()
                if msg is None:
                    self.events.put(('closed', None))
                    return
                self.events.put(('msg', msg))
        except Exception as e:
            self.events.put(('closed', e))

    def _reader_stdin(self):
        try:
            while True:
                line = sys.stdin.readline()
                if line == '':
                    self.events.put(('eof', None))
                    return
                self.events.put(('line', line.rstrip('\r\n')))
        except Exception:
            self.events.put(('eof', None))

    # ---------------- 消息处理 ----------------

    def on_lobby(self, m):
        room = m.get('room') or {}
        self.room = room
        self.ready = True
        self.await_reply = False
        if room.get('started'):
            return
        self.game = None
        self.last = None
        self.sel = None
        self.render_lobby()

    def on_state(self, m):
        st = m['state']
        moves = st['moves']
        if len(moves) == 0 and self.sess.last_ply > 0:
            self.sess.reset()
        g = Game()
        for a, b in moves:
            g.push((parse_sq(a), parse_sq(b)))
        if st.get('over'):
            # 认输这类终局在棋盘上没体现，以服务端结论为准
            r = st.get('result')
            if r == 'red':
                g.result = RED
            elif r == 'black':
                g.result = BLACK
            elif r == 'draw':
                g.result = 'draw'
            if st.get('reason'):
                g.reason = st['reason']
        self.game = g
        self.last = (parse_sq(moves[-1][0]), parse_sq(moves[-1][1])) if moves else None
        self.sel = None
        if m.get('room'):
            self.room = m['room']
        self.ready = True
        self.await_reply = False
        if g.over:
            self.render_game()
            self.say('本局结束：%s，稍后自动开始下一局…（q 退出）' % g.status())
        else:
            self.render_game()
            if g.side != self.seat:
                self.say('等待 %s 走棋…' % self.opp_name())

    def on_msg(self, m):
        t = m.get('t')
        if t == 'seated':
            self.seat = m['seat']
            if m.get('room'):
                self.room = m['room']
            self.ready = True
            self.say('已入座：你执%s%s' % (
                self.my_label(), '（先走）' if self.seat == RED else '（后走）'))
        elif t == 'lobby':
            self.on_lobby(m)
        elif t == 'state':
            self.on_state(m)
        elif t == 'notice':
            self.say(m.get('msg', ''))
        elif t == 'error':
            self.error(m.get('msg', 'error'))
            self.await_reply = False
        elif t == 'full':
            self.say(m.get('msg', '房间已满'))
            self.say('换一个端口，或稍后再来（房间空了就能进）。')
            self.quitting = True
        elif t == 'chat':
            self.say('[' + m.get('who', '') + '] ' + m.get('msg', ''))

    # ---------------- 输入处理 ----------------

    def on_line(self, line):
        s = line.strip()
        if not s:
            return
        low = s.lower()

        # ---- 全局命令：任何时刻都能用 ----
        if low in ('q', 'quit', 'exit', 'leave'):
            self.quit()
            return
        if low == 'skin' or low.startswith('skin '):
            parts = s.split()
            if len(parts) < 2:
                self.say('皮肤: ' + ' / '.join(skins.SKIN_LIST))
                return
            k = parts[1].lower()
            if k not in skins.SKIN_LIST:
                self.say('没有这个皮肤: ' + k)
                return
            self.opts.skin = k
            self.sess.reset()
            self.sel = None
            if self.game is not None:
                self.render_game()
            elif self.room is not None:
                self.render_lobby()
            self.say('skin -> ' + k)
            return
        if low in ('?', 'help', '规则'):
            self.print_help()
            return
        if low in ('u', 'undo'):
            self.say('联机对局不能悔棋')
            return
        if low in ('n', 'new'):
            self.say('每局结束会自动开始下一局')
            return

        g = self.game
        if low == 'reveal':
            if g is None:
                self.say('还没开局')
                return
            self._pre_output()
            print(render(g.board, g.side, self.sel, None, self.last,
                         self.opts.ascii, not self.opts.no_color,
                         bottom=self.bottom()))
            return
        if low == 'redraw':
            self.sess.reset()
            if g is not None:
                self.render_game()
            elif self.room is not None:
                self.render_lobby()
            return
        if low in ('f', 'fen'):
            if g is None:
                self.say('还没开局')
            else:
                self.say('FEN  ' + to_fen(g.board, g.side))
            return
        v = _parse_view(low)
        if v is not None:
            if g is None:
                self.say('还没开局')
            else:
                self._pre_output()
                print(skins.show(v, g, self.opts.color, bottom=self.bottom()))
            return

        # ---- 大厅：还没开局 ----
        if g is None:
            if low in ('s', 'start'):
                self.await_reply = True
                self.send({'t': 'start'})
                return
            self.say('还没开局：等对手加入，或敲 s 让电脑补位先开局')
            return

        # ---- 对局结束（等待自动开下一局）----
        if g.over:
            self.say('本局已结束，稍后自动开始下一局（q 退出）')
            return

        my_turn = (g.side == self.seat)
        if low in ('resign', '认输'):
            self.await_reply = True
            self.send({'t': 'resign'})
            return
        if low in ('h', 'hint', '提示'):
            if not my_turn:
                self.error('not your turn')
                return
            mv, _sc = ai.choose(g.board, g.side, self.opts.depth)
            if mv:
                self.say('建议  %s   (%s%s)' % (
                    to_cn(g.board, mv, g.side), iccs(mv[0]), iccs(mv[1])))
            else:
                self.say('没棋可走了')
            return
        if not my_turn:
            self.error('not your turn (local commands still work: ? / skin / reveal / redraw / q)')
            return

        kind = parse_input(s, g)
        if kind[0] == 'moves':
            self._pre_output()
            print('\n'.join(format_moves(g)))
            return
        if kind[0] == 'coord':
            idx = kind[1]
            sel = self.sel
            if sel is not None and idx != sel:
                ch = g.at(idx)
                own_t = (ch != '.' and ch.isupper() == (g.side == RED))
                if not own_t:
                    if is_legal(g.board, g.side, (sel, idx)):
                        self.send_move(sel, idx)
                    else:
                        self.error('illegal move: %s%s' % (iccs(sel), iccs(idx)))
                    return
                # 点到己方另一个棋子：改选它
            ch = g.at(idx)
            own = (ch != '.' and ch.isupper() == (g.side == RED))
            if own:
                if idx == sel:
                    self.sel = None
                    self.render_game()
                    self.set_sel_status(None)
                else:
                    self.sel = idx
                    self.render_game()
                    self.set_sel_status(idx)
                return
            # 只敲目标格：看有几个合法着法能走到这里
            moves = sorted_moves(g)
            nums = [i for i, mv in enumerate(moves, 1) if mv[1] == idx]
            if len(nums) == 1:
                mv = moves[nums[0] - 1]
                self.send_move(mv[0], mv[1])
                return
            if len(nums) > 1:
                self.sel = None
                self.render_game()
                self._pre_output()
                print('multiple moves can reach %s:' % iccs(idx))
                print('\n'.join(format_candidates(g, moves, nums)))
                return
            self.sel = None
            self.render_game()
            self.error('no legal move to %s' % iccs(idx))
            return
        if kind[0] == 'num':
            n = kind[1]
            if self.sel is not None:
                tg = sorted_targets(g, self.sel)
                if 1 <= n <= len(tg):
                    self.send_move(self.sel, tg[n - 1])
                else:
                    self.error('invalid move number: %d' % n)
                return
            moves = sorted_moves(g)
            if 1 <= n <= len(moves):
                mv = moves[n - 1]
                self.send_move(mv[0], mv[1])
            else:
                self.error('invalid move number: %d' % n)
            return
        if kind[0] == 'move':
            mv = kind[1]
            if is_legal(g.board, g.side, mv):
                self.send_move(mv[0], mv[1])
            else:
                self.error('illegal move: %s%s' % (iccs(mv[0]), iccs(mv[1])))
            return
        if kind[0] == 'err':
            self.error(kind[1])
            return

    def set_sel_status(self, idx):
        """选中/取消选中后的提示（含编号目标）。"""
        if idx is None:
            self.say('selection cleared')
            return
        g = self.game
        n = len(sorted_targets(g, idx))
        self.say('selected %s, %d legal moves: %s' % (
            iccs(idx), n, targets_text(g, idx)))

    # ---------------- 主循环 ----------------

    def run(self):
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._reader_stdin, daemon=True).start()
        self.send({'t': 'join', 'name': self.opts.name or '玩家'})

        try:
            while True:
                if (self.events.empty() and not self.await_reply
                        and not self.quitting):
                    self.show_prompt()
                kind, payload = self.events.get()
                if kind == 'msg':
                    self.on_msg(payload)
                elif kind == 'line':
                    if self.prompt_shown:
                        if not sys.stdin.isatty():
                            sys.stdout.write('\n')
                        self.prompt_shown = False
                    self.on_line(payload)
                elif kind == 'eof':
                    break
                elif kind == 'quit':
                    break
                elif kind == 'closed':
                    if not self.quitting:
                        self.say('与服务器的连接已断开。')
                    break
                if self.quitting:
                    break
        except KeyboardInterrupt:
            print()
        finally:
            if not self.leave_sent:
                self.leave_sent = True
                self.send({'t': 'leave'})
            self.conn.close()


def run_client(opts):
    """连上 opts.join 指向的房间并进入交互循环。"""
    try:
        host, port = parse_addr(opts.join)
    except ValueError as e:
        print('  地址不对：' + str(e))
        return
    addr = '%s:%d' % (host, port)

    name = (opts.name or '').strip()
    if not name:
        try:
            name = input(' 你的昵称 > ').strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
    name = name or '玩家'

    def say(text):
        if opts.skin == 'term':
            print('  ' + text)
        else:
            print('# ' + text)

    say('连接中 %s …' % addr)
    try:
        sock = socket.create_connection((host, port), timeout=8)
        sock.settimeout(None)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
    except OSError as e:
        say('连接失败: %s' % e)
        say('确认地址/端口正确，且那边已经开了房间（--serve --port %d）' % port)
        return

    session = ClientSession(opts, addr)
    session.opts.name = name
    session.conn = Conn(sock)
    session.run()
