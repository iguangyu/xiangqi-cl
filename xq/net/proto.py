"""联机协议：TCP 上的按行 JSON（UTF-8）。

客户端 -> 服务端
    {"t":"join","name":"..."}          入座
    {"t":"start"}                      开局（空位由电脑补上）
    {"t":"move","from":"h2","to":"e2"} 走子（ICCS 坐标）
    {"t":"resign"}                     认输
    {"t":"leave"}                      离开

服务端 -> 客户端
    {"t":"hello", ...}                 握手
    {"t":"seated","seat":0,"room":...} 入座成功（0=红方 1=黑方）
    {"t":"lobby","room":...}           大厅信息
    {"t":"state","state":...,"room":...} 局面（走子/开局/结束都推这个）
    {"t":"notice","msg":"..."}         通知
    {"t":"error","msg":"..."}          出错
    {"t":"full","msg":"..."}           房间满 / 正在游戏中
"""

import json
import socket
import threading

MAX_LINE = 1 << 20


class Conn:
    """一条按行收发 JSON 的连接。send 可在多线程里调用。"""

    def __init__(self, sock):
        self.sock = sock
        self._buf = b''
        self._wlock = threading.Lock()
        self.seat = -1

    def send(self, obj):
        try:
            data = (json.dumps(obj, ensure_ascii=False,
                               separators=(',', ':')) + '\n').encode('utf-8')
        except (TypeError, ValueError):
            return False
        with self._wlock:
            try:
                self.sock.sendall(data)
                return True
            except OSError:
                return False

    def recv(self):
        """读一条消息。EOF 返回 None；格式错误抛 ValueError（坏行已丢弃）。"""
        while True:
            i = self._buf.find(b'\n')
            if i >= 0:
                line = self._buf[:i]
                self._buf = self._buf[i + 1:]
                if not line.strip():
                    continue
                try:
                    return json.loads(line.decode('utf-8', 'replace'))
                except ValueError:
                    raise ValueError('bad json')
            chunk = self.sock.recv(4096)
            if not chunk:
                return None
            self._buf += chunk
            if len(self._buf) > MAX_LINE:
                self._buf = b''
                raise ValueError('message too large')

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass
