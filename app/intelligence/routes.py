from datetime import date

from decimal import Decimal

from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, jsonify
from flask_login import login_required, current_user
from flask_wtf.csrf import validate_csrf, ValidationError

from ..extensions import db
from ..models import MensagemIA, PAPEL_USUARIO, PAPEL_ASSISTENTE
from ..dashboard.services import montar_query_extrato
from .forms import AcaoForm, MetaForm, ContribuicaoForm, RetiradaForm, InvestimentoForm, PerguntaIAForm, BuscaForm
from .services import (
    RegraNegocioError,
    listar_metas, obter_meta, criar_meta, contribuir_meta, retirar_da_meta, cancelar_meta, historico_meta,
    listar_investimentos, criar_investimento, remover_investimento, resumo_investimentos,
    evolucao_patrimonio_investido,
    gerar_insights, resumo_do_mes, interpretar_busca,
)
from .ai import ia_configurada, perguntar_assistente, PERGUNTAS_SUGERIDAS
from .pdf_relatorio import gerar_pdf_relatorio
from flask import Response

intelligence_bp = Blueprint("intelligence", __name__, template_folder="../templates/intelligence")


def _conta_atual():
    conta = current_user.contas.first()
    if conta is None:
        abort(404)
    return conta


# ---------------------------------------------------------------------------
# 1/2/3/5 — Metas financeiras
# ---------------------------------------------------------------------------

@intelligence_bp.route("/metas")
@login_required
def metas():
    conta = _conta_atual()
    return render_template("intelligence/metas.html", metas=listar_metas(conta), acao_form=AcaoForm())


@intelligence_bp.route("/metas/nova", methods=["GET", "POST"])
@login_required
def metas_nova():
    form = MetaForm()
    if form.validate_on_submit():
        objetivo_centavos = int((form.valor_objetivo.data * 100).to_integral_value())
        valor_inicial = form.valor_inicial.data if form.valor_inicial.data is not None else Decimal("0")
        inicial_centavos = int((valor_inicial * 100).to_integral_value())
        try:
            meta = criar_meta(
                _conta_atual(), nome=form.nome.data, categoria=form.categoria.data,
                valor_objetivo_centavos=objetivo_centavos, valor_inicial_centavos=inicial_centavos,
                prazo=form.prazo.data, descricao=form.descricao.data,
            )
            flash("Meta criada com sucesso!", "success")
            return redirect(url_for("intelligence.meta_detalhe", meta_id=meta.id))
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return render_template("intelligence/meta_nova.html", form=form)


@intelligence_bp.route("/metas/<int:meta_id>")
@login_required
def meta_detalhe(meta_id):
    conta = _conta_atual()
    try:
        meta = obter_meta(conta, meta_id)
    except RegraNegocioError:
        abort(404)
    return render_template(
        "intelligence/meta_detalhe.html", meta=meta, historico=historico_meta(meta),
        contribuicao_form=ContribuicaoForm(data={"data": date.today()}),
        retirada_form=RetiradaForm(data={"data": date.today()}),
        acao_form=AcaoForm(),
    )


