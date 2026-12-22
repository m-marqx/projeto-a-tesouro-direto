"""Portal CKAN falso em localhost, com respostas controladas pelo teste."""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class PortalFalso:
    def __init__(self, porta: int) -> None:
        self.raiz = f"http://127.0.0.1:{porta}"
        self.api = f"{self.raiz}/api/3/action/package_show"
        self.recursos: dict[str, list[dict[str, object]]] = {}
        self.corpos: dict[str, list[bytes]] = {}
        self.status = 200
        self.sucesso = True
        self.consultas: list[str] = []
        self.downloads: list[str] = []

    def publicar(
        self,
        dataset: str,
        nome: str,
        arquivo: str,
        corpo: bytes,
        last_modified: str | None = "2026-12-05T13:00:00",
        formato: str = "ZIP",
    ) -> dict[str, object]:
        """Inclui o recurso ou, se o arquivo já existe, publica uma versão nova dele."""
        recurso: dict[str, object] = {
            "id": f"id-{arquivo}",
            "name": nome,
            "format": formato,
            "url": f"{self.raiz}/{arquivo}",
            "size": str(len(corpo)),  # o CKAN do Tesouro devolve o tamanho como texto
            "last_modified": last_modified,
        }
        outros = [r for r in self.recursos.get(dataset, []) if r["id"] != recurso["id"]]
        self.recursos[dataset] = [*outros, recurso]
        self.corpos[arquivo] = [corpo]
        return recurso

    def responder(self, caminho: str) -> tuple[int, bytes]:
        partes = urlsplit(caminho)
        if partes.path.endswith("/package_show"):
            dataset = parse_qs(partes.query)["id"][0]
            self.consultas.append(dataset)
            resposta = {
                "success": self.sucesso,
                "result": {"resources": self.recursos.get(dataset, [])},
            }
            return self.status, json.dumps(resposta).encode()
        arquivo = partes.path.lstrip("/")
        self.downloads.append(arquivo)
        # Uma resposta por pedido; a última se repete.
        fila = self.corpos[arquivo]
        return 200, fila.pop(0) if len(fila) > 1 else fila[0]


@contextmanager
def portal_falso() -> Iterator[PortalFalso]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            status, corpo = portal.responder(self.path)
            self.send_response(status)
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *args: object) -> None:
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    portal = PortalFalso(servidor.server_port)
    thread = threading.Thread(target=servidor.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        yield portal
    finally:
        servidor.shutdown()
        servidor.server_close()
