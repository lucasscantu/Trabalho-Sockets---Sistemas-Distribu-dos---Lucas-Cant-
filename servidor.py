"""
Servidor HTTP de Triagem Hospitalar
Sistemas Distribuídos I — IFSul Campus Passo Fundo

Implementado sobre sockets TCP brutos, sem uso de frameworks HTTP.
Suporta multithreading (bônus) e autenticação via POST /login (bônus).
"""

import socket
import threading
import json
import time
from datetime import datetime
from dados import banco
from roteador import rotear


HOST = "0.0.0.0"
PORTA = 5000


def handle_cliente(conn, addr):
    """Processa uma conexão de cliente em thread separada."""
    try:
        # Lê os dados brutos enviados pelo cliente
        dados_brutos = b""
        conn.settimeout(5.0)
        while True:
            try:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                dados_brutos += chunk
                # Para quando os headers terminam (ou chegam com body)
                if b"\r\n\r\n" in dados_brutos:
                    # Verifica se há body para ler via Content-Length
                    headers_part, _, resto = dados_brutos.partition(b"\r\n\r\n")
                    headers_str = headers_part.decode("utf-8", errors="replace")
                    content_length = 0
                    for linha in headers_str.split("\r\n"):
                        if linha.lower().startswith("content-length:"):
                            content_length = int(linha.split(":", 1)[1].strip())
                            break
                    if len(resto) >= content_length:
                        break
            except socket.timeout:
                break

        if not dados_brutos:
            return

        # Parseia e roteia a requisição
        resposta = rotear(dados_brutos)
        conn.sendall(resposta)

    except Exception as e:
        # Em caso de erro inesperado, retorna 500
        erro = f"Erro interno: {e}"
        body = json.dumps({"erro": erro}).encode("utf-8")
        resposta = montar_resposta(500, "application/json", body)
        try:
            conn.sendall(resposta)
        except Exception:
            pass
    finally:
        conn.close()


def montar_resposta(status, content_type, body_bytes):
    status_texts = {
        200: "OK", 201: "Created", 400: "Bad Request",
        401: "Unauthorized", 403: "Forbidden", 404: "Not Found",
        405: "Method Not Allowed", 409: "Conflict", 500: "Internal Server Error",
    }
    status_text = status_texts.get(status, "Unknown")
    header = (
        f"HTTP/1.1 {status} {status_text}\r\n"
        f"Content-Type: {content_type}; charset=utf-8\r\n"
        f"Content-Length: {len(body_bytes)}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    )
    return header.encode("utf-8") + body_bytes


def iniciar_servidor():
    """Cria o socket TCP e aceita conexões em loop, cada uma em nova thread."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((HOST, PORTA))
        srv.listen(50)
        print(f"[SERVIDOR] Ouvindo em http://{HOST}:{PORTA}")
        print(f"[SERVIDOR] Acesse http://localhost:{PORTA}/fila no navegador")
        print("[SERVIDOR] Pressione Ctrl+C para encerrar\n")

        while True:
            try:
                conn, addr = srv.accept()
                # Cada cliente é atendido em thread separada (BÔNUS multithread)
                t = threading.Thread(target=handle_cliente, args=(conn, addr), daemon=True)
                t.start()
            except KeyboardInterrupt:
                print("\n[SERVIDOR] Encerrando...")
                break


if __name__ == "__main__":
    iniciar_servidor()
