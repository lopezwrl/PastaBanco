import os
from datetime import timedelta

basedir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "troque-esta-chave-em-producao")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    RATELIMIT_STORAGE_URI = "memory://"

    # FASE 3 — Assistente Financeiro. Sem essa variável configurada, o
    # assistente responde com um aviso e o resto do sistema segue normal.
    AI_API_KEY = os.environ.get("AI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")


class DevConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(basedir, "pastabanco.db")
    SESSION_COOKIE_SECURE = False  # http local


class ProdConfig(Config):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///pastabanco.db")
    SESSION_COOKIE_SECURE = True  # exige HTTPS


config_by_name = {
    "development": DevConfig,
    "production": ProdConfig,
}
