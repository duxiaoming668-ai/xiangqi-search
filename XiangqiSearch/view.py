"""用 Python 生成棋盘、棋谱、搜索分析和落子反馈。"""
import math
from collections import Counter
from rules import KING, RED, name


def color(side):
    return '红方' if side > 0 else '黑方'


def ink(side):
    return 'red' if side > 0 else 'black'


def grid():
    paths = [f'M80 {80+100*i}h800' for i in range(10)]
    for i in range(9):
        paths.append(f'M{80+100*i} 80' + ('v900' if i in (0, 8) else 'v400m0 100v400'))
    for y in (80, 780):
        paths.append(f'M380 {y}l200 200m0 -200l-200 200')
    for y in (2, 3, 6, 7):
        for x in ((1, 7) if y in (2, 7) else range(0, 9, 2)):
            for dx in (-1, 1):
                for dy in (-1, 1):
                    if 0 <= x+dx <= 8:
                        paths.append(f'M{80+x*100+dx*20} {80+y*100+dy*7}h{-13*dx}v{13*dy}')
    return ('<g fill="none" stroke="currentColor"><path stroke-width="2.4" d="'
            + ''.join(paths) + '"/><rect x="71" y="71" width="818" height="918" stroke-width="4"/></g>')


def board_html(game, state, status, targets, animate):
    last = game.history[-1]['move'] if game.history else {}
    selected = state['selected']
    cells = []
    for i in range(90):
        sq = 89-i if state['flip'] else i
        p = game.board[sq]
        classes = ['cell']
        label = color(p)[0]+name(p) if p else '空位'
        if sq in targets.get(selected, ()):
            classes.append('capture' if p else 'target')
            label += ' 可走'
        if sq == selected:
            classes.append('chosen')
        if sq == state['hint']:
            classes.append('suggest')
        if sq == last.get('from'):
            classes.append('origin')
        if sq == last.get('to'):
            classes.append('last')
            if animate:
                classes.append('landing')
        if p == game.side*KING and status['reason'] in ('将军', '将死'):
            classes.append('check')
        piece = f'<span class="piece {ink(p)}"><span>{name(p)}</span></span>' if p else ''
        cells.append(f'<button class="{" ".join(classes)}" data-square="{sq}" '
                     f'aria-pressed="{str(sq == selected).lower()}" '
                     f'aria-label="{sq//9+1}行{sq%9+1}列 {label}" '
                     f'style="left:{(80+i%9*100)/9.6}%;top:{(80+i//9*100)/10.6}%">{piece}</button>')
    return ''.join(cells)


def records(history):
    counts = {1: Counter(), -1: Counter()}
    entries = []
    for item in history:
        side, taken = item['side'], item['taken']
        tags = ''
        if taken:
            counts[side][taken] += 1
            tags += f'<span class="event">吃{name(taken)}</span>'
        if item['check']:
            tags += '<span class="event threat">将军</span>'
        entries.append(f'<b class="{ink(side)}">{item["text"]}{"<br>" if tags else ""}{tags}</b>')
    if len(entries) % 2:
        entries.append('<b class="black">…</b>')
    rows = ''.join(f'<li><span>{i//2+1}.</span>{entries[i]}{entries[i+1]}</li>'
                   for i in range(0, len(entries), 2))
    summary = ''
    for side, pieces in counts.items():
        if pieces:
            summary += f'<div><strong>{color(side)}吃 {sum(pieces.values())} 子</strong>'
            for piece, n in pieces.items():
                number = f'<small>{n}</small>' if n > 1 else ''
                summary += f'<i class="{ink(piece)}">{name(piece)}{number}</i>'
            summary += '</div>'
    return rows, summary


def analysis(report, ended, busy):
    def metric(label, value):
        return f'<div class="data"><span>{label}</span><strong>{value}</strong></div>'

    def bar(width, cls=''):
        return f'<div class="bar"><div class="{cls}" style="width:{width}%"></div></div>'

    if busy:
        return '当前局面', '', '正在对比两种搜索…' if busy == 'compare' else '正在搜索最佳走法…'
    if not report:
        if ended:
            return '对局结束', '', '本局已结束，可以悔棋或重新开局。'
        return '当前局面', '', '<p>落子或点击提示后查看实战策略。下方教学实验固定使用基础估值和 3 层搜索，仅改变剪枝开关。</p>'
    p, plain = report['decision'], report['plain']
    score = p['score']
    value = ('红胜' if score > 0 else '黑胜') if abs(score) > 900000 else f'{score:+}' if score else '0'
    title = {'ai':'电脑', 'compare':'教学对比', 'hint':'提示'}[report['type']]
    if plain:
        ratio = 100*p['nodes']/plain['nodes']
        same = all(plain[k] == p[k] for k in ('best', 'score'))
        body = metric('Minimax', f'{plain["nodes"]:,} 节点')+bar(100)
        body += metric('Alpha-Beta', f'{p["nodes"]:,} 节点')+bar(ratio, 'pruned')
        body += f'<p>{"走法与评分一致" if same else "结果不一致"} · 少访问 {100-ratio:.1f}% 节点</p>'
        body += f'<p>截断 {p["cutoffs"]} 次 · 用时 {plain["ms"]:.1f} → {p["ms"]:.1f} ms</p>'
    else:
        body = f'<p>{p["strategy"]}</p>'+metric('访问节点', f'{p["nodes"]:,}')
        if p['qnodes']:
            body += metric('其中静态搜索', f'{p["qnodes"]:,}')+metric('剪枝截断', f'{p["cutoffs"]:,} 次')
        body += metric('搜索用时', f'{p["ms"]:.1f} ms')
    return title+' · '+report['text'], f'{p["depth"]} 层 · 评分 {value}', body


