from datetime import datetime

from ..extensions import db

TIPO_LOGIN = "login"
TIPO_LOGOUT = "logout"
TIPO_SENHA_ALTERADA = "senha_alterada"
TIPO_CARTAO_BLOQUEADO = "cartao_bloqueado"
TIPO_CARTAO_DESBLOQUEADO = "cartao_desbloqueado"
TIPO_DADOS_ALTERADOS = "dados_alterados"


def resumir_user_agent(user_agent: str) -> str:
    """
    Reduz um User-Agent completo a algo curto e legível, sem guardar a
    string bruta do navegador (que pode conter informação demais).
    """
    if not user_agent:
        return "Dispositivo desconhecido"

    ua = user_agent.lower()

    if "android" in ua:
        sistema = "Android"
    elif "iphone" in ua or "ipad" in ua or "ios" in ua:
        sistema = "iOS"
    elif "windows" in ua:
        sistema = "Windows"
    elif "mac os" in ua or "macintosh" in ua:
        sistema = "macOS"
    elif "linux" in ua:
        sistema = "Linux"
    else:
        sistema = "Dispositivo"

    if "edg/" in ua:
        navegador = "Edge"
    elif "chrome" in ua and "chromium" not in ua:
        navegador = "Chrome"
    elif "firefox" in ua:
        navegador = "Firefox"
    elif "safari" in ua and "chrome" not in ua:
        navegador = "Safari"
    else:
        navegador = "Navegador"

    return f"{navegador} · {sistema}"


class LoginEvento(db.Model):
    """Histórico de acessos — 'Atividade da conta'. Nunca guarda senha."""
    __tablename__ = "login_eventos"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False, index=True)

    tipo = db.Column(db.String(20), nullable=False, default=TIPO_LOGIN)
    dispositivo = db.Column(db.String(80), nullable=True)
    ip = db.Column(db.String(64), nullable=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)


class SessaoAtiva(db.Model):
    """
    Sessão real: um id aleatório é gravado no cookie de sessão do Flask no
    login e validado a cada request (ver `app/__init__.py`). Encerrar uma
    sessão aqui de fato invalida o acesso daquele navegador/dispositivo.
    """
    __tablename__ = "sessoes_ativas"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False, index=True)
    session_token = db.Column(db.String(64), unique=True, nullable=False, index=True)

    dispositivo = db.Column(db.String(80), nullable=True)
    ip = db.Column(db.String(64), nullable=True)

    criado_em = db.Column(db.DateTime, default=datetime.utcnow)
    ultimo_acesso = db.Column(db.DateTime, default=datetime.utcnow)
    ativa = db.Column(db.Boolean, nullable=False, default=True, index=True)
