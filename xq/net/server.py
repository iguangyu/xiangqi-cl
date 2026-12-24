"""联机服务端 —— 一个端口就是一个房间（2 个座位：红方 / 黑方）。

    python main.py --serve --port 8080
    npx xiangqi-cl --serve --port 8080

服务器自己不占座位，只是托管这个房间：
  · 人满 / 正在游戏 → 回一句 full
  · 人不够         → 等着；玩家敲 s 让电脑补位先开局
  · 两人入座       → 自动开局
  · 中途断线       → 电脑托管这个座位，棋局继续
  · 一局结束       → 展示结果几秒，再自动开下一局

服务端是权威：棋盘状态只在这里改，客户端只发走子请求。
"""

import os
import socket
import threading
import time

from .. import ai
from ..board import RED, BLACK, iccs, parse_sq, to_fen
from ..game import Game
from ..moves import is_legal
from .proto import Conn

DEFAULT_OPTS = {
    'bot_delay': 0.8,       # 电脑走子前的停顿（秒）
    'start_delay': 1.2,     # 人齐后多久自动开局
    'result_hold': 4.0,     # 局末结果停留多久
    'rematch_delay': 2.0,   # 回大厅后多久自动开下一局
    'turn_timeout': 120.0,  # 玩家超时自动走子
    'depth': 3,             # 托管电脑 / 超时自动走子的搜索深度
}


def _cancel_timer(room, name):
    t = getattr(room, name)
    if t is not None:
        try:
            t.cancel()
        except Exception:
            pass
        setattr(room, name, None)


def _start_timer(room, name, delay, fn):
    _cancel_timer(room, name)
    t = threading.Timer(delay, fn)
    t.daemon = True
    setattr(room, name, t)
    t.start()


class Room:
    def __init__(self, port, opts, log):
        self.port = port
        self.opts = opts
        self.log = log
        self.lock = threading.RLock()
        self.seats = [None, None]   # 0=红方 1=黑方；成员 {name, bot, conn, gone}
        self.game = None
        self.started = False
        self.cooling = False
        self.closed = False
        self.start_timer = None
        self.turn_timer = None
        self.bot_timer = None
        self.result_timer = None

    def humans(self):
        return sum(1 for m in self.seats if m and not m['bot'] and not m['gone'])

    def occupied(self):
        return sum(1 for m in self.seats if m)

    def info(self):
        players = []
        for m in self.seats:
            players.append({'name': m['name'], 'bot': bool(m['bot'])} if m else None)
        return {
            'game': 'xiangqi',
            'gameName': '中国象棋',
            'seats': 2,
            'humans': self.humans(),
            'occupied': self.occupied(),
            'started': self.started,
            'players': players,
        }


def _send(conn, obj):
    if conn is not None:
        conn.send(obj)


def _broadcast(room, obj):
    for m in room.seats:
        if m and m['conn'] is not None:
            m['conn'].send(obj)


def _broadcast_lobby(room):
    _broadcast(room, {'t': 'lobby', 'room': room.info()})


def _broadcast_state(room):
    g = room.game
    if g is None:
        return
    moves = [[iccs(rec['mv'][0]), iccs(rec['mv'][1])] for rec in g.history]
    result = None
    if g.result == RED:
        result = 'red'
    elif g.result == BLACK:
        result = 'black'
    elif g.result == 'draw':
        result = 'draw'
    _broadcast(room, {
        't': 'state',
        'state': {
            'moves': moves,
            'last': moves[-1] if moves else None,
            'side': g.side,
            'fen': to_fen(g.board, g.side),
            'status': g.status(),
            'over': g.over,
            'result': result,
            'reason': g.reason,
        },
        'room': room.info(),
    })


# ------------------------------------------------------------------ #
# 房间流转（以下 *_locked 函数都要求已经持有 room.lock）
# ------------------------------------------------------------------ #

def _maybe_start_locked(room, delay):
    if room.closed or room.started or room.cooling:
        return
    if room.humans() < 2:
        return
    _start_timer(room, 'start_timer', delay, lambda: _auto_start(room))


def _auto_start(room):
    with room.lock:
        room.start_timer = None
        if room.closed or room.started or room.cooling:
            return
        if room.humans() < 2:
            return
        _start_game_locked(room)


def _start_game_locked(room):
    _cancel_timer(room, 'start_timer')
    _cancel_timer(room, 'turn_timer')
    _cancel_timer(room, 'bot_timer')
    room.started = True
    room.cooling = False
    room.game = Game()
    room.log('开局（端口 %d）' % room.port)
    _broadcast_state(room)
    _after_move_locked(room)


def _after_move_locked(room):
    g = room.game
    if g is None or room.closed:
        return
    if g.over:
        _finish_game_locked(room)
        return
    side = g.side
    m = room.seats[side]
    _cancel_timer(room, 'turn_timer')
    if m is None or m['bot'] or m['gone'] or m['conn'] is None:
        _start_timer(room, 'bot_timer', room.opts['bot_delay'],
                     lambda: _bot_move(room, side))
    else:
        _start_timer(room, 'turn_timer', room.opts['turn_timeout'],
                     lambda: _on_timeout(room, side))