@intelligence_bp.route("/metas/<int:meta_id>/contribuir", methods=["POST"])
@login_required
def meta_contribuir(meta_id):
    form = ContribuicaoForm()
    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())
        try:
            contribuir_meta(_conta_atual(), meta_id, valor_centavos, form.data.data, form.observacao.data)
            flash("Contribuição adicionada com sucesso!", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    else:
        flash("Não foi possível adicionar essa contribuição. Confira o valor informado.", "error")
    return redirect(url_for("intelligence.meta_detalhe", meta_id=meta_id))


@intelligence_bp.route("/metas/<int:meta_id>/retirar", methods=["POST"])
@login_required
def meta_retirar(meta_id):
    form = RetiradaForm()
    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())
        try:
            retirar_da_meta(_conta_atual(), meta_id, valor_centavos, form.data.data, form.observacao.data)
            flash("Valor retirado da meta.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    else:
        flash("Não foi possível retirar esse valor. Confira o valor informado.", "error")
    return redirect(url_for("intelligence.meta_detalhe", meta_id=meta_id))


@intelligence_bp.route("/metas/<int:meta_id>/cancelar", methods=["POST"])
@login_required
def meta_cancelar(meta_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            cancelar_meta(_conta_atual(), meta_id)
            flash("Meta cancelada.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("intelligence.metas"))


# ---------------------------------------------------------------------------
# 6/7/8/9/10 — Investimentos
# ---------------------------------------------------------------------------

@intelligence_bp.route("/investimentos")
@login_required
def investimentos():
    conta = _conta_atual()
    return render_template(
        "intelligence/investimentos.html",
        resumo=resumo_investimentos(conta),
        evolucao=evolucao_patrimonio_investido(conta),
        form=InvestimentoForm(data_aplicacao=date.today()),
        acao_form=AcaoForm(),
    )


@intelligence_bp.route("/investimentos/novo", methods=["POST"])
@login_required
def investimentos_novo():
    form = InvestimentoForm()
    if form.validate_on_submit():
        aplicado_centavos = int((form.valor_aplicado.data * 100).to_integral_value())
        atual_centavos = int((form.valor_atual.data * 100).to_integral_value())
        try:
            criar_investimento(
                _conta_atual(), nome=form.nome.data, tipo=form.tipo.data,
                valor_aplicado_centavos=aplicado_centavos, valor_atual_centavos=atual_centavos,
                data_aplicacao=form.data_aplicacao.data, instituicao=form.instituicao.data,
                observacao=form.observacao.data,
            )
            flash("Investimento adicionado com sucesso!", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    else:
        flash("Não foi possível adicionar o investimento. Confira os dados informados.", "error")
    return redirect(url_for("intelligence.investimentos"))


@intelligence_bp.route("/investimentos/<int:investimento_id>/remover", methods=["POST"])
@login_required
def investimentos_remover(investimento_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            remover_investimento(_conta_atual(), investimento_id)
            flash("Investimento removido.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("intelligence.investimentos"))


# ---------------------------------------------------------------------------
# 11/12/13 — Assistente Financeiro (IA)
# ---------------------------------------------------------------------------

@intelligence_bp.route("/assistente")
@login_required
def assistente():
    mensagens = (
        MensagemIA.query.filter_by(usuario_id=current_user.id)
        .order_by(MensagemIA.criado_em.asc()).limit(40).all()
    )
    return render_template(
        "intelligence/assistente.html",
        mensagens=mensagens, sugestoes=PERGUNTAS_SUGERIDAS,
        ia_configurada=ia_configurada(), form=PerguntaIAForm(),
    )


@intelligence_bp.route("/assistente/perguntar", methods=["POST"])
@login_required
def assistente_perguntar():
    """
    JSON endpoint (chamado via fetch pelo chat) para manter a conversa
    fluida sem recarregar a página inteira a cada pergunta.
    """
    try:
        validate_csrf(request.headers.get("X-CSRFToken", ""))
    except ValidationError:
        return jsonify({"erro": "Sessão expirada, recarregue a página."}), 400

    dados = request.get_json(silent=True) or {}
    pergunta = (dados.get("pergunta") or "").strip()
    if not pergunta or len(pergunta) > 300:
        return jsonify({"erro": "Digite uma pergunta válida."}), 400

    db.session.add(MensagemIA(usuario_id=current_user.id, papel=PAPEL_USUARIO, conteudo=pergunta))

    resposta = perguntar_assistente(_conta_atual(), pergunta)

    db.session.add(MensagemIA(usuario_id=current_user.id, papel=PAPEL_ASSISTENTE, conteudo=resposta))
    db.session.commit()

    return jsonify({"resposta": resposta})


# ---------------------------------------------------------------------------
# 17/18 — Resumo do mês e relatório
# ---------------------------------------------------------------------------

@intelligence_bp.route("/resumo-mensal")
@login_required
def resumo_mensal():
    conta = _conta_atual()
    return render_template(
        "intelligence/resumo_mensal.html",
        resumo=resumo_do_mes(conta), insights=gerar_insights(conta),
    )


@intelligence_bp.route("/relatorio")
@login_required
def relatorio():
    return render_template("intelligence/relatorio.html")


@intelligence_bp.route("/relatorio/pdf")
@login_required
def relatorio_pdf():
    conta = _conta_atual()
    resumo_mes = resumo_do_mes(conta)
    pdf_bytes = gerar_pdf_relatorio(
        usuario_nome=current_user.nome, mes_label=resumo_mes["mes_label"],
        resumo_mes=resumo_mes, metas=listar_metas(conta, apenas_ativas=True),
        investimentos_resumo=resumo_investimentos(conta), insights=gerar_insights(conta),
    )
    nome_arquivo = f"relatorio_financeiro_{date.today().isoformat()}.pdf"
    return Response(
        pdf_bytes, mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}"},
    )


# ---------------------------------------------------------------------------
# 16 — Busca financeira
# ---------------------------------------------------------------------------

@intelligence_bp.route("/busca")
@login_required
def busca():
    conta = _conta_atual()
    termo = request.args.get("q", "").strip()
    resultados = []
    filtros = {}

    if termo:
        filtros = interpretar_busca(termo)
        query = montar_query_extrato(
            conta, texto=filtros.get("texto", ""), periodo=filtros.get("periodo", ""),
            data_inicio=filtros.get("data_inicio", ""), data_fim=filtros.get("data_fim", ""),
            categoria=filtros.get("categoria", ""), direcao=filtros.get("direcao", ""),
        )
        resultados = query.limit(100).all()
        if filtros.get("valor_min_centavos"):
            resultados = [t for t in resultados if abs(t.valor_centavos) >= filtros["valor_min_centavos"]]

    return render_template(
        "intelligence/busca.html", termo=termo, resultados=resultados, filtros=filtros, form=BuscaForm(q=termo),
    )
