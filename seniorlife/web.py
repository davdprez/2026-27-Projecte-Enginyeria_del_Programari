"""
VIEW WEB - Servidor HTTP amb la llibreria estàndard (http.server) que serveix la
pàgina static/index.html i una petita API JSON. No conté lògica de negoci: tot
passa pels controladors (igual que la vista de consola de main.py).

Ús:
    python web.py            -> http://127.0.0.1:8000  (obre el navegador sol)
    python web.py 9000       -> un altre port
"""
import json
import os
import secrets
import sys
import threading
import webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from main import App, seed_data           # reutilitzem el muntatge d'objectes
from model.database import DatabaseConnection
from model.entities import ROLE_RELATIVE, ROLE_SENIOR, SeniorLifeError

HOST = "127.0.0.1"
DB_PATH = "seniorlife.db"                 # aquí les dades SÍ es conserven entre execucions
INDEX_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")

app = None            # es crea a main_web()
sessions = {}         # token de la cookie -> id d'usuari (en memòria, prou per a un MVP)


class AuthError(Exception):
    """L'usuari no ha iniciat sessió."""


def user_to_dict(user):
    data = {"id": user.id, "name": user.name, "email": user.email, "role": user.role}
    if user.role == ROLE_RELATIVE and user.linked_senior_id:
        senior = app.users.user_repo.get_by_id(user.linked_senior_id)
        data["senior_name"] = senior.name if senior else None
    return data


class Handler(BaseHTTPRequestHandler):

    # ---------- utilitats ----------
    def _send(self, status, body, content_type, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or []):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, data, headers=None):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", headers)

    def _token(self):
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        return cookie["token"].value if "token" in cookie else None

    def _current_user(self):
        user_id = sessions.get(self._token())
        user = app.users.user_repo.get_by_id(user_id) if user_id else None
        if user is None:
            raise AuthError()
        return user

    # ---------- HTTP ----------
    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            with open(INDEX_FILE, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif url.path.startswith("/api/"):
            self._handle_api("GET", url)
        else:
            self._send_json(404, {"error": "Pàgina no trobada."})

    def do_POST(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            self._handle_api("POST", url)
        else:
            self._send_json(404, {"error": "Pàgina no trobada."})

    def _handle_api(self, method, url):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            data = json.loads(raw) if raw else {}
            self._extra_headers = []
            result = self._route(method, url.path, parse_qs(url.query), data)
            self._send_json(200, result, self._extra_headers)
        except AuthError:
            self._send_json(401, {"error": "Cal iniciar sessió."})
        except SeniorLifeError as error:        # errors de negoci: missatge en català
            self._send_json(400, {"error": str(error)})
        except (ValueError, KeyError):          # JSON mal format o camp que falta
            self._send_json(400, {"error": "Dades no vàlides."})

    # ---------- rutes de l'API ----------
    def _route(self, method, path, query, data):
        if (method, path) == ("POST", "/api/login"):
            user = app.users.login(data["email"], data["password"])
            token = secrets.token_hex(16)
            sessions[token] = user.id
            self._extra_headers.append(
                ("Set-Cookie", f"token={token}; Path=/; HttpOnly; SameSite=Strict"))
            return user_to_dict(user)

        if (method, path) == ("POST", "/api/register"):
            senior_id = None
            if data["role"] == ROLE_RELATIVE and data.get("senior_email", "").strip():
                senior = app.users.user_repo.get_by_email(data["senior_email"])
                if senior is None or senior.role != ROLE_SENIOR:
                    raise SeniorLifeError("No hi ha cap persona gran amb aquest correu.")
                senior_id = senior.id
            user = app.users.register(data["role"], data["name"], data["email"],
                                      data["password"], linked_senior_id=senior_id)
            return user_to_dict(user)

        if (method, path) == ("POST", "/api/logout"):
            sessions.pop(self._token(), None)
            return {"ok": True}

        # --- a partir d'aquí cal estar identificat ---
        user = self._current_user()

        if (method, path) == ("GET", "/api/me"):
            return user_to_dict(user)

        if (method, path) == ("GET", "/api/groups"):            # CU03: cerca
            keyword = query.get("q", [""])[0]
            category = query.get("category", [""])[0]
            return {"groups": app.groups.search_with_status(user.id, keyword, category)}

        if (method, path) == ("POST", "/api/groups/join"):      # CU03: unir-se
            return {"message": app.groups.join_group(user.id, int(data["group_id"]))}

        if (method, path) == ("POST", "/api/sos"):              # Alerta SOS
            alert = app.alerts.trigger_sos(user.id)
            return {"alert_id": alert.id, "created_at": alert.created_at}

        if (method, path) == ("GET", "/api/notifications"):     # bústia del familiar
            return {"messages": app.family_notifier.messages_for(user.id)}

        raise SeniorLifeError("Operació no trobada.")


def main_web():
    global app
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    DatabaseConnection.reset_instance()
    app = App(DB_PATH)
    if app.users.user_repo.get_by_email("david@exemple.com") is None:
        seed_data(app)                       # dades d'exemple només la primera vegada

    # HTTPServer (d'un sol fil) és suficient i evita problemes amb la connexió SQLite única
    server = HTTPServer((HOST, port), Handler)
    url = f"http://{HOST}:{port}"
    print(f"SeniorLife en marxa a {url}   (Ctrl+C per aturar)")
    print("Usuaris de prova: david@exemple.com / david123 (persona gran)")
    print("                  maria@exemple.com / maria123 (familiar de David)")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor aturat.")
    finally:
        server.server_close()
        DatabaseConnection.reset_instance()


if __name__ == "__main__":
    main_web()
