"""
Construtor de respostas HTTP/1.1.
Monta respostas completas com status line, headers e body.
"""

import json

STATUS_TEXTS = {
    200: "OK",
    201: "Created",
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    409: "Conflict",
    500: "Internal Server Error",
}


def montar_resposta(status: int, content_type: str, body: bytes) -> bytes:
    """
    Monta uma resposta HTTP/1.1 completa.
    
    Formato:
        HTTP/1.1 STATUS TEXT\r\n
        Content-Type: ...\r\n
        Content-Length: ...\r\n
        Connection: close\r\n
        \r\n
        [body]
    """
    status_text = STATUS_TEXTS.get(status, "Unknown")
    headers = (
        f"HTTP/1.1 {status} {status_text}\r\n"
        f"Content-Type: {content_type}; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    )
    return headers.encode("utf-8") + body


def json_resp(status: int, dados: dict | list) -> bytes:
    """Resposta JSON serializada."""
    body = json.dumps(dados, ensure_ascii=False, default=str).encode("utf-8")
    return montar_resposta(status, "application/json", body)


def html_resp(status: int, html: str) -> bytes:
    """Resposta HTML."""
    body = html.encode("utf-8")
    return montar_resposta(status, "text/html", body)


def erro_json(status: int, mensagem: str) -> bytes:
    """Resposta de erro padronizada em JSON."""
    return json_resp(status, {"erro": mensagem, "status": status})
