from decimal import Decimal

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user

from ..models.transacao import CATEGORIAS
from .forms import PixForm
from .services import (
    calcular_saudacao,
    obter_extrato_paginado,
    realizar_transferencia_pix,
    resumo_financeiro,
    grafico_entradas_saidas,
    resumo_categorias_mes,
    tipos_operacao_disponiveis,
    PixError,
)

dashboard_bp = Blueprint("dashboard", __name__, template_folder="../templates/dashboard")


@dashboard_bp.route("/dashboard")
@login_required
def home():
    # current_user.contas é sempre filtrado pelo usuário logado — nenhuma
    # rota do dashboard aceita id de conta vindo de fora, então não há como
    # um usuário autenticado enxergar dado de outro.
    conta = current_user.contas.first()
    extrato = obter_extrato_paginado(conta, pagina=1)

    # FASE 3: seção "Suas metas" e "Insights financeiros" do dashboard —
    # import local para não criar dependência circular entre os blueprints.
    from ..intelligence.services import metas_resumo_dashboard, gerar_insights

    return render_template(
        "dashboard/dashboard.html",
        usuario=current_user,
        conta=conta,
        transacoes=extrato.items,
        saudacao=calcular_saudacao(),
        resumo=resumo_financeiro(conta),
        grafico_mensal=grafico_entradas_saidas(conta, meses=6),
        categorias_mes=resumo_categorias_mes(conta),
        categorias_disponiveis=CATEGORIAS,
        tipos_operacao=tipos_operacao_disponiveis(conta),
        metas_dashboard=metas_resumo_dashboard(conta),
        insights=gerar_insights(conta),
    )


@dashboard_bp.route("/pix", methods=["GET", "POST"])
@login_required
def pix():
    form = PixForm()

    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())

        try:
            transacao = realizar_transferencia_pix(current_user, form.email_destino.data, valor_centavos)
            flash("Pix enviado com sucesso!", "success")
            return redirect(url_for("banking.pix_comprovante", transacao_id=transacao.id))
        except PixError as erro:
            flash(str(erro), "error")

    conta = current_user.contas.first()
    return render_template("dashboard/pix.html", form=form, conta=conta)