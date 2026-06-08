"""
Roteador HTTP — mapeia (método + path) para as funções de tratamento.
Implementa todas as 6 rotas obrigatórias + POST /login (bônus autenticação).
"""

import re
from parser_http import parsear, Requisicao
from resposta_http import json_resp, html_resp, erro_json
from templates import html_fila
from dados import banco

# Prioridades aceitas
PRIORIDADES_VALIDAS = {"vermelho", "amarelo", "verde"}


# ─── Verificação de autenticação (BÔNUS) ─────────────────────────────────────

def verificar_auth(req: Requisicao) -> bytes | None:
    """
    Verifica header Authorization nas rotas POST protegidas.
    Retorna resposta de erro (bytes) se inválido, None se ok.
    """
    chave = req.headers.get("authorization", "").strip()
    if not chave or not banco.sessao_valida(chave):
        return erro_json(401, "Não autorizado. Faça POST /login para obter uma chave de sessão.")
    return None


# ─── Handlers das Rotas ───────────────────────────────────────────────────────

def post_login(req: Requisicao) -> bytes:
    """POST /login — autentica e devolve chave de sessão (BÔNUS)."""
    if req.body_json is None:
        return erro_json(400, "Body JSON obrigatório com 'usuario' e 'senha'.")

    usuario = req.body_json.get("usuario", "")
    senha   = req.body_json.get("senha", "")

    if not usuario or not senha:
        return erro_json(400, "Campos 'usuario' e 'senha' são obrigatórios.")

    chave = banco.login(usuario, senha)
    if chave is None:
        return erro_json(403, "Credenciais inválidas.")

    return json_resp(200, {"chave": chave, "mensagem": "Login realizado com sucesso."})


def post_pacientes(req: Requisicao) -> bytes:
    """POST /pacientes — cadastra novo paciente na triagem."""
    # Verifica autenticação (BÔNUS)
    auth_err = verificar_auth(req)
    if auth_err:
        return auth_err

    if req.erro:
        return erro_json(400, req.erro)

    if req.body_json is None:
        return erro_json(400, "Body JSON obrigatório com 'nome', 'sintoma' e 'prioridade'.")

    nome      = req.body_json.get("nome", "").strip()
    sintoma   = req.body_json.get("sintoma", "").strip()
    prioridade = str(req.body_json.get("prioridade", "")).strip().lower()

    if not nome or not sintoma or not prioridade:
        return erro_json(400, "Campos 'nome', 'sintoma' e 'prioridade' são obrigatórios.")

    if prioridade not in PRIORIDADES_VALIDAS:
        return erro_json(400, f"Prioridade inválida: '{prioridade}'. Use: vermelho, amarelo ou verde.")

    paciente = banco.cadastrar_paciente(nome, sintoma, prioridade)
    return json_resp(201, paciente)


def get_fila(req: Requisicao) -> bytes:
    """GET /fila — retorna HTML com a fila ordenada por prioridade."""
    fila = banco.listar_fila()
    return html_resp(200, html_fila(fila))


def get_paciente(req: Requisicao, pid: int) -> bytes:
    """GET /pacientes/{id} — consulta dados de um paciente."""
    paciente = banco.buscar_paciente(pid)
    if paciente is None:
        return erro_json(404, f"Paciente com id={pid} não encontrado.")
    return json_resp(200, paciente)


def post_chamar(req: Requisicao) -> bytes:
    """POST /chamar — chama o próximo da fila (EM_FILA → EM_ATENDIMENTO)."""
    auth_err = verificar_auth(req)
    if auth_err:
        return auth_err

    paciente = banco.chamar_proximo()
    if paciente is None:
        return erro_json(404, "Fila vazia — nenhum paciente EM_FILA no momento.")
    return json_resp(200, paciente)


def post_finalizar(req: Requisicao, pid: int) -> bytes:
    """POST /pacientes/{id}/finalizar — finaliza atendimento (EM_ATENDIMENTO → ATENDIDO)."""
    auth_err = verificar_auth(req)
    if auth_err:
        return auth_err

    if req.erro:
        return erro_json(400, req.erro)

    prognostico = ""
    if req.body_json:
        prognostico = req.body_json.get("prognostico", "").strip()

    if not prognostico:
        return erro_json(400, "Campo 'prognostico' é obrigatório no body JSON.")

    paciente, motivo = banco.finalizar_atendimento(pid, prognostico)

    if motivo == "NOT_FOUND":
        return erro_json(404, f"Paciente com id={pid} não encontrado.")
    if motivo:
        return erro_json(409, motivo)

    return json_resp(200, paciente)


def get_estatisticas(req: Requisicao) -> bytes:
    """GET /estatisticas — painel de estatísticas do sistema."""
    return json_resp(200, banco.estatisticas())


# ─── Roteador Principal ───────────────────────────────────────────────────────

# Padrão para /pacientes/{id}
_RE_PACIENTE_ID = re.compile(r"^/pacientes/(\d+)$")
# Padrão para /pacientes/{id}/finalizar
_RE_FINALIZAR   = re.compile(r"^/pacientes/(\d+)/finalizar$")


def rotear(dados_brutos: bytes) -> bytes:
    """
    Parseia a requisição e despacha para o handler correto.
    Retorna os bytes completos da resposta HTTP.
    """
    req = parsear(dados_brutos)

    # Erro grave de parsing (ex.: request line malformada)
    if req.erro and not req.metodo:
        return erro_json(400, f"Requisição inválida: {req.erro}")

    metodo = req.metodo.upper()
    path   = req.path.split("?")[0]  # ignora query string

    # ── POST /login ──────────────────────────────────────────────────────
    if metodo == "POST" and path == "/login":
        return post_login(req)

    # ── POST /pacientes ──────────────────────────────────────────────────
    if metodo == "POST" and path == "/pacientes":
        return post_pacientes(req)

    # ── GET /fila ────────────────────────────────────────────────────────
    if metodo == "GET" and path == "/fila":
        return get_fila(req)

    # ── POST /chamar ─────────────────────────────────────────────────────
    if metodo == "POST" and path == "/chamar":
        return post_chamar(req)

    # ── GET /estatisticas ────────────────────────────────────────────────
    if metodo == "GET" and path == "/estatisticas":
        return get_estatisticas(req)

    # ── GET /pacientes/{id} ──────────────────────────────────────────────
    m = _RE_PACIENTE_ID.match(path)
    if metodo == "GET" and m:
        return get_paciente(req, int(m.group(1)))

    # ── POST /pacientes/{id}/finalizar ───────────────────────────────────
    m = _RE_FINALIZAR.match(path)
    if metodo == "POST" and m:
        return post_finalizar(req, int(m.group(1)))

    # ── Rota não encontrada ───────────────────────────────────────────────
    # Verifica se o path existe mas o método é errado (405) vs. rota inexistente (404)
    rotas_conhecidas = {"/login", "/pacientes", "/fila", "/chamar", "/estatisticas"}
    path_base = path.rstrip("/")

    if (path_base in rotas_conhecidas
            or _RE_PACIENTE_ID.match(path_base)
            or _RE_FINALIZAR.match(path_base)):
        return erro_json(405, f"Método '{metodo}' não permitido para '{path}'.")

    return erro_json(404, f"Rota '{path}' não encontrada.")
