from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from ..extensions import db, limiter
from ..models import Usuario, Conta
from .forms import LoginForm, CadastroForm

auth_bp = Blueprint("auth", __name__, template_folder="../templates/auth")


@auth_bp.route("/", methods=["GET", "POST"])
@limiter.limit("10 per minute")  # protege contra brute force
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.home"))

    form = LoginForm()
    if form.validate_on_submit():
        usuario = Usuario.query.filter_by(email=form.email.data.lower()).first()

        if usuario and usuario.checar_senha(form.senha.data):
            login_user(usuario, remember=form.lembrar.data)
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

        login_user(usuario)
        flash("Conta criada com sucesso!", "success")
        return redirect(url_for("dashboard.home"))

    return render_template("auth/cadastro.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
