from decimal import Decimal

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from .forms import PixForm
from .services import calcular_saudacao, obter_extrato_paginado, realizar_transferencia_pix, PixError

dashboard_bp = Blueprint("dashboard", __name__, template_folder="../templates/dashboard")


@dashboard_bp.route("/dashboard")
@login_required
def home():
    conta = current_user.contas.first()
    extrato = obter_extrato_paginado(conta, pagina=1)

    return render_template(
        "dashboard/dashboard.html",
        usuario=current_user,
        conta=conta,
        transacoes=extrato.items,
        saudacao=calcular_saudacao(),
    )


@dashboard_bp.route("/pix", methods=["GET", "POST"])
@login_required
def pix():
    form = PixForm()

    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())

        try:
            realizar_transferencia_pix(current_user, form.email_destino.data, valor_centavos)
            flash("Pix enviado com sucesso!", "success")
            return redirect(url_for("dashboard.home"))
        except PixError as erro:
            flash(str(erro), "error")

    conta = current_user.contas.first()
    return render_template("dashboard/pix.html", form=form, conta=conta)