"""
Camada de dados — armazenamento em memória.
Usa estruturas thread-safe com Lock para suporte a multithreading.
"""

import threading
from datetime import datetime
from collections import OrderedDict
import secrets


# ─── Constantes de Estado e Prioridade ───────────────────────────────────────

ESTADOS = {"EM_FILA", "EM_ATENDIMENTO", "ATENDIDO"}

# Mapa de prioridade → peso numérico (menor = mais urgente)
PESO_PRIORIDADE = {
    "vermelho": 1,
    "amarelo":  2,
    "verde":    3,
}

# ─── Credenciais fixas para autenticação (BÔNUS) ─────────────────────────────

USUARIOS = {
    "admin": "admin123",
}


class Banco:
    """Repositório central com acesso thread-safe."""

    def __init__(self):
        self._lock = threading.Lock()
        self._pacientes: dict[int, dict] = {}   # id -> paciente
        self._proximo_id = 1
        self._sessoes: dict[str, str] = {}       # chave -> usuario

    # ── Pacientes ──────────────────────────────────────────────────────────

    def cadastrar_paciente(self, nome: str, sintoma: str, prioridade: str) -> dict:
        with self._lock:
            pid = self._proximo_id
            self._proximo_id += 1
            paciente = {
                "id":          pid,
                "nome":        nome,
                "sintoma":     sintoma,
                "prioridade":  prioridade,
                "estado":      "EM_FILA",
                "horaChegada": datetime.now().isoformat(timespec="seconds"),
                "prognostico": None,
                # ordem de chegada global — usada como FIFO desempate
                "_seq":        pid,
            }
            self._pacientes[pid] = paciente
            return self._pub(paciente)

    def buscar_paciente(self, pid: int) -> dict | None:
        with self._lock:
            p = self._pacientes.get(pid)
            return self._pub(p) if p else None

    def listar_fila(self) -> list[dict]:
        """Retorna pacientes EM_FILA ordenados por prioridade e FIFO."""
        with self._lock:
            fila = [p for p in self._pacientes.values() if p["estado"] == "EM_FILA"]
            fila.sort(key=lambda p: (PESO_PRIORIDADE.get(p["prioridade"], 99), p["_seq"]))
            return [self._pub(p) for p in fila]

    def chamar_proximo(self) -> dict | None:
        """Promove o primeiro da fila para EM_ATENDIMENTO. Retorna None se fila vazia."""
        with self._lock:
            fila = [p for p in self._pacientes.values() if p["estado"] == "EM_FILA"]
            if not fila:
                return None
            fila.sort(key=lambda p: (PESO_PRIORIDADE.get(p["prioridade"], 99), p["_seq"]))
            proximo = fila[0]
            proximo["estado"] = "EM_ATENDIMENTO"
            return self._pub(proximo)

    def finalizar_atendimento(self, pid: int, prognostico: str) -> tuple[dict | None, str | None]:
        """
        Tenta finalizar o atendimento do paciente.
        Retorna (paciente_atualizado, None) em sucesso,
                (None, mensagem_de_erro) se transição inválida.
        """
        with self._lock:
            p = self._pacientes.get(pid)
            if p is None:
                return None, "NOT_FOUND"
            if p["estado"] == "EM_FILA":
                return None, "Paciente está EM_FILA. Não é possível finalizar sem antes chamar para atendimento."
            if p["estado"] == "ATENDIDO":
                return None, "Paciente já está ATENDIDO. Não há transição possível."
            # Estado EM_ATENDIMENTO → ATENDIDO
            p["estado"] = "ATENDIDO"
            p["prognostico"] = prognostico
            return self._pub(p), None

    def estatisticas(self) -> dict:
        with self._lock:
            todos = list(self._pacientes.values())
            return {
                "total": len(todos),
                "por_estado": {
                    "EM_FILA":          sum(1 for p in todos if p["estado"] == "EM_FILA"),
                    "EM_ATENDIMENTO":   sum(1 for p in todos if p["estado"] == "EM_ATENDIMENTO"),
                    "ATENDIDO":         sum(1 for p in todos if p["estado"] == "ATENDIDO"),
                },
                "por_prioridade": {
                    "vermelho": sum(1 for p in todos if p["prioridade"] == "vermelho"),
                    "amarelo":  sum(1 for p in todos if p["prioridade"] == "amarelo"),
                    "verde":    sum(1 for p in todos if p["prioridade"] == "verde"),
                },
            }

    # ── Autenticação (BÔNUS) ───────────────────────────────────────────────

    def login(self, usuario: str, senha: str) -> str | None:
        """Valida credenciais e cria sessão. Retorna chave ou None."""
        if USUARIOS.get(usuario) == senha:
            chave = secrets.token_hex(12)
            with self._lock:
                self._sessoes[chave] = usuario
            return chave
        return None

    def sessao_valida(self, chave: str) -> bool:
        with self._lock:
            return chave in self._sessoes

    # ── Helpers ────────────────────────────────────────────────────────────

    def _pub(self, p: dict) -> dict:
        """Retorna cópia pública sem campos internos (prefixo _)."""
        return {k: v for k, v in p.items() if not k.startswith("_")}


# Instância global
banco = Banco()
