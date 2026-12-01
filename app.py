"""Acortador de URLs minimo, pensado para correr en Google Cloud Run.

Solo libreria estandar de Python. Guarda en SQLite (ruta en DB_PATH).
Endpoints:
  POST   /api/links          {"url": "...", "code": "opcional"} -> crea enlace
  GET    /api/links          lista enlaces con clics
  GET    /api/links/<code>   estadisticas de un enlace
  DELETE /api/links/<code>   borra un enlace
  GET    /<code>             redirige (302) y cuenta el clic
  GET    /healthz            chequeo de salud
"""
import json
import os
import re
import secrets
import sqlite3
import string
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

DB_PATH = os.environ.get("DB_PATH", "links.db")
ALPHABET = string.ascii_letters + string.digits
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED = {"api", "healthz"}
_lock = threading.Lock()


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS links ("
            "code TEXT PRIMARY KEY, url TEXT NOT NULL, "
            "clicks INTEGER NOT NULL DEFAULT 0, "
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )


def valid_url(url):
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.netloc) and len(url) <= 2048


def create_link(url, code=None):
    """Devuelve (status, dict)."""
    if not isinstance(url, str) or not valid_url(url):
        return 400, {"error": "url invalida (debe ser http/https)"}
    if code is not None and (not CODE_RE.match(str(code)) or code in RESERVED):
        return 400, {"error": "code invalido (3-32 caracteres: letras, numeros, _ y -)"}
    with _lock, db() as c:
        if code is None:
            for _ in range(10):
                code = "".join(secrets.choice(ALPHABET) for _ in range(6))
                if not c.execute("SELECT 1 FROM links WHERE code=?", (code,)).fetchone():
                    break
        elif c.execute("SELECT 1 FROM links WHERE code=?", (code,)).fetchone():
            return 409, {"error": "ese code ya existe"}
        c.execute("INSERT INTO links(code, url) VALUES (?, ?)", (code, url))
    return 201, {"code": code, "url": url, "short_path": "/" + code}


def get_link(code):
    with db() as c:
        row = c.execute("SELECT * FROM links WHERE code=?", (code,)).fetchone()
    return dict(row) if row else None


def list_links():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM links ORDER BY created_at DESC, code")]


def delete_link(code):
    with _lock, db() as c:
        return c.execute("DELETE FROM links WHERE code=?", (code,)).rowcount > 0


def register_click(code):
    """Cuenta el clic y devuelve la url destino (o None)."""
    with _lock, db() as c:
        c.execute("UPDATE links SET clicks = clicks + 1 WHERE code=?", (code,))
        row = c.execute("SELECT url FROM links WHERE code=?", (code,)).fetchone()
    return row["url"] if row else None


class Handler(BaseHTTPRequestHandler):
    def _json(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/healthz":
            return self._json(200, {"status": "ok"})
        if path == "/api/links":
            return self._json(200, list_links())
        if path.startswith("/api/links/"):
            link = get_link(path.rsplit("/", 1)[1])
            return self._json(200, link) if link else self._json(404, {"error": "no existe"})
        code = path.lstrip("/")
        if CODE_RE.match(code):
            url = register_click(code)
            if url:
                self.send_response(302)
                self.send_header("Location", url)
                self.send_header("Content-Length", "0")
                return self.end_headers()
        self._json(404, {"error": "no existe"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/links":
            return self._json(404, {"error": "ruta desconocida"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(min(n, 10_000)) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            return self._json(400, {"error": "JSON invalido"})
        status, resp = create_link(body.get("url"), body.get("code"))
        self._json(status, resp)

    def do_DELETE(self):
        path = urlparse(self.path).path
        if path.startswith("/api/links/") and delete_link(path.rsplit("/", 1)[1]):
            return self._json(200, {"deleted": True})
        self._json(404, {"error": "no existe"})

    def log_message(self, fmt, *args):  # logs a stderr, Cloud Run los recoge
        super().log_message(fmt, *args)


def main():
    init_db()
    port = int(os.environ.get("PORT", "8080"))  # Cloud Run define PORT
    print(f"Escuchando en :{port} (DB: {DB_PATH})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
