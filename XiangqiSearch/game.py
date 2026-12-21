"""每次从本标签页的着法序列恢复对局，避免不同窗口或过期搜索互相干扰。"""
from rules import RED, initial, key, legal, make, unmake, in_check, notation
from search import search, choose_move


class Game:
    def __init__(self):
        self.board = initial()
        self.side = RED
        self.history = []
        self.keys = []

    def status(self):
        check = in_check(self.board, self.side)
        if next(legal(self.board, self.side), None) is None:
            return dict(winner=-self.side, reason='将死' if check else '困毙')
        if self.keys.count(key(self.board, self.side)) >= 2:
            return dict(winner=0, reason='三次重复')
        return dict(winner=None, reason='将军' if check else '')

    def play(self, move):
        a, b = move
        if not all(type(i) is int and 0 <= i < 90 for i in move):
            raise ValueError('交点越界')
        if self.keys.count(key(self.board, self.side)) >= 2 or move not in legal(
                self.board, self.side, source=a):
            raise ValueError('不合法的走法')
        self.keys.append(key(self.board, self.side))
        entry = dict(move={'from': a, 'to': b}, piece=self.board[a],
                     text=notation(self.board, move), side=self.side)
        entry['taken'] = make(self.board, move)
        self.side *= -1
        entry['check'] = in_check(self.board, self.side)
        self.history.append(entry)

    def undo(self, computer):
        while self.history:
            item = self.history.pop()
            self.keys.pop()
            m = item['move']
            unmake(self.board, (m['from'], m['to']), item['taken'])
            self.side = item['side']
            if not computer or self.side == RED:
                break

    def snapshot(self):
        status = self.status()
        targets = {}
        if status['winner'] is None:
            for a, b in legal(self.board, self.side):
                targets.setdefault(a, []).append(b)
        return dict(board=self.board, side=self.side, history=self.history,
                    status=status, targets=targets)

    def analyze(self, action, level):
        if self.status()['winner'] is not None:
            raise ValueError('对局已结束')
        plain = None
        if action == 'compare':
            plain = search(self.board, self.side, 3, False, self.keys)
            decision = search(self.board, self.side, 3, True, self.keys)
        else:
            decision = choose_move(self.board, self.side, level, self.keys)
        best = decision['best']
        move = best['from'], best['to']
        data = dict(type=action, plain=plain, decision=decision,
                    text=notation(self.board, move))
        if action == 'ai':
            self.play(move)

        return data
