"""
Router de autenticação (RF06 — Autenticação e Controle de Acesso).

Implementa o login real (substituindo o `localStorage` simulado do
protótipo — ver Seção 1.2 de docs/academic/documentacao-mvp1.tex) e o
endpoint `/auth/me` para o front-end confirmar quem está logado.
"""
import math

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.deps import get_current_user, require_role
from app.core.limite_login import LimiteTentativas
from app.core.respostas import MUITAS_TENTATIVAS, PROTEGIDA
from app.core.security import create_access_token, verify_password
from app.database import get_db
from app.models.usuario import ROLE_ADMIN, Usuario
from app.schemas.auth import Token, UsuarioPublico

router = APIRouter(prefix="/auth", tags=["autenticação"], responses={**PROTEGIDA})

limite_por_conta = LimiteTentativas(settings.LOGIN_MAX_FALHAS_POR_CONTA, settings.LOGIN_JANELA_SEGUNDOS)
limite_por_ip = LimiteTentativas(settings.LOGIN_MAX_FALHAS_POR_IP, settings.LOGIN_JANELA_SEGUNDOS)


@router.post("/login", response_model=Token, responses={**MUITAS_TENTATIVAS})
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """
    Autentica um usuário (Admin, Mecânico ou Cliente) e emite um JWT.

    `form_data.username` recebe o e-mail cadastrado; `form_data.password`,
    a senha em texto puro, conferida contra o hash Bcrypt salvo no banco.

    Depois de muitas tentativas erradas responde 429 (ver app/core/limite_login.py).
    """
    # Atrás do nginx, o uvicorn roda com --proxy-headers: este é o IP real do cliente.
    ip = request.client.host if request.client else "desconhecido"
    chave_conta = f"{ip}|{form_data.username.strip().lower()}"

    espera = max(limite_por_conta.segundos_bloqueado(chave_conta), limite_por_ip.segundos_bloqueado(ip))
    if espera:
        minutos = math.ceil(espera / 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas de login. Tente novamente em {minutos} minuto(s).",
            headers={"Retry-After": str(espera)},
        )

    usuario = db.scalar(select(Usuario).where(Usuario.email == form_data.username))

    if usuario is None or not verify_password(form_data.password, usuario.password_hash):
        limite_por_conta.registrar_falha(chave_conta)
        limite_por_ip.registrar_falha(ip)
        # Mensagem genérica de propósito: não revela se o e-mail existe ou não.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    limite_por_conta.limpar(chave_conta)
    access_token = create_access_token(subject=usuario.id, role=usuario.role)
    return Token(access_token=access_token)


@router.get("/me", response_model=UsuarioPublico)
def me(usuario_atual: Usuario = Depends(get_current_user)):
    """Retorna os dados do usuário autenticado — usado pelo front-end após o login."""
    return usuario_atual


@router.get("/usuarios", response_model=list[UsuarioPublico])
def listar_usuarios(
    db: Session = Depends(get_db),
    _usuario_atual: Usuario = Depends(require_role(ROLE_ADMIN)),
):
    """
    Lista todos os usuários cadastrados (Admin, Mecânico, Cliente).

    Endpoint de exemplo do RBAC (RF06, Sprint 1, 21-23/08): só o perfil Admin
    pode gerenciar usuários, então esta rota usa `require_role(ROLE_ADMIN)`
    em vez de `get_current_user` — qualquer outro perfil autenticado recebe
    403, e quem não tem token recebe 401 (barrado antes mesmo do RBAC checar
    o perfil, já que `require_role` depende de `get_current_user`).
    """
    return db.scalars(select(Usuario).order_by(Usuario.name)).all()
