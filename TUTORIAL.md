# 📖 Tutorial — Como o Servidor foi Construído e Como Usar

## Sumário

1. [Visão Geral da Arquitetura](#visão-geral)
2. [O Socket TCP (servidor.py)](#o-socket-tcp)
3. [Parser HTTP Manual (parser_http.py)](#parser-http-manual)
4. [Roteador (roteador.py)](#roteador)
5. [Camada de Dados (dados.py)](#camada-de-dados)
6. [Respostas HTTP (resposta_http.py)](#respostas-http)
7. [Template HTML (templates.py)](#template-html)
8. [Bônus: Multithread](#bônus-multithread)
9. [Bônus: Autenticação](#bônus-autenticação)
10. [Como Usar — Passo a Passo](#como-usar)
11. [Exemplos com Postman / Insomnia / curl](#exemplos)
12. [Erros Comuns e Soluções](#erros-comuns)

---

## Visão Geral

O objetivo do trabalho é construir um servidor HTTP **sem usar nenhuma biblioteca HTTP pronta** (como Flask, http.server, Express, etc.). Tudo o que normalmente essas libs fazem é implementado manualmente neste projeto:

```
Cliente (browser/curl/Postman)
         │  TCP raw bytes
         ▼
  [ servidor.py ]  ← aceita conexão TCP, cria thread
         │
  [ parser_http.py ]  ← transforma bytes em objeto Requisicao
         │
  [ roteador.py ]  ← decide qual handler chamar
         │
  [ dados.py ]  ← lê/escreve no armazenamento em memória
         │
  [ resposta_http.py ]  ← monta bytes de resposta HTTP/1.1
         │
         ▼
  Cliente recebe resposta
```

---

## O Socket TCP

**Arquivo:** `servidor.py`

O Python provê a API de sockets POSIX via `import socket`. O servidor usa TCP (`SOCK_STREAM`) e IPv4 (`AF_INET`).

```python
with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # reutiliza porta após restart
    srv.bind(("0.0.0.0", 5000))  # escuta em todas as interfaces
    srv.listen(50)               # fila de até 50 conexões pendentes

    while True:
        conn, addr = srv.accept()   # bloqueia até chegar uma conexão
        # ... processa conn
        conn.close()
```

### Por que `SO_REUSEADDR`?

Sem essa opção, ao reiniciar o servidor rapidamente após um erro, o sistema operacional mantém a porta em estado `TIME_WAIT` por ~60 segundos. A opção elimina essa espera durante o desenvolvimento.

### Leitura dos bytes brutos

O cliente HTTP envia tudo de uma vez (headers + body). O servidor lê em chunks de 4 KB até ter os headers completos e exatamente `Content-Length` bytes de body:

```python
dados_brutos = b""
while True:
    chunk = conn.recv(4096)
    if not chunk:
        break
    dados_brutos += chunk
    if b"\r\n\r\n" in dados_brutos:
        # verifica se body completo está disponível
        ...
        break
```

---

## Parser HTTP Manual

**Arquivo:** `parser_http.py`

O protocolo HTTP/1.1 define a estrutura de uma requisição assim:

```
POST /pacientes HTTP/1.1\r\n         ← request line
Host: localhost\r\n                  ← header
Content-Type: application/json\r\n  ← header
Content-Length: 71\r\n              ← header
\r\n                                 ← linha em branco = fim dos headers
{"nome": "Maria", ...}              ← body
```

O parser separa essas partes:

```python
# Separa headers do body pelo marcador \r\n\r\n
headers_raw, _, body_raw = dados_brutos.partition(b"\r\n\r\n")

# Divide por \r\n para obter cada linha
linhas = headers_raw.decode("utf-8").split("\r\n")

# Primeira linha = request line
metodo, path, versao = linhas[0].split(" ", 2)

# Demais linhas = headers (chave: valor)
for linha in linhas[1:]:
    chave, _, valor = linha.partition(":")
    headers[chave.strip().lower()] = valor.strip()

# Body: lê exatamente Content-Length bytes
content_length = int(headers.get("content-length", 0))
body_bytes = body_raw[:content_length]  # não usa readline!
```

> **Importante:** O body de um POST **não deve** ser lido com `readline()`, pois o body pode conter `\n` no meio do JSON. Usa-se `read(n)` com exatamente `Content-Length` bytes.

---

## Roteador

**Arquivo:** `roteador.py`

O roteador é um conjunto de `if/elif` que compara `(método, path)`:

```python
def rotear(dados_brutos: bytes) -> bytes:
    req = parsear(dados_brutos)
    metodo = req.metodo.upper()
    path   = req.path.split("?")[0]   # ignora query string

    if metodo == "POST" and path == "/login":
        return post_login(req)

    if metodo == "GET" and path == "/fila":
        return get_fila(req)

    # Para paths com parâmetro: /pacientes/{id}
    m = re.match(r"^/pacientes/(\d+)$", path)
    if metodo == "GET" and m:
        return get_paciente(req, int(m.group(1)))

    return erro_json(404, f"Rota '{path}' não encontrada.")
```

Caminhos com parâmetros dinâmicos (como `/pacientes/42`) são detectados com `re.match`.

---

## Camada de Dados

**Arquivo:** `dados.py`

Todos os dados ficam **em memória** (requisito do trabalho). A classe `Banco` encapsula:

- `dict` de pacientes indexado por `id`
- Geração automática de IDs sequenciais
- Sessões de autenticação

### Fila de Prioridade

A ordenação é feita atribuindo pesos numéricos às prioridades:

```python
PESO_PRIORIDADE = {
    "vermelho": 1,   # mais urgente
    "amarelo":  2,
    "verde":    3,   # menos urgente
}

fila.sort(key=lambda p: (PESO_PRIORIDADE[p["prioridade"]], p["_seq"]))
#                         ↑ prioridade principal              ↑ FIFO desempate
```

`_seq` é o número de chegada global — garante que dentro da mesma prioridade, quem chegou antes é atendido antes (FIFO).

### Thread-Safety

Como o servidor é multithread, dois clientes podem tentar cadastrar pacientes ao mesmo tempo. O `threading.Lock()` evita condições de corrida:

```python
def cadastrar_paciente(self, nome, sintoma, prioridade):
    with self._lock:   # bloqueia, executa, desbloqueia atomicamente
        pid = self._proximo_id
        self._proximo_id += 1
        ...
```

### Máquina de Estados

As transições válidas são:

```
EM_FILA  ──[POST /chamar]──▶  EM_ATENDIMENTO  ──[POST /finalizar]──▶  ATENDIDO
```

O método `finalizar_atendimento` verifica o estado antes de transicionar:

```python
if p["estado"] == "EM_FILA":
    return None, "Paciente está EM_FILA. Não é possível finalizar..."
if p["estado"] == "ATENDIDO":
    return None, "Paciente já está ATENDIDO. Não há transição possível."
# Só chega aqui se estado == "EM_ATENDIMENTO"
p["estado"] = "ATENDIDO"
```

---

## Respostas HTTP

**Arquivo:** `resposta_http.py`

Uma resposta HTTP/1.1 válida tem este formato:

```
HTTP/1.1 200 OK\r\n
Content-Type: application/json; charset=utf-8\r\n
Content-Length: 42\r\n
Connection: close\r\n
\r\n
{"id": 1, "nome": "Maria", ...}
```

A função `montar_resposta` constrói isso:

```python
def montar_resposta(status, content_type, body: bytes) -> bytes:
    status_text = STATUS_TEXTS[status]
    headers = (
        f"HTTP/1.1 {status} {status_text}\r\n"
        f"Content-Type: {content_type}; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    )
    return headers.encode("utf-8") + body
```

> **Importante:** `Content-Length` deve ser o número de **bytes** (não de caracteres), por isso `len(body)` onde `body` é `bytes`, não `str`.

---

## Template HTML

**Arquivo:** `templates.py`

A rota `GET /fila` deve retornar HTML renderizável no navegador. O template é gerado via f-string Python:

```python
def html_fila(pacientes: list[dict]) -> str:
    linhas = ""
    for p in pacientes:
        linhas += f"<tr><td>{p['nome']}</td><td>{p['prioridade']}</td></tr>"

    return f"""<!DOCTYPE html>
<html>
<body>
  <table>{linhas}</table>
</body>
</html>"""
```

O navegador renderiza porque o servidor responde com `Content-Type: text/html`.

---

## Bônus: Multithread

**Arquivo:** `servidor.py`

Sem multithread, enquanto o servidor processa um cliente, outros ficam aguardando na fila do `listen()`. Com threads, cada cliente é atendido simultaneamente:

```python
conn, addr = srv.accept()
t = threading.Thread(target=handle_cliente, args=(conn, addr), daemon=True)
t.start()
# accept() já está livre para o próximo cliente
```

`daemon=True` faz com que as threads sejam encerradas automaticamente quando o processo principal termina.

---

## Bônus: Autenticação

**Arquivo:** `dados.py` (sessões) + `roteador.py` (verificação)

### Fluxo

1. Cliente faz `POST /login` com `{"usuario": "admin", "senha": "admin123"}`
2. Servidor valida e gera uma chave aleatória com `secrets.token_hex(12)`
3. Chave é armazenada no dicionário `_sessoes` do banco
4. Cliente inclui a chave no header `Authorization: <chave>` nas próximas requisições POST
5. Servidor verifica a chave antes de processar qualquer rota protegida

```python
def verificar_auth(req: Requisicao) -> bytes | None:
    chave = req.headers.get("authorization", "").strip()
    if not chave or not banco.sessao_valida(chave):
        return erro_json(401, "Não autorizado. Faça POST /login para obter uma chave.")
    return None
```

---

## Como Usar

### Passo 1 — Iniciar o servidor

```bash
python3 servidor.py
```

Saída esperada:
```
[SERVIDOR] Ouvindo em http://0.0.0.0:5000
[SERVIDOR] Acesse http://localhost:5000/fila no navegador
[SERVIDOR] Pressione Ctrl+C para encerrar
```

### Passo 2 — Fazer login

Use Postman, Insomnia, curl ou o REST Client do VS Code.

**Postman:**
- Method: `POST`
- URL: `http://localhost:5000/login`
- Body → raw → JSON: `{"usuario": "admin", "senha": "admin123"}`

Copie a `chave` da resposta.

### Passo 3 — Cadastrar pacientes

- Method: `POST`
- URL: `http://localhost:5000/pacientes`
- Headers: `Authorization: <chave>`
- Body: `{"nome": "João Silva", "sintoma": "febre alta", "prioridade": "amarelo"}`

### Passo 4 — Ver a fila no navegador

Abra: `http://localhost:5000/fila`

### Passo 5 — Chamar o próximo

- Method: `POST`
- URL: `http://localhost:5000/chamar`
- Headers: `Authorization: <chave>`

### Passo 6 — Finalizar atendimento

- Method: `POST`
- URL: `http://localhost:5000/pacientes/1/finalizar`
- Headers: `Authorization: <chave>`
- Body: `{"prognostico": "Paciente estabilizado, medicado e liberado."}`

---

## Exemplos

### curl (terminal)

```bash
# Guardar chave em variável
CHAVE=$(curl -s -X POST http://localhost:5000/login \
  -H "Content-Type: application/json" \
  -d '{"usuario":"admin","senha":"admin123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['chave'])")

echo "Chave: $CHAVE"

# Cadastrar 3 pacientes
curl -s -X POST http://localhost:5000/pacientes \
  -H "Content-Type: application/json" \
  -H "Authorization: $CHAVE" \
  -d '{"nome":"Ana Lima","sintoma":"tontura","prioridade":"verde"}'

curl -s -X POST http://localhost:5000/pacientes \
  -H "Content-Type: application/json" \
  -H "Authorization: $CHAVE" \
  -d '{"nome":"Carlos Rocha","sintoma":"falta de ar","prioridade":"vermelho"}'

curl -s -X POST http://localhost:5000/pacientes \
  -H "Content-Type: application/json" \
  -H "Authorization: $CHAVE" \
  -d '{"nome":"Beatriz Santos","sintoma":"dor abdominal","prioridade":"amarelo"}'

# Ver fila
curl -s http://localhost:5000/fila

# Chamar próximo (deve ser Carlos - vermelho)
curl -s -X POST http://localhost:5000/chamar \
  -H "Authorization: $CHAVE"

# Finalizar
curl -s -X POST http://localhost:5000/pacientes/2/finalizar \
  -H "Content-Type: application/json" \
  -H "Authorization: $CHAVE" \
  -d '{"prognostico":"Pneumonia confirmada, internado."}'

# Estatísticas
curl -s http://localhost:5000/estatisticas | python3 -m json.tool
```

### Arquivo .http (REST Client VS Code)

```http
### Login
POST http://localhost:5000/login
Content-Type: application/json

{"usuario": "admin", "senha": "admin123"}

### Cadastrar paciente
POST http://localhost:5000/pacientes
Content-Type: application/json
Authorization: COLE_SUA_CHAVE_AQUI

{"nome": "Maria Silva", "sintoma": "dor no peito", "prioridade": "vermelho"}

### Ver fila
GET http://localhost:5000/fila

### Chamar próximo
POST http://localhost:5000/chamar
Authorization: COLE_SUA_CHAVE_AQUI

### Finalizar atendimento
POST http://localhost:5000/pacientes/1/finalizar
Content-Type: application/json
Authorization: COLE_SUA_CHAVE_AQUI

{"prognostico": "Estabilizado, encaminhado à UTI."}

### Estatísticas
GET http://localhost:5000/estatisticas
```

---

## Erros Comuns e Soluções

| Erro | Causa | Solução |
|---|---|---|
| `Address already in use` | Porta 5000 ocupada | Aguarde ~30s ou mude a `PORTA` em `servidor.py` |
| `401 Unauthorized` | Header `Authorization` ausente ou chave errada | Faça `POST /login` e copie a chave corretamente |
| `400 Bad Request` (JSON inválido) | Body mal formado | Verifique `Content-Type: application/json` e JSON válido |
| `409 Conflict` | Transição de estado inválida | Siga a máquina de estados: chamar antes de finalizar |
| `404 Not Found` em `/fila` | Porta errada | Confirme que o servidor está rodando e a porta está correta |
| HTML aparece como texto no browser | Header `Content-Type` errado | Não ocorre nesta implementação; verifique se não modificou `templates.py` |

---

*IFSul — Campus Passo Fundo · Sistemas Distribuídos I*