def _finish_game_locked(room):
    room.started = False
    room.cooling = True
    _cancel_timer(room, 'turn_timer')
    _cancel_timer(room, 'bot_timer')
    _start_timer(room, 'result_timer', room.opts['result_hold'],
                 lambda: _end_cooling(room))


def _end_cooling(room):
    with room.lock:
        room.result_timer = None
        if room.closed:
            return
        room.cooling = False
        for i in range(2):
            m = room.seats[i]
            if m and (m['bot'] or m['gone']):
                room.seats[i] = None
        room.game = None
        _broadcast_lobby(room)
        _maybe_start_locked(room, room.opts['rematch_delay'])


def _bot_move(room, side):
    with room.lock:
        if room.closed or not room.started or room.game is None or room.game.over:
            return
        if room.game.side != side:
            return
        m = room.seats[side]
        if m and not m['bot'] and not m['gone'] and m['conn'] is not None:
            return
        board = list(room.game.board)
    mv, _sc = ai.choose(board, side, room.opts['depth'])
    with room.lock:
        if room.closed or not room.started or room.game is None or room.game.over:
            return
        if room.game.side != side or mv is None:
            return
        try:
            room.game.push(mv)
        except ValueError:
            return
        _broadcast_state(room)
        _after_move_locked(room)


def _on_timeout(room, side):
    with room.lock:
        if room.closed or not room.started or room.game is None or room.game.over:
            return
        if room.game.side != side:
            return
        m = room.seats[side]
        if not m or m['bot'] or m['gone'] or m['conn'] is None:
            return
        m['conn'].send({'t': 'notice', 'msg': '超时，已自动帮你走棋'})
        board = list(room.game.board)
    mv, _sc = ai.choose(board, side, room.opts['depth'])
    with room.lock:
        if room.closed or not room.started or room.game is None or room.game.over:
            return
        if room.game.side != side or mv is None:
            return
        try:
            room.game.push(mv)
        except ValueError:
            return
        _broadcast_state(room)
        _after_move_locked(room)


def _on_join(room, conn, name):
    with room.lock:
        if conn.seat >= 0:
            m = room.seats[conn.seat]
            if m and m['conn'] is conn:
                _send(conn, {'t': 'seated', 'seat': conn.seat, 'room': room.info()})
                return
        if room.started or room.cooling:
            _send(conn, {'t': 'full', 'msg': '房间正在游戏中（2/2 人），稍后再试'})
            return
        seat = -1
        for i in range(2):
            if room.seats[i] is None:
                seat = i
                break
        if seat < 0:
            _send(conn, {'t': 'full', 'msg': '房间已满（2/2 人）'})
            return
        clean = str(name or '').strip()[:12] or ('玩家%d' % (seat + 1))
        room.seats[seat] = {'name': clean, 'bot': False, 'conn': conn, 'gone': False}
        conn.seat = seat
        _send(conn, {'t': 'seated', 'seat': seat, 'room': room.info()})
        room.log('%s 进入房间（端口 %d，%s）' % (
            clean, room.port, '红方' if seat == RED else '黑方'))
        _broadcast_lobby(room)
        _maybe_start_locked(room, room.opts['start_delay'])


def _on_start(room, conn):
    with room.lock:
        seat = conn.seat
        if seat < 0:
            _send(conn, {'t': 'error', 'msg': 'not seated'})
            return
        if room.started or room.cooling:
            return
        who = room.seats[seat]['name']
        for i in range(2):
            if room.seats[i] is None:
                room.seats[i] = {'name': '电脑', 'bot': True, 'conn': None, 'gone': False}
        _broadcast(room, {'t': 'notice',
                          'msg': who + ' 发起开局，不足的位置由电脑补上'})
        _start_game_locked(room)


def _on_move(room, conn, a, b):
    with room.lock:
        seat = conn.seat
        if seat < 0:
            _send(conn, {'t': 'error', 'msg': 'not seated'})
            return
        g = room.game
        if not room.started or g is None:
            _send(conn, {'t': 'error', 'msg': 'game not started'})
            return
        if g.over:
            _send(conn, {'t': 'error', 'msg': 'game is over'})
            return
        if g.side != seat:
            _send(conn, {'t': 'error', 'msg': 'not your turn'})
            return
        if not is_legal(g.board, g.side, (a, b)):
            _send(conn, {'t': 'error', 'msg': 'illegal move: %s%s' % (iccs(a), iccs(b))})
            return
        _cancel_timer(room, 'turn_timer')
        g.push((a, b))
        _broadcast_state(room)
        _after_move_locked(room)


def _on_resign(room, conn):
    with room.lock:
        seat = conn.seat
        if seat < 0:
            _send(conn, {'t': 'error', 'msg': 'not seated'})
            return
        g = room.game
        if not room.started or g is None or g.over:
            _send(conn, {'t': 'error', 'msg': 'no game in progress'})
            return
        _cancel_timer(room, 'turn_timer')
        _cancel_timer(room, 'bot_timer')
        g.result = RED if seat == BLACK else BLACK
        g.reason = '认输'
        _broadcast_state(room)
        _finish_game_locked(room)


