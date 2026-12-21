"""中国象棋走法与记谱。左上角为 0，向右加 1，向下加 9。"""
RED, BLACK = 1, -1
KING, GUARD, ELEPHANT, HORSE, ROOK, CANNON, PAWN = range(1, 8)
ORTHO = ((0, -1), (1, 0), (0, 1), (-1, 0))
DIAG = ((1, 1), (1, -1), (-1, 1), (-1, -1))
JUMPS = ((1, 2), (-1, 2), (1, -2), (-1, -2),
         (2, 1), (2, -1), (-2, 1), (-2, -1))


def initial():
    back = [ROOK, HORSE, ELEPHANT, GUARD, KING, GUARD, ELEPHANT, HORSE, ROOK]
    board = [-p for p in back] + [0] * 72 + back
    for i in (19, 25):
        board[i], board[89-i] = -CANNON, CANNON
    for i in range(27, 36, 2):
        board[i], board[89-i] = -PAWN, PAWN
    return board


def name(piece):
    return (' 帅仕相马车炮兵' if piece > 0 else ' 将士象马车炮卒')[abs(piece)]


def make(board, move):
    a, b = move
    taken = board[b]
    board[b], board[a] = board[a], 0
    return taken


def unmake(board, move, taken):
    a, b = move
    board[a], board[b] = board[b], taken


def key(board, side):
    return side, tuple(board)


def inside(x, y):
    return 0 <= x < 9 and 0 <= y < 10


def ray(i, dx, dy):
    y, x = divmod(i, 9)
    while inside(x+dx, y+dy):
        x, y = x+dx, y+dy
        yield y*9+x


# 预计算直线和短程着法。马腿与象眼记录为阻挡点，其他着法无需检查阻挡点。
RAYS = [[tuple(ray(i, *d)) for d in ORTHO] for i in range(90)]
ATTACKERS = [[] for _ in range(90)]


def steps(i, piece):
    y, x = divmod(i, 9)
    side = RED if piece > 0 else BLACK
    kind = abs(piece)
    if kind == HORSE:
        for dx, dy in JUMPS:
            if inside(x+dx, y+dy):
                dest = i+9*dy+dx
                leg = i+9*int(dy/2)+int(dx/2)
                if side == RED:
                    ATTACKERS[dest].append((i, leg))
                yield dest, leg
    elif kind == ELEPHANT:
        for dx, dy in DIAG:
            if inside(x+2*dx, y+2*dy) and (y+2*dy >= 5) == (side == RED):
                yield i+18*dy+2*dx, i+9*dy+dx
    elif kind in (KING, GUARD):
        for dx, dy in (ORTHO if kind == KING else DIAG):
            if 3 <= x+dx <= 5 and (7 <= y+dy <= 9 if side == RED else 0 <= y+dy <= 2):
                yield i+9*dy+dx, None
    elif kind == PAWN:
        if inside(x, y-side):
            yield i-9*side, None
        if (y < 5) == (side == RED):
            if x:
                yield i-1, None
            if x < 8:
                yield i+1, None


STEPS = {p: [tuple(steps(i, p)) for i in range(90)] for p in range(-7, 8)}


def in_check(board, side):
    """从将帅位置反查车、炮、卒、马及将帅照面。"""
    k = board.index(side * KING)
    for direction, line in enumerate(RAYS[k]):
        screen = False
        for sq in line:
            p = board[sq]
            if not p:
                continue
            if screen:
                if p == -side*CANNON:
                    return True
                break
            if p == -side*ROOK or (direction % 2 == 0 and p == -side*KING):
                return True
            if p == -side*PAWN and sq == line[0] and sq != k+9*side:
                return True
            screen = True
    for sq, leg in ATTACKERS[k]:
        if board[sq] == -side*HORSE and not board[leg]:
            return True
    return False


def candidates(board, side, captures=False, source=None):
    for a in (range(90) if source is None else (source,)):
        p = board[a]
        kind = p * side
        if kind <= 0:
            continue
        if kind in (ROOK, CANNON):
            for line in RAYS[a]:
                screen = False
                for b in line:
                    if not board[b]:
                        if not screen and not captures:
                            yield a, b
                    elif kind == CANNON and not screen:
                        screen = True
                    else:
                        if board[b]*side < -1:
                            yield a, b
                        break
        else:
            for b, block in STEPS[p][a]:
                if block is not None and board[block]:
                    continue
                if board[b]*side < -1 or (not captures and not board[b]):
                    yield a, b


def legal(board, side, captures=False, source=None):
    """先试走再还原，保证调用者只取第一步时棋盘也处于原状态。"""
    for move in candidates(board, side, captures, source):
        taken = make(board, move)
        safe = not in_check(board, side)
        unmake(board, move, taken)
        if safe:
            yield move


def notation(board, move):
    a, b = move
    piece = board[a]
    side = RED if piece > 0 else BLACK

    def num(n):
        return '零一二三四五六七八九'[n] if side == RED else str(n)

    def file(i):
        return num(9-i%9 if side == RED else i%9+1)

    dy = b//9-a//9
    action = '平' if not dy else '进' if dy*side < 0 else '退'
    last = file(b) if not dy or a%9 != b%9 else num(abs(dy))
    same = [i for i in range(a%9, 90, 9) if board[i] == piece][::side]
    first = name(piece)+file(a)
    if len(same) > 1 and abs(piece) not in (GUARD, ELEPHANT):
        order = ('', '', '前后', '前中后', '前二三后', '前二三四后')[len(same)]
        first = order[same.index(a)]+name(piece)
        if abs(piece) == PAWN:
            first += file(a)
    return first+action+last
