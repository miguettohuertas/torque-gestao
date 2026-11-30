"""
Limite de tentativas de login (proteção contra força bruta, OWASP A07).

Ver app/core/limite_login.py. O relógio é injetado para testar a janela de
tempo sem esperar 15 minutos de verdade.
"""
import pytest

from app.core import limite_login
from app.core.limite_login import LimiteTentativas
from app.routers import auth

pytestmark = pytest.mark.seguranca


class Relogio:
    def __init__(self):
        self.agora = 1000.0

    def __call__(self):
        return self.agora


def test_libera_ate_o_maximo_e_bloqueia_depois():
    relogio = Relogio()
    limite = LimiteTentativas(maximo=3, janela=60, relogio=relogio)

    for _ in range(2):
        limite.registrar_falha("ip|a@x.com")
    assert limite.segundos_bloqueado("ip|a@x.com") == 0

    limite.registrar_falha("ip|a@x.com")
    assert limite.segundos_bloqueado("ip|a@x.com") == 60
    # outra chave não é afetada
    assert limite.segundos_bloqueado("ip|b@x.com") == 0


def test_janela_deslizante_libera_quando_a_falha_mais_antiga_vence():
    relogio = Relogio()
    limite = LimiteTentativas(maximo=2, janela=60, relogio=relogio)

    limite.registrar_falha("k")
    relogio.agora += 30
    limite.registrar_falha("k")
    assert limite.segundos_bloqueado("k") == 30

    relogio.agora += 30  # a primeira falha sai da janela
    assert limite.segundos_bloqueado("k") == 0


def test_limpar_e_reiniciar_zeram_os_contadores():
    limite = LimiteTentativas(maximo=1, janela=60, relogio=Relogio())
    limite.registrar_falha("a")
    limite.registrar_falha("b")

    limite.limpar("a")
    assert limite.segundos_bloqueado("a") == 0
    assert limite.segundos_bloqueado("b") > 0

    limite.reiniciar()
    assert limite.segundos_bloqueado("b") == 0


def test_descarta_chaves_vencidas_quando_ha_muitas(monkeypatch):
    monkeypatch.setattr(limite_login, "MAX_CHAVES_ANTES_DE_LIMPAR", 3)
    relogio = Relogio()
    limite = LimiteTentativas(maximo=5, janela=60, relogio=relogio)
    for chave in ("a", "b", "c"):
        limite.registrar_falha(chave)

    relogio.agora += 61
    limite.registrar_falha("d")

    assert set(limite._falhas) == {"d"}


def _login(client, email, senha):
    return client.post("/auth/login", data={"username": email, "password": senha})


def test_login_bloqueia_a_conta_depois_de_cinco_senhas_erradas(client, admin_user):
    for _ in range(5):
        assert _login(client, admin_user.email, "errada").status_code == 401

    bloqueado = _login(client, admin_user.email, "errada")
    assert bloqueado.status_code == 429
    assert int(bloqueado.headers["Retry-After"]) > 0
    assert "Muitas tentativas" in bloqueado.json()["detail"]

    # nem a senha certa entra enquanto o bloqueio durar
    assert _login(client, admin_user.email, "senha123").status_code == 429


def test_bloqueio_nao_depende_de_maiusculas_nem_espacos_no_email(client, admin_user):
    for _ in range(5):
        _login(client, f"  {admin_user.email.upper()} ", "errada")

    assert _login(client, admin_user.email, "senha123").status_code == 429


def test_login_certo_zera_o_contador_da_conta(client, admin_user):
    for _ in range(4):
        _login(client, admin_user.email, "errada")
    assert _login(client, admin_user.email, "senha123").status_code == 200

    for _ in range(4):
        assert _login(client, admin_user.email, "errada").status_code == 401


def test_conta_bloqueada_nao_atrapalha_as_outras_contas(client, admin_user, mecanico_user):
    for _ in range(5):
        _login(client, admin_user.email, "errada")

    assert _login(client, mecanico_user.email, "senha123").status_code == 200


def test_mesmo_ip_testando_muitas_contas_e_bloqueado(client, admin_user, monkeypatch):
    monkeypatch.setattr(auth.limite_por_ip, "maximo", 3)
    for i in range(3):
        _login(client, f"inexistente{i}@x.com", "x")

    # o IP inteiro fica bloqueado, inclusive para uma conta válida
    assert _login(client, admin_user.email, "senha123").status_code == 429


def test_login_sem_ip_conhecido_ainda_e_limitado(client, admin_user, monkeypatch):
    from starlette.requests import Request

    monkeypatch.setattr(Request, "client", property(lambda self: None))
    for _ in range(5):
        _login(client, admin_user.email, "errada")

    assert _login(client, admin_user.email, "errada").status_code == 429
