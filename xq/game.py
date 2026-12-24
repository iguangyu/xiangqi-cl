"""一局棋的状态：走子、悔棋、胜负判定。

胜负口径（按中国象棋规则，注意跟国际象棋不一样）：
    · 将死          -> 被将死方输
    · 困毙（无子可动）-> 无子可动方输，不是和棋
    · 同一局面三次  -> 和棋
长将判负没做，见 README 的 TODO。
"""

from .board import (RED, BLACK, EMPTY, from_fen, start_board, to_fen,
                    make, unmake, in_check, iccs)
from .moves import legal as legal_moves, is_legal
from .notation import to_cn


class Game:
    def __init__(self, fen=None):
        self.board = from_fen(fen) if fen else start_board()
        self.side = RED
        self.history = []        # [{mv, cap, piece, cn, side}]
        self.fens = [to_fen(self.board)]
        self.result = None       # None / RED / BLACK / 'draw'
        self.reason = ''

    # ---------------- 查询 ----------------

    def legal(self):
        return legal_moves(self.board, self.side)

    def moves_from(self, idx):
        return [b for a, b in self.legal() if a == idx]

    def at(self, idx):
        return self.board[idx]

    @property
    def over(self):
        return self.result is not None

    # ---------------- 走子 ----------------

    def push(self, mv):
        if self.over:
            raise ValueError('game is over')
        a, b = mv
        if self.board[a] == EMPTY:
            raise ValueError('no piece at %s' % iccs(a))
        if self.board[a].isupper() != (self.side == RED):
            raise ValueError('not your piece at %s' % iccs(a))
        if not is_legal(self.board, self.side, mv):
            raise ValueError('illegal move: %s%s' % (iccs(a), iccs(b)))

        cn = to_cn(self.board, mv, self.side)
        mover = self.side
        cap, piece = make(self.board, mv)
        self.history.append({'mv': mv, 'cap': cap, 'piece': piece,
                             'cn': cn, 'side': mover})
        self.side ^= 1
        self.fens.append(to_fen(self.board))
        self._check_end()
        return cn

    def pop(self):
        if not self.history:
            return None
        rec = self.history.pop()
        unmake(self.board, rec['mv'], rec['cap'], rec['piece'])
        self.side ^= 1
        self.fens.pop()
        self.result = None
        self.reason = ''
        return rec

    # ---------------- 判定 ----------------

    def _check_end(self):
        opp = self.side
        if not legal_moves(self.board, opp):
            self.result = RED if opp == BLACK else BLACK
            self.reason = '将死' if in_check(self.board, opp) else '困毙'
            return
        key = self.fens[-1]
        if self.fens.count(key) >= 3:
            self.result = 'draw'
            self.reason = '三次重复局面'

    def status(self):
        if self.result == 'draw':
            return '和棋 · ' + self.reason
        if self.result == RED:
            return '红胜 · ' + self.reason
        if self.result == BLACK:
            return '黑胜 · ' + self.reason
        who = '红方' if self.side == RED else '黑方'
        return who + '走棋'
