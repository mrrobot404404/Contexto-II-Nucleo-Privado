"""Servidor de escritorio del inventario. Solo comparte por la dirección de Tailscale."""

import argparse
from contextlib import contextmanager
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from movil.enlace_pc import PORT, Link, interface
from movil.busqueda_contexto import CatalogRunner, catalog_model_name
from movil.mesa import Mesa

ROOT = Path(__file__).resolve().parent
TYPES = {
    "movil/centro.html": "text/html; charset=utf-8",
    "movil/centro.js": "text/javascript; charset=utf-8",
    "movil/centro.css": "text/css; charset=utf-8",
    "movil/inicio.html": "text/html; charset=utf-8",
    "movil/puente.js": "text/javascript; charset=utf-8",
    "movil/movil.js": "text/javascript; charset=utf-8",
    "movil/movil.css": "text/css",
    "assets/geist.woff2": "font/woff2",
    "assets/orb.js": "text/javascript; charset=utf-8",
}


class Control:
    def __init__(self, home, ip, relay_port=PORT, catalog_model="", catalog_runner=None):
        if catalog_model:
            catalog_model_name(catalog_model)
        self.mesa = Mesa(home)
        self.mesa.lookup_motos = self.lookup_motos
        self.mesa.catalog_model = catalog_model
        if catalog_runner is not None:
            self.mesa.catalog_runner = catalog_runner
        self.link = Link(self.mesa, ip, relay_port)

    def lookup_motos(self, term, project=""):
        # The database lives with server data, never in the Android package.
        # Serialize creation and use an independently scoped connection per call.
        from conocimiento_motos import Knowledge
        with self.mesa.lock, Knowledge(self.mesa.root / "conocimiento-motos.sqlite3") as guide:
            if not getattr(self, "_conocimiento_inicio", False):
                guide.seed()
                self._conocimiento_inicio = True
            return guide.lookup(term, project=project)

    def local(self, b):
        if b["op"] == "conocimientoMotos":
            # This local PC query deliberately exposes only the shared glossary.
            return self.lookup_motos(b.get("term"))
        if b["op"] == "pairStart":
            return self.link.start(b["p"], b.get("workspace", False))
        if b["op"] == "suggest":
            return self.link.ideas.propose(b)
        if b["op"] == "revokeRemembered":
            return self.link.revoke_all()
        if b["op"] == "pairStop":
            self.link.clear()
        if b["op"] in ("pairInfo", "pairStop"):
            return {**self.link.info(), "folder": str(self.mesa.root)}
        if b["op"] == "open":
            if os.name == "nt":
                os.startfile(str(self.mesa.root))
            return {"folder": str(self.mesa.root)}
        result = self.mesa.call(b)
        if b["op"] == "state":
            result["watch"] = self.link.watching(b.get("p"))
        return result


def handler(controller, remote=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def respond(self, data, mime="application/json; charset=utf-8", status=200):
            if isinstance(data, dict):
                data = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            )
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            host = f"{self.server.server_address[0]}:{self.server.server_port}"
            return self.headers.get_all("Host") == [host] and self.headers.get_all(
                "Origin", []
            ) in ([], ["http://" + host])

        def do_GET(self):
            if remote or not self.allowed():
                return self.respond({}, status=403)
            k = "movil/inicio.html" if self.path == "/" else self.path[1:]
            if k not in TYPES:
                return self.respond({}, status=404)
            self.respond((ROOT / k).read_bytes(), TYPES[k])

        def do_POST(self):
            if (
                not self.allowed()
                or self.path != ("/conteo" if remote else "/movil/api")
                or self.headers.get("X-Mesa") != "1"
                or self.headers.get_content_type() != "application/json"
                or self.headers.get("Transfer-Encoding")
            ):
                return self.respond({}, status=403)
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= (65536 if remote else 7500000):
                    raise ValueError("Solicitud demasiado grande.")
                b = json.loads(self.rfile.read(size))
                if not isinstance(b, dict) or not isinstance(b.get("op"), str):
                    return self.respond({"error": "Se requiere una operación JSON."}, status=400)
                if remote:
                    result = controller.link.remote(
                        b,
                        self.client_address[0],
                        self.headers.get("Authorization", "").removeprefix("Bearer "),
                    )
                else:
                    result = controller.local(b)
                self.respond(result)
            except ValueError as exc:
                self.respond(dict(error=str(exc)))
            except Exception:
                self.respond(
                    dict(error="No se confirmó la operación. Verifica el estado.")
                )

    return Handler


@contextmanager
def escritorio(folder, local=False, relay_port=PORT, catalog_model="", catalog_runner=None):
    ip = "" if local else interface()
    controller = Control(folder, ip, relay_port, catalog_model, catalog_runner)
    other = None
    try:
        if ip:
            try:
                other = ThreadingHTTPServer((ip, relay_port), handler(controller, True))
                threading.Thread(target=other.serve_forever, daemon=True).start()
            except OSError:
                controller.link.ip = ""
        yield controller
    finally:
        controller.link.clear()
        if other:
            other.shutdown()
            other.server_close()
        controller.mesa.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path.home() / "Nucleo-Inventario")
    ap.add_argument("--port", type=int, default=18922)
    ap.add_argument("--sin-abrir", action="store_true")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--relay-port", type=int, choices=[18917,18919,18921], default=PORT)
    ap.add_argument("--modelo-catalogo", default=os.getenv("NUCLEO_MODELO_CATALOGO",""))
    ap.add_argument("--ollama-url-catalogo", default=os.getenv("NUCLEO_OLLAMA_CATALOGO","http://127.0.0.1:11434"))
    ap.add_argument("--catalogo-retencion", default=os.getenv("NUCLEO_CATALOGO_RETENCION","0"))
    ap.add_argument(
        "--compartir",
        choices=["proyectos", "inventario", "ensayo"],
        help="Muestra una clave temporal en la terminal privada del servidor",
    )
    args = ap.parse_args()
    try:
        runner = CatalogRunner(args.ollama_url_catalogo, args.catalogo_retencion)
    except ValueError as exc:
        ap.error(str(exc))
    if args.compartir and (args.local or not os.isatty(1)):
        ap.error(
            "Genera la clave desde la terminal interactiva del servidor con Tailscale."
        )
    with (
        escritorio(args.data, args.local, args.relay_port, args.modelo_catalogo, runner) as controller,
        ThreadingHTTPServer(("127.0.0.1", args.port), handler(controller)) as server,
    ):
        url = f"http://127.0.0.1:{server.server_port}/"
        print(url, flush=True)
        if args.compartir:
            if not controller.link.ip:
                ap.error("No se detectó la IP de Tailscale del servidor.")

            def emitir():
                r = controller.link.start(
                    "ensayo" if args.compartir == "ensayo" else "inventario-2026",
                    args.compartir == "proyectos",
                )
                print(
                    "Vinculación de "
                    + args.compartir
                    + "  ·  "
                    + r["ip"]
                    + "  ·  "
                    + r["code"]
                    + "  ·  5 minutos",
                    flush=True,
                )

            emitir()

            def consola():
                while True:
                    try:
                        cmd = (
                            input(
                                "Escribe renovar para otra clave o cerrar para cortar la sesión. Ctrl+C detiene el servicio.\n"
                            )
                            .strip()
                            .lower()
                        )
                    except (EOFError, OSError):
                        return
                    if cmd == "renovar":
                        emitir()
                    if cmd == "cerrar":
                        controller.link.clear()

            threading.Thread(target=consola, daemon=True).start()
        if not args.sin_abrir:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
