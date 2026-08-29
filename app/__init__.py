from flask import Flask, session as flask_session, redirect, url_for
from flask_login import current_user, logout_user
from .extensions import db, migrate, login_manager, csrf, limiter
from .config import config_by_name


def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    # Conecta as extensões a esta instância do app
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    # Modelos precisam estar importados antes das migrations "verem" as tabelas
    from .models import (  # noqa: F401
        usuario, conta, transacao, cartao, pix_agendado, notificacao, seguranca,
        meta, investimento, ia,
    )

    # Blueprints
    from .auth.routes import auth_bp
    from .dashboard.routes import dashboard_bp
    from .api.routes import api_bp
    from .banking.routes import banking_bp
    from .intelligence.routes import intelligence_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(banking_bp)
    app.register_blueprint(intelligence_bp)

    @app.context_processor
    def _injetar_contexto_notificacoes():
        """
        Deixa o contador de notificações não lidas disponível em qualquer
        template (usado no sino da topbar) sem precisar repetir a consulta
        em cada rota.
        """
        if not current_user.is_authenticated:
            return {}
        from .banking.services import contar_nao_lidas
        return {"notificacoes_nao_lidas": contar_nao_lidas(current_user)}

    @app.before_request
    def _validar_sessao_ativa():
        """
        FASE 2 — item 11 (sessões reais): a cada request, confirma que o
        token de sessão salvo no cookie ainda está ativo no banco. Se a
        pessoa (ou ela mesma em outro dispositivo) encerrou essa sessão em
        "Dispositivos conectados", o acesso é revogado imediatamente aqui
        no backend — não depende do frontend "esquecer" o cookie.
        """
        if not current_user.is_authenticated:
            return None

        from .banking.services import sessao_valida

        token = flask_session.get("sessao_token")
        if not sessao_valida(current_user.id, token):
            logout_user()
            flask_session.pop("sessao_token", None)
            return redirect(url_for("auth.login"))
        return None

    return app
