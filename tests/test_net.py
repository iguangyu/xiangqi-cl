"""联机测试：起真实服务端（随机端口），用两个 socket 客户端对下。

    python tests/test_net.py
"""

import os
import queue
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xq.net import server
from xq.net.proto import Conn

FAILED = []


def check(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        FAILED.append(msg)


class Peer:
    def __init__(self, port):
        self.sock = socket.create_connection(('127.0.0.1', port), timeout=3)
        self.sock.settimeout(None)
        self.conn = Conn(self.sock)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while True:
                m = self.conn.recv()
                if m is None:
                    return
                self.q.put(m)
        except Exception:
            return

    def send(self, obj):
        self.conn.send(obj)

    def expect(self, t, timeout=3.0):
        end = time.time() + timeout
        while True:
            left = end - time.time()
            if left <= 0:
                raise AssertionError('没等到消息 %s' % t)
            try:
                m = self.q.get(timeout=left)
            except queue.Empty:
                raise AssertionError('没等到消息 %s' % t)
            if m.get('t') == t:
                return m

    def close(self):
        self.conn.close()


OPTS = dict(bot_delay=0.05, start_delay=0.1, result_hold=0.15,
            rematch_delay=0.1, turn_timeout=5.0, depth=2)


def main():
    print('联机测试')
    srv = server.start_servers([0], host='127.0.0.1', log=lambda s: None, **OPTS)
    port = srv.ports[0]
    a = b = c = d = e = None
    try:
        a = Peer(port)
        b = Peer(port)

        ha = a.expect('hello')
        check(ha['game'] == 'xiangqi' and ha['seats'] == 2, '握手带游戏信息')
        b.expect('hello')

        # ---- 入座 / 大厅 / 自动开局 ----
        a.send({'t': 'join', 'name': 'alice'})
        sa = a.expect('seated')
        check(sa['seat'] == 0, '第一个入座是红方(0)')
        lb = a.expect('lobby')
        check(lb['room']['humans'] == 1 and lb['room']['players'][0]['name'] == 'alice',
              '大厅显示 1 人')

        b.send({'t': 'join', 'name': 'bob'})
        sb = b.expect('seated')
        check(sb['seat'] == 1, '第二个入座是黑方(1)')
        lb = b.expect('lobby')
        check(lb['room']['humans'] == 2 and lb['room']['players'][1]['name'] == 'bob',
              '大厅显示 2 人')

        st = a.expect('state')
        check(st['state']['moves'] == [] and st['state']['side'] == 0,
              '人齐自动开局，红先')
        st_b = b.expect('state')
        check(st_b['state']['side'] == 0 and st_b['room']['started'], '双方都收到开局局面')
        check(st['state'] == st_b['state'],
              '服务端下发的棋盘数据双方一致（朝向由各自客户端决定）')

        # ---- 走子 / 校验 ----
        b.send({'t': 'move', 'from': 'b7', 'to': 'e7'})
        err = b.expect('error')
        check('not your turn' in err['msg'], '黑方抢走 -> 报错')

        a.send({'t': 'move', 'from': 'h2', 'to': 'e2'})
        st = a.expect('state')
        check(st['state']['moves'] == [['h2', 'e2']] and st['state']['side'] == 1,
              '红走 h2e2 后轮到黑')
        st = b.expect('state')
        check(st['state']['last'] == ['h2', 'e2'], '黑方也收到同一局面')

        a.send({'t': 'move', 'from': 'e2', 'to': 'e6'})
        err = a.expect('error')
        check('not your turn' in err['msg'], '红方连走 -> 报错')

        b.send({'t': 'move', 'from': 'a9', 'to': 'a5'})
        err = b.expect('error')
        check('illegal move' in err['msg'], '非法着法 -> 报错')

        b.send({'t': 'move', 'from': 'b7', 'to': 'e7'})
        st = a.expect('state')
        check(len(st['state']['moves']) == 2 and st['state']['side'] == 0,
              '黑走 b7e7 后轮到红')
        b.expect('state')

        a.send({'t': 'move', 'from': 'zz', 'to': 'e2'})
        err = a.expect('error')
        check('bad coordinates' in err['msg'], '坏坐标 -> 报错')

        # ---- 房间已满 ----
        c = Peer(port)
        c.expect('hello')
        c.send({'t': 'join', 'name': 'carol'})
        f = c.expect('full')
        check('游戏' in f['msg'], '游戏中第三人 -> full')
        c.close()
        c = None

        # ---- 断线由电脑托管 ----
        b.close()
        b = None
        n = a.expect('notice')
        check('托管' in n['msg'], '黑方断线 -> 通知由电脑托管')

        a.send({'t': 'move', 'from': 'h0', 'to': 'g2'})
        st = a.expect('state')
        check(len(st['state']['moves']) == 3 and st['state']['side'] == 1,
              '红走完轮到黑方（托管）')
        st = a.expect('state', timeout=3.0)
        check(len(st['state']['moves']) == 4 and st['state']['side'] == 0,
              '托管电脑自动替黑方应了一步')

        # ---- 认输 / 局后回大厅 ----
        a.send({'t': 'resign'})
        st = a.expect('state')
        check(st['state']['over'] and st['state']['result'] == 'black'
              and '认输' in st['state']['status'], '红方认输 -> 黑胜')

        lb = a.expect('lobby', timeout=3.0)
        check(lb['room']['humans'] == 1 and lb['room']['players'][1] is None
              and not lb['room']['started'], '局后清掉托管座位，回到大厅')

        # ---- 单人敲 s：电脑补位开局 ----
        a.send({'t': 'start'})
        n = a.expect('notice')
        check('电脑补上' in n['msg'], '发起开局提示电脑补位')
        st = a.expect('state')
        check(st['state']['moves'] == [] and st['room']['players'][1]['bot'],
              '单人开局黑方是电脑')

        a.send({'t': 'move', 'from': 'h0', 'to': 'g2'})
        st = a.expect('state')
        check(len(st['state']['moves']) == 1, '红走一步')
        st = a.expect('state', timeout=3.0)
        check(len(st['state']['moves']) == 2 and st['state']['side'] == 0,
              '电脑自动应一步')

        # ---- 人走光，房间收摊 ----
        a.close()
        a = None
        time.sleep(0.2)

        d = Peer(port)
        d.expect('hello')
        d.send({'t': 'join', 'name': 'dave'})
        sd = d.expect('seated')
        check(sd['seat'] == 0, '人走光后房间清空，新玩家坐回红方')
        lb = d.expect('lobby')
        check(lb['room']['humans'] == 1 and lb['room']['players'][1] is None,
              '新大厅只有 1 人')
        d.close()
        d = None

        # ---- 协议错误 ----
        e = Peer(port)
        e.expect('hello')
        e.sock.sendall(b'not json\n')
        err = e.expect('error')
        check('bad message' in err['msg'], '坏 JSON -> error')
        e.send({'t': 'move', 'from': 'h2', 'to': 'e2'})
        err = e.expect('error')
        check('not seated' in err['msg'], '没入座就走子 -> error')
        e.close()
        e = None
    finally:
        for p in (a, b, c, d, e):
            if p is not None:
                p.close()
        srv.close()

    print()
    if FAILED:
        print('%d 项失败' % len(FAILED))
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
