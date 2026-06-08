"""
Parser HTTP/1.1 manual — sem uso de bibliotecas HTTP.
Parseia request line, headers e body a partir dos bytes brutos do socket.
"""

import json


class Requisicao:
    """Representa uma requisição HTTP parseada."""

    def __init__(self):
        self.metodo: str = ""
        self.path: str = ""
        self.versao: str = ""
        self.headers: dict[str, str] = {}
        self.body_bytes: bytes = b""
        self.body_json: dict | None = None
        self.erro: str | None = None


def parsear(dados_brutos: bytes) -> Requisicao:
    """
    Parseia os bytes brutos de uma requisição HTTP/1.1.
    
    Estrutura esperada:
        MÉTODO SP PATH SP HTTP/1.1\r\n
        Header: Valor\r\n
        ...\r\n
        \r\n
        [body]
    """
    req = Requisicao()

    try:
        # Separa a parte de headers do body usando o marcador \r\n\r\n
        if b"\r\n\r\n" not in dados_brutos:
            req.erro = "Requisição incompleta (sem separador de headers)"
            return req

        headers_raw, _, body_raw = dados_brutos.partition(b"\r\n\r\n")
        linhas = headers_raw.decode("utf-8", errors="replace").split("\r\n")

        # ── Request Line ─────────────────────────────────────────────────
        request_line = linhas[0].strip()
        partes = request_line.split(" ", 2)
        if len(partes) < 3:
            req.erro = f"Request line inválida: '{request_line}'"
            return req

        req.metodo, req.path, req.versao = partes[0], partes[1], partes[2]

        # ── Headers ───────────────────────────────────────────────────────
        for linha in linhas[1:]:
            if ":" in linha:
                chave, _, valor = linha.partition(":")
                req.headers[chave.strip().lower()] = valor.strip()

        # ── Body ──────────────────────────────────────────────────────────
        content_length = int(req.headers.get("content-length", 0))
        if content_length > 0:
            # Lê exatamente content_length bytes (não usa readline)
            req.body_bytes = body_raw[:content_length]

            # Tenta parsear JSON se o content-type indicar
            ct = req.headers.get("content-type", "")
            if "application/json" in ct or req.body_bytes.startswith(b"{"):
                try:
                    req.body_json = json.loads(req.body_bytes.decode("utf-8"))
                except json.JSONDecodeError as e:
                    req.erro = f"JSON inválido: {e}"
                    return req

    except Exception as e:
        req.erro = f"Erro ao parsear requisição: {e}"

    return req
