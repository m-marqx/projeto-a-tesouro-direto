"""Portal CKAN falso em localhost, com respostas controladas pelo teste.

Como o portal real, manda os arquivos em `chunked`, com ETag, e em `Range` só respeita o início.
"""

import contextlib
import json
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from hashlib import md5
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
        self.intervalos: list[str | None] = []  # cabeçalho Range de cada download
        self.condicoes: list[str | None] = []  # cabeçalho If-Range de cada download
        self.erros_http: dict[int, int] = {}  # número do download -> status de erro
        self.recusa_range = False  # 416 a qualquer Range
        # Bytes enviados em cada download antes de derrubar a conexão; vazio não corta.
        self.cortes: list[int] = []
        self.manda_etag = True
        self.aceita_range = True
        self.respeita_if_range = True
        self.deslocamento = 0  # erro na posição em que a retomada começa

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

    def responder(
        self, caminho: str, pedido: Mapping[str, str]
    ) -> tuple[int, dict[str, str], bytes]:
        partes = urlsplit(caminho)
        if partes.path.endswith("/package_show"):
            dataset = parse_qs(partes.query)["id"][0]
            self.consultas.append(dataset)
            resposta = {
                "success": self.sucesso,
                "result": {"resources": self.recursos.get(dataset, [])},
            }
            return self.status, {}, json.dumps(resposta).encode()
        arquivo = partes.path.lstrip("/")
        self.downloads.append(arquivo)
        # Uma resposta por pedido; a última se repete.
        fila = self.corpos[arquivo]
        corpo = fila.pop(0) if len(fila) > 1 else fila[0]
        etag = f'"{md5(corpo).hexdigest()}"'
        cabecalhos = {"ETag": etag} if self.manda_etag else {}
        intervalo = pedido.get("Range")
        self.intervalos.append(intervalo)
        self.condicoes.append(pedido.get("If-Range"))
        if status := self.erros_http.get(len(self.intervalos)):
            return status, {}, b""
        if intervalo and self.recusa_range:
            return 416, {}, b""
        mesma_versao = pedido.get("If-Range", etag) == etag or not self.respeita_if_range
        if not (intervalo and self.aceita_range and mesma_versao):
            return 200, cabecalhos, corpo
        inicio = int(intervalo.removeprefix("bytes=").rstrip("-")) + self.deslocamento
        if inicio >= len(corpo):
            return 416, cabecalhos, b""
        cabecalhos["Content-Range"] = f"bytes {inicio}-{len(corpo) - 1}/{len(corpo)}"
        return 206, cabecalhos, corpo[inicio:]


@contextmanager
def portal_falso() -> Iterator[PortalFalso]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def handle(self) -> None:
            with contextlib.suppress(ConnectionError):  # o cliente desistiu da resposta
                super().handle()

        def do_GET(self) -> None:  # noqa: N802
            status, cabecalhos, corpo = portal.responder(self.path, self.headers)
            self.send_response(status)
            for nome, valor in cabecalhos.items():
                self.send_header(nome, valor)
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Connection", "close")
            self.end_headers()
            enviado = corpo
            if "package_show" not in self.path and portal.cortes:
                enviado = corpo[: portal.cortes.pop(0)]
            if corpo:
                self.wfile.write(f"{len(corpo):x}\r\n".encode() + enviado)
            if len(enviado) == len(corpo):
                self.wfile.write(b"\r\n0\r\n\r\n" if corpo else b"0\r\n\r\n")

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
