"""Testes do endpoint de saúde (infra — Fase 1)."""


def test_health_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_get_db_abre_e_fecha_a_sessao_do_banco(monkeypatch):
    from app import database

    class SessaoFalsa:
        fechada = False

        def close(self):
            self.fechada = True

    sessao = SessaoFalsa()
    monkeypatch.setattr(database, "SessionLocal", lambda: sessao)

    gerador = database.get_db()
    assert next(gerador) is sessao
    assert not sessao.fechada
    gerador.close()

    assert sessao.fechada


def test_documentacao_da_api_fica_fechada_em_producao():
    from app.main import rotas_de_documentacao

    assert rotas_de_documentacao("production") == {
        "docs_url": None,
        "redoc_url": None,
        "openapi_url": None,
    }
    assert rotas_de_documentacao("development") == {}
    assert rotas_de_documentacao("test") == {}


def test_app_de_producao_responde_404_na_documentacao():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.main import rotas_de_documentacao

    app_producao = FastAPI(**rotas_de_documentacao("production"))
    with TestClient(app_producao) as cliente:
        for rota in ("/docs", "/redoc", "/openapi.json"):
            assert cliente.get(rota).status_code == 404
