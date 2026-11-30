"""
Limite de tentativas de login (proteção contra força bruta — OWASP A07).

Conta só as tentativas que FALHARAM, numa janela deslizante de tempo:

- por IP + e-mail: protege uma conta específica contra adivinhação de senha;
- por IP: barra quem testa muitas contas diferentes a partir da mesma origem.

Quando um dos limites estoura, o login responde 429 com `Retry-After` até a
janela esvaziar. Um login certo zera o contador daquele IP + e-mail.

Os contadores ficam em memória: a API roda num único processo (uvicorn sem
workers extras, ver docker-compose.prod.yml). Com vários processos, cada um
teria o seu contador e o limite real seria multiplicado; aí o certo é mover
isto para o Redis. O nginx também limita a taxa de /api/auth/login
(deploy/nginx-torquegestao.conf), como segunda barreira.
"""
import math
import threading
import time
from collections import deque
from collections.abc import Callable

# Acima disso, a cada falha registrada as chaves vencidas são descartadas,
# para a memória não crescer sem limite com IPs que nunca voltam.
MAX_CHAVES_ANTES_DE_LIMPAR = 10_000


class LimiteTentativas:
    """No máximo `maximo` falhas por chave a cada `janela` segundos."""

    def __init__(self, maximo: int, janela: float, relogio: Callable[[], float] = time.monotonic):
        self.maximo = maximo
        self.janela = janela
        self._relogio = relogio
        self._falhas: dict[str, deque[float]] = {}
        self._trava = threading.Lock()

    def _vigentes(self, chave: str, agora: float) -> deque[float]:
        falhas = self._falhas.get(chave, deque())
        while falhas and falhas[0] <= agora - self.janela:
            falhas.popleft()
        if not falhas:
            self._falhas.pop(chave, None)
        return falhas

    def segundos_bloqueado(self, chave: str) -> int:
        """0 se a chave pode tentar; senão, quantos segundos faltam para liberar."""
        with self._trava:
            agora = self._relogio()
            falhas = self._vigentes(chave, agora)
            if len(falhas) < self.maximo:
                return 0
            # Libera quando a falha mais antiga que ainda conta sair da janela.
            return max(1, math.ceil(falhas[-self.maximo] + self.janela - agora))

    def registrar_falha(self, chave: str) -> None:
        with self._trava:
            agora = self._relogio()
            if len(self._falhas) >= MAX_CHAVES_ANTES_DE_LIMPAR:
                for antiga in list(self._falhas):
                    self._vigentes(antiga, agora)
            self._falhas.setdefault(chave, deque()).append(agora)

    def limpar(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)

    def reiniciar(self) -> None:
        with self._trava:
            self._falhas.clear()
