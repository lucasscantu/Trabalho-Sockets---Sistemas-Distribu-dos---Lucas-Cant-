# Servidor de Triagem Hospitalar

Trabalho de **Sistemas Distribuídos I** — IFSul Campus Passo Fundo  
Servidor HTTP/1.1 implementado **sobre sockets TCP brutos**, sem uso de frameworks.
Autor: Lucas Cantú
---

## Checkpoints Implementados

| Checkpoint | Status | Descrição |
|---|---|---|
| **Checkpoint 1** | Completo | Servidor aceita conexões, parseia request line e headers, responde `GET /fila` com HTML, `POST /pacientes` funcional |
| **Checkpoint 2** | Completo | Todas as 6 rotas funcionais, máquina de estados implementada e validada, erros 409/404/400/405 corretos |
| **Bônus — Multithread** | Implementado | Cada cliente é atendido em uma thread separada (`threading.Thread`) |
| **Bônus — Autenticação** | Implementado | `POST /login` gera chave de sessão; rotas POST exigem `Authorization` header |

---

## Como Executar

**Requisito:** Python 3.10+  (sem dependências externas)

```bash
cd triagem_server
python3 servidor.py
```

O servidor inicia na porta **5000**. Acesse a fila no navegador:

```
http://localhost:5000/fila
```

---

## Rotas da API

### Autenticação (Bônus)

```
POST /login
Body: {"usuario": "admin", "senha": "admin123"}
→ 200 OK: {"chave": "...token..."}
```

> As rotas POST abaixo exigem o header `Authorization: <chave>` retornado pelo login.

---

### 1. Cadastrar Paciente

```
POST /pacientes
Authorization: <chave>
Body: {"nome": "Maria Silva", "sintoma": "dor no peito", "prioridade": "vermelho"}
→ 201 Created: {paciente com id gerado, estado: "EM_FILA"}
```

Prioridades aceitas: `vermelho` | `amarelo` | `verde`

---

### 2. Visualizar Fila

```
GET /fila
→ 200 OK: HTML renderizável no navegador
```

Exibe apenas pacientes `EM_FILA`, ordenados por prioridade (vermelho > amarelo > verde) e FIFO.

---

### 3. Consultar Paciente

```
GET /pacientes/{id}
→ 200 OK: JSON com todos os dados do paciente
→ 404 Not Found: paciente inexistente
```

---

### 4. Chamar Próximo

```
POST /chamar
Authorization: <chave>
→ 200 OK: JSON do paciente (estado: EM_ATENDIMENTO)
→ 404 Not Found: fila vazia
```

---

### 5. Finalizar Atendimento

```
POST /pacientes/{id}/finalizar
Authorization: <chave>
Body: {"prognostico": "Paciente estabilizado."}
→ 200 OK: JSON do paciente (estado: ATENDIDO)
→ 409 Conflict: transição de estado inválida
→ 404 Not Found: paciente inexistente
```

---

### 6. Estatísticas

```
GET /estatisticas
→ 200 OK: {"total": N, "por_estado": {...}, "por_prioridade": {...}}
```

---

## Máquina de Estados

```
EM_FILA → EM_ATENDIMENTO → ATENDIDO
```

| Transição | Rota |
|---|---|
| `EM_FILA → EM_ATENDIMENTO` | `POST /chamar` |
| `EM_ATENDIMENTO → ATENDIDO` | `POST /pacientes/{id}/finalizar` |

Transições inválidas retornam `409 Conflict` com mensagem descritiva.

---

## Estrutura do Projeto

```
triagem_server/
├── servidor.py       # Ponto de entrada — socket TCP, threads por cliente
├── parser_http.py    # Parser HTTP/1.1 manual (request line, headers, body)
├── roteador.py       # Roteamento (método + path) → handler
├── resposta_http.py  # Construtor de respostas HTTP/1.1 válidas
├── dados.py          # Armazenamento em memória (thread-safe com Lock)
├── templates.py      # Template HTML da página /fila
├── README.md
└── TUTORIAL.md
```

---

## Testando com curl

```bash
# Login
curl -s -X POST http://localhost:5000/login \
  -H "Content-Type: application/json" \
  -d '{"usuario":"admin","senha":"admin123"}'

# Cadastrar paciente (substitua CHAVE pela chave retornada)
curl -s -X POST http://localhost:5000/pacientes \
  -H "Content-Type: application/json" \
  -H "Authorization: CHAVE" \
  -d '{"nome":"Maria Silva","sintoma":"dor no peito","prioridade":"vermelho"}'

# Ver fila no terminal
curl -s http://localhost:5000/fila | grep -o '<td>[^<]*</td>'

# Chamar próximo
curl -s -X POST http://localhost:5000/chamar \
  -H "Authorization: CHAVE"

# Finalizar atendimento
curl -s -X POST http://localhost:5000/pacientes/1/finalizar \
  -H "Content-Type: application/json" \
  -H "Authorization: CHAVE" \
  -d '{"prognostico":"Estabilizado, encaminhado à UTI."}'

# Estatísticas
curl -s http://localhost:5000/estatisticas
```

---

## Critérios de Avaliação Atendidos

| Critério | Status |
|---|---|
| Parsing HTTP (request line, headers, body) | ✅ |
| 6 rotas implementadas + 404/405 | ✅ |
| Máquina de estados com 409 Conflict | ✅ |
| Fila de prioridade (vermelho > amarelo > verde) + FIFO | ✅ |
| `GET /fila` retorna HTML renderizável | ✅ |
| Servidor multithread (bônus) | ✅ |
| Autenticação `POST /login` + `Authorization` (bônus) | ✅ |

---

*IFSul — Campus Passo Fundo · Sistemas Distribuídos I*
