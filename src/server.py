#!/usr/bin/env python3
"""ARA 426 Pulse — lightweight, local-first endpoint monitor."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from pathlib import Path
import ipaddress, json, os, socket, sqlite3, threading, time

_BASE = Path(__file__).resolve().parent
# Local: src/server.py -> raiz do projeto. Docker: /app/server.py -> /app.
ROOT = _BASE.parent if (_BASE.parent / 'web').is_dir() else _BASE
DB_PATH = Path(os.environ.get('ARA426_DB', ROOT / 'pulse.db'))
# Privacidade: escuta só neste computador, salvo HOST explícito (ex.: Docker).
HOST = os.environ.get('HOST', '127.0.0.1')
PORT = int(os.environ.get('PORT', '4260'))
INTERVAL = max(15, int(os.environ.get('CHECK_INTERVAL', '60')))
LOCK = threading.Lock()


def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('''CREATE TABLE IF NOT EXISTS monitors (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
        created_at INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT, monitor_id INTEGER NOT NULL,
        checked_at INTEGER NOT NULL, ok INTEGER NOT NULL, status_code INTEGER,
        latency_ms INTEGER, detail TEXT, FOREIGN KEY(monitor_id) REFERENCES monitors(id) ON DELETE CASCADE)''')
    conn.commit()
    return conn


def public_url(raw):
    parsed = urlparse(raw.strip())
    if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Use uma URL HTTP ou HTTPS válida, sem credenciais.')
    if len(raw) > 2048:
        raise ValueError('A URL excede o limite de 2048 caracteres.')
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80), type=socket.SOCK_STREAM)
        if not addresses:
            raise ValueError('O domínio não resolveu para um endereço.')
        for item in addresses:
            ip = ipaddress.ip_address(item[4][0].split('%')[0])
            if not ip.is_global:
                raise ValueError('Endereços locais ou privados não podem ser monitorados.')
    except socket.gaierror:
        raise ValueError('Não foi possível encontrar esse domínio.')
    return parsed.geturl()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def perform_check(monitor_id, url):
    checked_at = int(time.time())
    started = time.monotonic()
    code, detail, ok = None, '', False
    try:
        safe = public_url(url)
        req = Request(safe, headers={'User-Agent': 'ARA-426-Pulse/1.0', 'Accept': '*/*'}, method='GET')
        try:
            with build_opener(NoRedirect).open(req, timeout=8) as response:
                code = response.status
                ok = 200 <= code < 400
                detail = 'Resposta recebida' if ok else f'HTTP {code}'
        except HTTPError as exc:
            code = exc.code
            ok = 200 <= code < 400
            detail = 'Resposta recebida' if ok else f'HTTP {code}'
    except (ValueError, URLError, TimeoutError, OSError) as exc:
        detail = str(exc.reason) if isinstance(exc, URLError) else str(exc)
        detail = detail[:180] or 'Falha de conexão'
    latency = round((time.monotonic() - started) * 1000)
    with LOCK:
        conn = db()
        conn.execute('INSERT INTO checks(monitor_id,checked_at,ok,status_code,latency_ms,detail) VALUES(?,?,?,?,?,?)',
                     (monitor_id, checked_at, int(ok), code, latency, detail))
        conn.execute('DELETE FROM checks WHERE id IN (SELECT id FROM checks WHERE monitor_id=? ORDER BY checked_at DESC LIMIT -1 OFFSET 100)', (monitor_id,))
        conn.commit(); conn.close()
    return {'ok': ok, 'status_code': code, 'latency_ms': latency, 'detail': detail, 'checked_at': checked_at}


def snapshot():
    conn = db()
    monitors = conn.execute('SELECT * FROM monitors ORDER BY id DESC').fetchall()
    output = []
    for row in monitors:
        latest = conn.execute('SELECT * FROM checks WHERE monitor_id=? ORDER BY checked_at DESC LIMIT 1', (row['id'],)).fetchone()
        history = conn.execute('SELECT ok,latency_ms,checked_at FROM checks WHERE monitor_id=? ORDER BY checked_at DESC LIMIT 24', (row['id'],)).fetchall()
        output.append({'id': row['id'], 'name': row['name'], 'url': row['url'], 'enabled': bool(row['enabled']),
          'latest': dict(latest) if latest else None, 'history': [dict(item) for item in reversed(history)]})
    conn.close()
    return output


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / 'web'), **kwargs)

    def log_message(self, fmt, *args):
        print('[ARA426] ' + fmt % args)

    def send_json(self, payload, status=200):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data))); self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff'); self.end_headers(); self.wfile.write(data)

    def body(self):
        size = int(self.headers.get('Content-Length', '0'))
        if size > 8192: raise ValueError('Requisição muito grande.')
        return json.loads(self.rfile.read(size) or b'{}')

    def do_GET(self):
        if self.path == '/api/monitors':
            return self.send_json({'monitors': snapshot(), 'interval_seconds': INTERVAL})
        return super().do_GET()

    def do_POST(self):
        try:
            if self.path == '/api/monitors':
                data = self.body()
                name = str(data.get('name', '')).strip()[:60]
                url = public_url(str(data.get('url', '')))
                if not name: return self.send_json({'error': 'Informe um nome para o monitor.'}, 400)
                conn = db()
                try:
                    cur = conn.execute('INSERT INTO monitors(name,url,created_at) VALUES(?,?,?)', (name, url, int(time.time())))
                    conn.commit(); monitor_id = cur.lastrowid
                except sqlite3.IntegrityError:
                    conn.close(); return self.send_json({'error': 'Essa URL já está sendo monitorada.'}, 409)
                conn.close()
                result = perform_check(monitor_id, url)
                return self.send_json({'monitor_id': monitor_id, 'check': result}, 201)
            if self.path.startswith('/api/monitors/') and self.path.endswith('/check'):
                monitor_id = int(self.path.split('/')[-2])
                conn = db(); row = conn.execute('SELECT id,url FROM monitors WHERE id=?', (monitor_id,)).fetchone(); conn.close()
                if not row: return self.send_json({'error': 'Monitor não encontrado.'}, 404)
                return self.send_json({'check': perform_check(row['id'], row['url'])})
            return self.send_json({'error': 'Rota não encontrada.'}, 404)
        except (ValueError, json.JSONDecodeError) as exc:
            return self.send_json({'error': str(exc) or 'Dados inválidos.'}, 400)

    def do_DELETE(self):
        if self.path.startswith('/api/monitors/'):
            try: monitor_id = int(self.path.rsplit('/', 1)[-1])
            except ValueError: return self.send_json({'error': 'ID inválido.'}, 400)
            conn = db(); conn.execute('DELETE FROM checks WHERE monitor_id=?', (monitor_id,))
            cur = conn.execute('DELETE FROM monitors WHERE id=?', (monitor_id,)); conn.commit(); conn.close()
            return self.send_json({'deleted': cur.rowcount > 0})
        return self.send_json({'error': 'Rota não encontrada.'}, 404)


def monitor_loop():
    while True:
        time.sleep(INTERVAL)
        try:
            conn = db(); rows = conn.execute('SELECT id,url FROM monitors WHERE enabled=1').fetchall(); conn.close()
            for row in rows: perform_check(row['id'], row['url'])
        except Exception as exc: print(f'[ARA426] scheduler: {exc}')

if __name__ == '__main__':
    db().close()
    threading.Thread(target=monitor_loop, daemon=True).start()
    print(f'ARA 426 Pulse online em http://{HOST}:{PORT} (intervalo {INTERVAL}s)')
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