def _on_leave(room, conn):
    with room.lock:
        seat = conn.seat
        conn.seat = -1
        if room.closed:
            return
        if seat < 0 or seat > 1:
            return
        m = room.seats[seat]
        if not m or m['conn'] is not conn:
            return

        if room.started and room.game is not None and not room.game.over:
            # 对局中走了 -> 电脑接管这个座位，棋局继续
            m['bot'] = True
            m['gone'] = True
            m['conn'] = None
            m['name'] = m['name'] + '(托管)'
            _broadcast(room, {'t': 'notice', 'msg': m['name'] + ' 断线，由电脑托管'})
            room.log('%s 断线（端口 %d），由电脑托管' % (m['name'], room.port))
            if room.humans() == 0:
                # 人都走光了，直接收摊
                _cancel_timer(room, 'turn_timer')
                _cancel_timer(room, 'bot_timer')
                _cancel_timer(room, 'start_timer')
                room.started = False
                room.cooling = False
                room.game = None
                room.seats = [None, None]
                _broadcast_lobby(room)
                return
            if room.game.side == seat:
                _cancel_timer(room, 'turn_timer')
                _start_timer(room, 'bot_timer', room.opts['bot_delay'],
                             lambda: _bot_move(room, seat))
            return

        if room.cooling:
            m['gone'] = True
            m['conn'] = None
            return

        room.seats[seat] = None
        _cancel_timer(room, 'start_timer')
        room.log('%s 离开房间（端口 %d）' % (m['name'], room.port))
        _broadcast_lobby(room)
        _broadcast(room, {'t': 'notice', 'msg': m['name'] + ' 离开了房间'})


def _handle_client(room, sock):
    conn = Conn(sock)
    conn.seat = -1
    conn.send({'t': 'hello', 'port': room.port, 'game': 'xiangqi',
               'gameName': '中国象棋', 'seats': 2})
    try:
        while not room.closed:
            try:
                msg = conn.recv()
            except ValueError:
                conn.send({'t': 'error', 'msg': 'bad message'})
                continue
            except OSError:
                break
            if msg is None:
                break
            if not isinstance(msg, dict):
                continue
            t = msg.get('t')
            if t == 'join':
                _on_join(room, conn, msg.get('name'))
            elif t == 'start':
                _on_start(room, conn)
            elif t == 'leave':
                break
            elif t == 'resign':
                _on_resign(room, conn)
            elif t == 'move':
                try:
                    a = parse_sq(str(msg.get('from', '')))
                    b = parse_sq(str(msg.get('to', '')))
                except ValueError:
                    conn.send({'t': 'error', 'msg': 'bad coordinates (e.g. h2e2)'})
                    continue
                _on_move(room, conn, a, b)
            else:
                conn.send({'t': 'error', 'msg': 'unknown message type'})
    except OSError:
        pass
    finally:
        try:
            _on_leave(room, conn)
        finally:
            conn.close()


class RoomServer:
    """监听一个端口，托管一个房间。"""

    def __init__(self, port, host, opts, log):
        self.host = host
        self.opts = opts
        self.log = log
        self.stop = False
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Windows 的 SO_REUSEADDR 允许别人再绑同一个端口，反而会让占用检查失效
        if os.name != 'nt':
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((host, port))
        self.sock.listen(16)
        self.sock.settimeout(0.3)
        self.port = self.sock.getsockname()[1]
        self.room = Room(self.port, opts, log)
        self.thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.thread.start()

    def _accept_loop(self):
        while not self.stop:
            try:
                sock, _addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            sock.settimeout(None)
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass
            threading.Thread(target=_handle_client,
                             args=(self.room, sock), daemon=True).start()

    def close(self):
        self.stop = True
        try:
            self.sock.close()
        except OSError:
            pass
        room = self.room
        with room.lock:
            room.closed = True
            for name in ('start_timer', 'turn_timer', 'bot_timer', 'result_timer'):
                _cancel_timer(room, name)
            for m in room.seats:
                if m and m['conn'] is not None:
                    m['conn'].close()
            room.seats = [None, None]
            room.game = None
            room.started = False
            room.cooling = False


class ServerHandle:
    def __init__(self, servers):
        self.servers = servers
        self.ports = [s.port for s in servers]

    def close(self):
        for s in self.servers:
            s.close()


def start_servers(ports, host='0.0.0.0', log=None, **kwargs):
    """在多个端口上各开一个房间。返回 ServerHandle。

    port=0 表示让系统挑一个空闲端口（测试用），实际端口见 handle.ports。
    """
    opts = dict(DEFAULT_OPTS)
    opts.update(kwargs)
    if log is None:
        def log(s):
            print('[xiangqi-cl] ' + s, flush=True)
    servers = []
    try:
        for p in ports:
            servers.append(RoomServer(p, host, opts, log))
    except OSError:
        for s in servers:
            s.close()
        raise
    return ServerHandle(servers)


def wait_forever():
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
