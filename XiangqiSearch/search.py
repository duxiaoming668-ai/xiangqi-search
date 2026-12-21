"""实战引擎与固定深度剪枝实验。所有公开分值均从红方视角给出。"""
from collections import Counter
from time import perf_counter

from rules import (KING, GUARD, ELEPHANT, HORSE, ROOK, CANNON, PAWN,
                   RED, legal, make, unmake, in_check, key)

MATE = 1_000_000
INF = 2*MATE
VALUE = (0, 0, 210, 210, 410, 900, 450, 100)


def points(piece, i, advanced):
    """把双方的位置统一旋转到向下进攻的坐标系。"""
    side = 1 if piece > 0 else -1
    y, x = divmod(89-i if side == RED else i, 9)
    center = 4-abs(4-x)
    kind = abs(piece)
    score = VALUE[kind]
    if advanced:
        if kind == KING:
            score = -32*y-(0 if center == 4 else 20)
        elif kind == GUARD:
            score += 6 if y == 1 else 0
        elif kind == ELEPHANT:
            score += 14 if center == 4 else 0
        elif kind == HORSE:
            score += 7*center+(-30 if not y else 4*min(y, 6))
        elif kind == ROOK:
            score = 950+3*center+3*min(y, 6)
        elif kind == CANNON:
            score = 460+3*center+18*(center == 4)-26*(y == 9)
        elif kind == PAWN:
            score += 10*(y-3) if y < 5 else 55+12*center-45*(y == 9)
    elif kind == PAWN:
        score += y*6+(70+5*center if y >= 5 else 0)
    elif kind == HORSE:
        score += center*6+min(y, 5)*5
    elif kind == CANNON:
        score += center*3
    elif kind == ROOK:
        score += center*2+min(y, 4)*3
    return side*score


BASIC, POSITION = ({p: [points(p, i, advanced) for i in range(90)]
                    for p in range(-7, 8)} for advanced in (False, True))


def evaluate(board, turn=None, captured=None):
    return sum(BASIC[p][i] for i, p in enumerate(board) if p)


def positional(board, turn=None, captured=None):
    total = 0
    for i, p in enumerate(board):
        if not p:
            continue
        total += POSITION[p][i]
        if abs(p) in (ROOK, HORSE):
            side = 1 if p > 0 else -1
            j = i-9*side
            if abs(p) == ROOK:
                while 0 <= j < 90 and not board[j]:
                    total += 4*side
                    j -= 9*side
            elif 0 <= j < 90 and board[j]:
                total -= 14*side
    if captured is not None and any(b == captured for _, b in legal(board, turn, True)):
        total += turn*VALUE[abs(board[captured])]
    return total


def result(best, score, depth, nodes, cutoffs, start, strategy='', qnodes=0):
    return dict(best={'from': best[0], 'to': best[1]} if best else None,
                score=score, depth=depth, nodes=nodes, cutoffs=cutoffs,
                ms=(perf_counter()-start)*1000, strategy=strategy, qnodes=qnodes)


def search(board, side, depth, pruning=True, history=(), estimate=evaluate, strategy=''):
    if depth not in range(1, 5):
        raise ValueError('深度应为 1 至 4')
    start = perf_counter()
    counts = Counter(history)
    nodes = cutoffs = 0
    best = None

    def priority(move):
        a, b = move
        return 10*VALUE[abs(board[b])]-VALUE[abs(board[a])] if board[b] else 0

    def minimax(turn, left, alpha, beta, captured=None):
        nonlocal nodes, cutoffs, best
        nodes += 1
        k = key(board, turn)
        moves = legal(board, turn)
        if left == 0 or counts[k] >= 2:
            if next(moves, None) is None:
                return -turn*(MATE-depth+left)
            return 0 if counts[k] >= 2 else estimate(board, turn, captured)
        moves = sorted(moves, key=priority, reverse=True)
        if not moves:
            return -turn*(MATE-depth+left)
        counts[k] += 1
        value = -turn*INF
        for i, move in enumerate(moves):
            taken = make(board, move)
            child = minimax(-turn, left-1, alpha, beta, move[1] if taken else None)
            unmake(board, move, taken)
            if turn*child > turn*value:
                value = child
                if left == depth:
                    best = move
            if pruning:
                if turn == RED:
                    alpha = max(alpha, value)
                else:
                    beta = min(beta, value)
                if alpha >= beta and i+1 < len(moves):
                    cutoffs += 1
                    break
        counts[k] -= 1
        if not counts[k]:
            del counts[k]
        return value

    score = minimax(side, depth, -INF, INF)
    return result(best, score, depth, nodes, cutoffs, start, strategy)


def challenge(board, side, history, seconds=1.7):
    start = perf_counter()
    counts = Counter(history)
    preferred, killers = {}, {}
    nodes = qnodes = cutoffs = 0

    def negamax(turn, left, ply, alpha, beta):
        nonlocal nodes, qnodes, cutoffs
        nodes += 1
        if nodes % 128 == 0 and (nodes >= 288000 or perf_counter()-start >= seconds):
            raise TimeoutError
        k = key(board, turn)
        if left <= 0:
            qnodes += 1
        # 静态搜索只跟进吃子，正在被将时则搜索全部应手。
        captures = left <= 0 and not in_check(board, turn)
        moves = list(legal(board, turn, captures))
        if not moves and (not captures or next(legal(board, turn), None) is None):
            return ply-MATE
        if counts[k] >= 2:
            return 0
        if left <= -8:
            return turn*positional(board)
        value = -INF
        if captures:
            value = turn*positional(board)
            if value >= beta or not moves:
                return value
            alpha = max(alpha, value)

        def priority(move):
            a, b = move
            if move == preferred.get(k):
                return 100000
            if board[b]:
                return 10000+VALUE[abs(board[b])]*10-VALUE[abs(board[a])]
            if move == killers.get(ply):
                return 5000
            table = POSITION[board[a]]
            return turn*(table[b]-table[a])

        moves.sort(key=priority, reverse=True)
        counts[k] += 1
        best = None
        for i, move in enumerate(moves):
            taken = make(board, move)
            try:
                score = -negamax(-turn, left-1, ply+1, -beta, -alpha)
            finally:
                # 即使搜索超时也必须逐层撤销。
                unmake(board, move, taken)
            if score > value:
                value, best = score, move
            alpha = max(alpha, score)
            if alpha >= beta and i+1 < len(moves):
                cutoffs += 1
                if not taken:
                    killers[ply] = move
                break
        if best:
            preferred[k] = best
        counts[k] -= 1
        if not counts[k]:
            del counts[k]
        return value

    completed = 0
    best = None
    for depth in range(1, 8):
        try:
            score = side*negamax(side, depth, 0, -INF, INF)
        except TimeoutError:
            break
        completed, best = depth, preferred.get(key(board, side))
        if not best or abs(score) > MATE-100:
            break
    strategy = '迭代加深 Alpha-Beta + 静态搜索'
    if not completed:
        return search(board, side, 1, False, history, positional, strategy)
    return result(best, score, completed, nodes, cutoffs, start, strategy, qnodes)


def choose_move(board, side, level, history=()):
    if level == 2:
        return search(board, side, 1, False, history, evaluate, '一步贪心')
    if level == 3:
        return search(board, side, 2, False, history, positional, '两层 Minimax')
    if level == 4:
        return challenge(board, side, history)
    raise ValueError('难度应为 2、3 或 4')
