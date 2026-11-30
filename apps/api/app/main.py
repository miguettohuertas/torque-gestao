"""
Ponto de entrada da API do Torque Gestão (apps/api).

Rodar localmente (depois de `docker compose up -d db` ou com o stack
completo via `docker compose up`):

    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Documentação interativa (RNF06 — OpenAPI/Swagger): http://localhost:8000/docs
(fechada em produção, ver `rotas_de_documentacao`).
"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.entrada_segura import RejeitarCaractereNulo
from app.routers import (
    auth,
    catalogo,
    clientes,
    health,
    ordens_servico,
    veiculos,
)


def rotas_de_documentacao(ambiente: str) -> dict:
    """
    Em produção, /docs, /redoc e /openapi.json ficam fechados (404): o mapa
    completo da API não precisa estar público. Em desenvolvimento e nos testes
    continuam abertos (o teste de contrato lê o /openapi.json).
    """
    if ambiente == "production":
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}
    return {}


app = FastAPI(
    title="Torque Gestão API",
    description="API do sistema de gestão de oficinas mecânicas Torque Gestão.",
    version="1.0.0",
    **rotas_de_documentacao(settings.ENVIRONMENT),
)

# CORS_ORIGINS (lista separada por vírgula) restringe as origens em produção;
# sem ela, mantém "*" para o desenvolvimento local.
_origens = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

# Adicionado antes do CORS para ficar por dentro dele: a recusa também leva os cabeçalhos CORS.
app.add_middleware(RejeitarCaractereNulo)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origens,
    allow_credentials="*" not in _origens,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(clientes.router)
app.include_router(veiculos.router)
app.include_router(catalogo.router)
app.include_router(ordens_servico.router)
