"""每个请求携带 Python 签发的局面快照。过期的搜索响应不会改变新局面。"""
import hashlib
import hmac
import json
import secrets
from game import Game
from view import render, color

SECRET = secrets.token_bytes(32)


def pack(state):
    body = json.dumps(state, separators=(',', ':'))
    return hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()+body


def unpack(token):
    if not token:
        return dict(moves=[], computer=True, level=3, flip=False, selected=None,
                    hint=None, report=None, busy=None)
    sig, body = token[:64], token[64:]
    if not hmac.compare_digest(sig, hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()):
        raise ValueError('局面校验失败')
    return json.loads(body)


def handle(request):
    state = unpack(request.get('state'))
    game = Game()
    for pair in state['moves']:
        game.play(tuple(pair))
    action = request['action']
    moved = False
    message = ''
    selected = state['selected']
    if action in ('computer', 'local', 'restart'):
        mode = state['computer'] if action == 'restart' else action == 'computer'
        if mode != state['computer'] or action == 'restart':
            if game.history and not request.get('confirmed'):
                return dict(question='重新开局？' if action == 'restart' else '切换对弈模式？')
            state.update(computer=mode, selected=None, hint=None, report=None, busy=None)
            game = Game()
    elif action == 'undo':
        game.undo(state['computer'])
        state.update(selected=None, hint=None, report=None, busy=None)
    elif action == 'flip':
        state['flip'] = not state['flip']
    elif action in ('level2', 'level3', 'level4'):
        state.update(level=int(action[-1]), report=None, selected=None, hint=None, busy=None)
    elif action == 'escape':
        state.update(selected=None, hint=None)
    elif action in ('hint', 'compare') and not state['busy'] and game.status()['winner'] is None:
        state['busy'] = action
    elif action == 'continue' and state['busy']:
        task = state['busy']
        report = game.analyze(task, state['level'] if state['computer'] else 3)
        state.update(report=report, busy=None)
        if task == 'ai':
            moved = True
        elif task == 'hint':
            best = report['decision']['best']
            state.update(selected=best['from'], hint=best['to'])
            message = '建议走法 · '+report['text']
    elif type(action) is int and 0 <= action < 90:
        if game.status()['winner'] is None and state['busy'] != 'ai':
            state['busy'] = None
            targets = game.snapshot()['targets']
            if game.board[action]*game.side > 0:
                state.update(selected=None if selected == action else action, hint=None)
                if state['selected'] is not None and action not in targets:
                    message = '这枚棋子当前无合法走法'
            elif action in targets.get(selected, ()):
                game.play((selected, action))
                moved = True
                state.update(selected=None, hint=None, report=None)
            elif selected is not None:
                message = '不能这样走，请选择标记的位置'
            elif game.board[action]:
                message = '现在轮到'+color(game.side)
    if state['computer'] and game.side < 0 and game.status()['winner'] is None:
        state['busy'] = 'ai'
    state['moves'] = [(m['move']['from'], m['move']['to']) for m in game.history]
    response = render(game, state, moved, request.get('reduced', False), message)
    response['state'] = pack(state)
    return response