def impact(item, flipped, status, reduced):
    move = item['move']
    a, b = (89-n if flipped else n for n in (move['from'], move['to']))
    dx, dy = a%9-b%9, a//9-b//9
    x, y = 80+b%9*100, 80+b//9*100
    distance = math.hypot(dx, dy)
    travel = 0 if reduced else round(210+26*distance)
    taken, check = item['taken'], item['check']
    side, piece = item['side'], item['piece']
    css = (f'--impact:{travel}ms;--x:{x/9.6}cqw;--y:{y/9.6}cqw;'
           f'--dx:{dx*100/9.6}cqw;--dy:{dy*100/9.6}cqw;--bounce:{.85 if taken else .92}')
    html = note = ''
    if travel:
        html += (f'<span class="move-trace" style="width:{distance*100/9.6}cqw;'
                 f'transform:rotate({math.atan2(dy,dx)}rad)"></span><span class="impact-ring"></span>')
        if taken:
            html += (f'<span class="fallen {ink(taken)}" style="--spin:{26 if dx<0 else -26}deg">'
                     f'{name(taken)}</span><span class="impact-sparks"></span>')
    if taken:
        note = color(side)[0]+name(piece)+'吃'+color(taken)[0]+name(taken)
        below = y < 200 or (check and 530 < y < 740)
        html += (f'<span class="capture-note" style="left:{max(130,min(830,x))/9.6}cqw;'
                 f'top:{(y+(95 if below else -95))/9.6}cqw">{note}</span>')
    if status['reason']:
        html += f'<span class="check-banner">{status["reason"]}</span>'
    return dict(html=html, css=css, side=ink(side), capture=bool(taken), travel=travel,
                audio=int(bool(taken))+2*int(check),
                announcement='，'.join(filter(None, (color(side)+item['text'], note, status['reason']))),
                pause=travel+(1300 if status['reason'] else 960 if taken else 310))


def render(game, state, moved, reduced, message):
    snapshot = game.snapshot()
    status = snapshot['status']
    winner, reason = status['winner'], status['reason']
    ended = winner is not None
    side = game.side
    computer, level = state['computer'], state['level']
    busy = state['busy']
    if ended:
        title = color(winner)+'胜' if winner else '和棋'
        detail = reason
    else:
        thinking = busy == 'ai'
        title = color(side)+'被将军' if reason else '电脑思考中' if thinking else color(side)+'走棋'
        detail = '双人对弈' if not computer else '你执红方'
        if thinking:
            detail = '电脑应将中' if reason else '电脑执黑'
    badge = winner if ended else side
    number = (len(game.history)-int(ended))//2+1
    rows, captures = records(game.history)
    heading, depth, result = analysis(state['report'], ended, busy)
    strategies = {2:'一步贪心 · 优先眼前收益', 3:'两层 Minimax · 预判对手回击', 4:'迭代加深 · 追算连续吃子与应将'}
    fx = impact(game.history[-1], state['flip'], status, reduced) if moved else None
    return dict(
        html=dict(points=board_html(game, state, status, snapshot['targets'], moved and not reduced),
                  badge=name(badge) if badge else '和', turn=title, detail=f'第 {number} 回合 · {detail}',
                  moves=rows, captures=captures, strategy=strategies[level],
                  analysisTitle=heading, depthLabel=depth, results=result),
        hidden=dict(level=not computer, strategy=not computer, twoInfo=computer,
                    captures=not captures, empty=bool(rows), moves=not rows),
        pressed=dict(computer=computer, local=not computer, **{f'level{i}':i == level for i in (2,3,4)}),
        disabled=dict(undo=not rows, hint=ended or bool(busy), compare=ended or bool(busy)),
        classes={'#badge':['dark',badge <= 0], '.status':['threat', bool(reason)]},
        fx=fx, message=message, next=busy)
