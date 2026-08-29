from flask import Blueprint, render_template, redirect, url_for, flash, request, session as flask_session
from flask_login import login_user, logout_user, login_required, current_user

from ..extensions import db, limiter
from ..models import Usuario, Conta
from .forms import LoginForm, CadastroForm

auth_bp = Blueprint("auth", __name__, template_folder="../templates/auth")


def _iniciar_sessao_autenticada(usuario, remember: bool = False):
    """
    Faz login + registra a sessão real no banco (FASE 2 -- item 11) e o
    evento de acesso (FASE 2 -- item 10). Import local para evitar import
    circular entre auth e banking.
    """
    from ..banking.services import abrir_sessao, registrar_login_evento

    login_user(usuario, remember=remember)
    token = abrir_sessao(usuario, ip=request.remote_addr, user_agent=request.headers.get("User-Agent", ""))
    flask_session["sessao_token"] = token
    registrar_login_evento(usuario, ip=request.remote_addr, user_agent=request.headers.get("User-Agent", ""))


@auth_bp.route("/", methods=["GET", "POST"])
@limiter.limit("10 per minute")  # protege contra brute force
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    form = LoginForm()
    if form.validate_on_submit():
        usuario = Usuario.query.filter_by(email=form.email.data.lower()).first()

        if usuario and usuario.checar_senha(form.senha.data):
            if usuario.conta_bloqueada:
                flash("Esta conta está bloqueada. Entre em contato com o suporte.", "error")
                return render_template("auth/login.html", form=form)

            _iniciar_sessao_autenticada(usuario, remember=form.lembrar.data)
            return redirect(url_for("dashboard.home"))

        # Mensagem genérica de propósito: não revelar se foi o email ou a senha que errou
        flash("Email ou senha inválidos.", "error")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/cadastro", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def cadastro():
    form = CadastroForm()
    if form.validate_on_submit():
        usuario = Usuario(
            nome=form.nome.data.strip(),
            email=form.email.data.lower().strip(),
            cpf="".join(filter(str.isdigit, form.cpf.data)),
        )
        usuario.set_senha(form.senha.data)
        db.session.add(usuario)
        db.session.flush()  # gera o usuario.id sem commitar ainda

        # Toda conta nova já nasce com uma conta corrente zerada
        conta = Conta(usuario_id=usuario.id, tipo="corrente")
        db.session.add(conta)
        db.session.commit()

        _iniciar_sessao_autenticada(usuario)
        flash("Conta criada com sucesso!", "success")
        return redirect(url_for("dashboard.home"))

    return render_template("auth/cadastro.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    token = flask_session.pop("sessao_token", None)
    if token:
        from ..models import SessaoAtiva
        sessao = SessaoAtiva.query.filter_by(session_token=token, usuario_id=current_user.id).first()
        if sessao:
            sessao.ativa = False
            db.session.commit()

    logout_user()
    return redirect(url_for("auth.login"))
