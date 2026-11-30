"""
Configurações da aplicação, lidas de variáveis de ambiente (.env).

Uso:
    from app.config import settings
    settings.DATABASE_URL
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Banco de dados
    DATABASE_URL: str = "postgresql+psycopg2://torque:torque@db:5432/torque_gestao"

    # Autenticação (RF06)
    JWT_SECRET_KEY: str = "troque-este-valor-antes-de-ir-para-producao"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    # Limite de tentativas de login que falharam (proteção contra força bruta)
    LOGIN_MAX_FALHAS_POR_CONTA: int = 5
    LOGIN_MAX_FALHAS_POR_IP: int = 30
    LOGIN_JANELA_SEGUNDOS: int = 900

    # Notificações por Telegram (RF07). Sem token, o envio é desativado.
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_BOT_USERNAME: str = ""

    # Ambiente
    ENVIRONMENT: str = "development"


settings = Settings()
