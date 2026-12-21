"""在 PyCharm 中右键运行 main.py。关闭服务请按停止按钮或 Ctrl+C。"""
import sys
sys.dont_write_bytecode = True

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from controller import handle
from view import grid
from audio_fx import audio

ROOT = Path(__file__).resolve().parent
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8').replace('<!--grid-->', grid())
STATIC = {'/': ('text/html', PAGE.encode())}
for asset in (ROOT / 'src').glob('*.css'):
    STATIC['/src/' + asset.name] = 'text/css', asset.read_bytes()
for kind in range(4):
    STATIC[f'/sound/{kind}'] = 'audio/wav', audio(kind)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, mime, content, code=200):
        try:
            self.send_response(code)
            self.send_header('Content-Type', mime + '; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # 浏览器在悔棋或重开时取消了请求

    def do_GET(self):
        if self.path == '/favicon.ico':
            return self.reply('image/x-icon', b'', 204)
        if self.path not in STATIC:
            return self.send_error(404)
        self.reply(*STATIC[self.path])

    def do_POST(self):
        origin = 'http://127.0.0.1:' + str(self.server.server_port)
        if (self.path != '/game' or self.headers.get('Origin', origin) != origin
                or self.headers.get_content_type() != 'application/json'):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 1048576:
                raise ValueError
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError
            data = handle(request)
        except (ValueError, TypeError, KeyError):
            return self.reply('application/json', b'{}', 400)
        self.reply('application/json', json.dumps(data, ensure_ascii=False).encode())


def main():
    # 自动分配空闲端口，项目所在路径和 PyCharm 工作目录均不影响启动。
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print('中国象棋已启动，浏览器访问', url, flush=True)
        if '--no-browser' not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
