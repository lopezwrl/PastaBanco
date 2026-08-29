from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, Response
from flask_login import login_required, current_user

from ..extensions import db
from ..models import Transacao
from .forms import (
    AcaoForm, CartaoVirtualForm, PixAgendarForm, PixRecorrenteForm,
    PerfilForm, SenhaForm, PreferenciasForm,
)
from .services import (
    RegraNegocioError,
    obter_ou_criar_cartao_fisico, listar_cartoes_virtuais, gerar_cartao_virtual,
    bloquear_cartao, desbloquear_cartao, revogar_cartao_virtual,
    dados_fatura,
    agendar_pix, listar_pix_agendados, cancelar_pix_agendado,
    criar_pix_recorrente, listar_pix_recorrentes,
    pausar_pix_recorrente, ativar_pix_recorrente, cancelar_pix_recorrente,
    listar_notificacoes, contar_nao_lidas, marcar_notificacao_lida, marcar_todas_lidas,
    atualizar_perfil, alterar_senha, atualizar_preferencias,
    bloquear_conta, desbloquear_conta,
    listar_login_eventos, listar_sessoes, encerrar_sessao, encerrar_outras_sessoes,
)
from .pdf_comprovante import gerar_pdf_comprovante

banking_bp = Blueprint("banking", __name__, template_folder="../templates/banking")


def _conta_atual():
    conta = current_user.contas.first()
    if conta is None:
        abort(404)
    return conta


# ---------------------------------------------------------------------------
# 1/2 — Cartão digital e cartão virtual
# ---------------------------------------------------------------------------

@banking_bp.route("/cartao")
@login_required
def meu_cartao():
    conta = _conta_atual()
    cartao = obter_ou_criar_cartao_fisico(conta)
    virtuais = listar_cartoes_virtuais(conta)
    return render_template(
        "banking/cartao.html",
        cartao=cartao, virtuais=virtuais,
        form_virtual=CartaoVirtualForm(), acao_form=AcaoForm(),
    )


@banking_bp.route("/cartao/<int:cartao_id>/bloquear", methods=["POST"])
@login_required
def cartao_bloquear(cartao_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            bloquear_cartao(_conta_atual(), cartao_id)
            flash("Cartão bloqueado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.meu_cartao"))


@banking_bp.route("/cartao/<int:cartao_id>/desbloquear", methods=["POST"])
@login_required
def cartao_desbloquear(cartao_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            desbloquear_cartao(_conta_atual(), cartao_id)
            flash("Cartão desbloqueado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.meu_cartao"))


@banking_bp.route("/cartao/<int:cartao_id>/revogar", methods=["POST"])
@login_required
def cartao_revogar(cartao_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            revogar_cartao_virtual(_conta_atual(), cartao_id)
            flash("Cartão virtual excluído.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.meu_cartao"))


@banking_bp.route("/cartao/virtual/gerar", methods=["POST"])
@login_required
def cartao_virtual_gerar():
    form = CartaoVirtualForm()
    if form.validate_on_submit():
        limite_centavos = int((form.limite.data * 100).to_integral_value())
        gerar_cartao_virtual(_conta_atual(), form.apelido.data, limite_centavos)
        flash("Cartão virtual gerado com sucesso!", "success")
    else:
        flash("Não foi possível gerar o cartão virtual. Confira os dados.", "error")
    return redirect(url_for("banking.meu_cartao"))


# ---------------------------------------------------------------------------
# 3 — Fatura
# ---------------------------------------------------------------------------

@banking_bp.route("/fatura")
@login_required
def fatura():
    conta = _conta_atual()
    cartao = obter_ou_criar_cartao_fisico(conta)
    fatura_info = dados_fatura(conta, cartao)
    return render_template("banking/fatura.html", cartao=cartao, fatura=fatura_info)


# ---------------------------------------------------------------------------
# 4 — Comprovante de Pix
# ---------------------------------------------------------------------------

def _transacao_pix_do_usuario_ou_404(transacao_id: int) -> Transacao:
    conta = _conta_atual()
    transacao = Transacao.query.filter_by(id=transacao_id, conta_id=conta.id).first()
    if transacao is None or transacao.tipo not in ("Pix enviado", "Pix recebido"):
        abort(404)
    return transacao


@banking_bp.route("/pix/comprovante/<int:transacao_id>")
@login_required
def pix_comprovante(transacao_id):
    transacao = _transacao_pix_do_usuario_ou_404(transacao_id)
    return render_template("banking/pix_comprovante.html", t=transacao)


@banking_bp.route("/pix/comprovante/<int:transacao_id>/pdf")
@login_required
def pix_comprovante_pdf(transacao_id):
    transacao = _transacao_pix_do_usuario_ou_404(transacao_id)

    destinatario = transacao.nome.split(" ", 2)[-1] if " " in transacao.nome else transacao.nome
    pdf_bytes = gerar_pdf_comprovante(
        pagador_nome=current_user.nome if transacao.tipo == "Pix enviado" else destinatario,
        pagador_email=current_user.email,
        recebedor_nome=destinatario if transacao.tipo == "Pix enviado" else current_user.nome,
        valor_reais=transacao.valor_reais.lstrip("+-"),
        data_str=transacao.criado_em.strftime("%d/%m/%Y"),
        hora_str=transacao.criado_em.strftime("%H:%M"),
        identificador=f"PIX{transacao.id:010d}",
        tipo_operacao=transacao.tipo,
        status="Concluído",
    )

    nome_arquivo = f"comprovante_pix_{transacao.id}.pdf"
    return Response(
        pdf_bytes, mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}"},
    )


# ---------------------------------------------------------------------------
# 5 — Pix agendado
# ---------------------------------------------------------------------------

@banking_bp.route("/pix/agendar", methods=["GET", "POST"])
@login_required
def pix_agendar():
    form = PixAgendarForm()
    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())
        try:
            agendar_pix(
                _conta_atual(),
                destinatario_nome=form.destinatario_nome.data,
                destinatario_chave=form.destinatario_chave.data,
                valor_centavos=valor_centavos,
                data_pagamento=form.data_pagamento.data,
                descricao=form.descricao.data,
            )
            flash("Pix agendado com sucesso!", "success")
            return redirect(url_for("banking.pix_agendados"))
        except RegraNegocioError as erro:
            flash(str(erro), "error")

    return render_template("banking/pix_agendar.html", form=form)


@banking_bp.route("/pix/agendados")
@login_required
def pix_agendados():
    conta = _conta_atual()
    return render_template(
        "banking/pix_agendados.html",
        agendamentos=listar_pix_agendados(conta), acao_form=AcaoForm(),
    )


@banking_bp.route("/pix/agendados/<int:pix_id>/cancelar", methods=["POST"])
@login_required
def pix_agendado_cancelar(pix_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            cancelar_pix_agendado(_conta_atual(), pix_id)
            flash("Pix agendado cancelado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.pix_agendados"))


# ---------------------------------------------------------------------------
# 6 — Pix recorrente
# ---------------------------------------------------------------------------

@banking_bp.route("/pix/recorrente/novo", methods=["GET", "POST"])
@login_required
def pix_recorrente_novo():
    form = PixRecorrenteForm()
    if form.validate_on_submit():
        valor_centavos = int((form.valor.data * 100).to_integral_value())
        try:
            criar_pix_recorrente(
                _conta_atual(),
                destinatario_nome=form.destinatario_nome.data,
                destinatario_chave=form.destinatario_chave.data,
                valor_centavos=valor_centavos,
                periodicidade=form.periodicidade.data,
                data_inicial=form.data_inicial.data,
                data_final=form.data_final.data,
                descricao=form.descricao.data,
            )
            flash("Pix recorrente criado com sucesso!", "success")
            return redirect(url_for("banking.pix_recorrentes"))
        except RegraNegocioError as erro:
            flash(str(erro), "error")

    return render_template("banking/pix_recorrente.html", form=form)


@banking_bp.route("/pagamentos-recorrentes")
@login_required
def pix_recorrentes():
    conta = _conta_atual()
    return render_template(
        "banking/pix_recorrentes.html",
        recorrentes=listar_pix_recorrentes(conta), acao_form=AcaoForm(),
    )


@banking_bp.route("/pagamentos-recorrentes/<int:recorrente_id>/pausar", methods=["POST"])
@login_required
def pix_recorrente_pausar(recorrente_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            pausar_pix_recorrente(_conta_atual(), recorrente_id)
            flash("Pagamento recorrente pausado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.pix_recorrentes"))


@banking_bp.route("/pagamentos-recorrentes/<int:recorrente_id>/ativar", methods=["POST"])
@login_required
def pix_recorrente_ativar(recorrente_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            ativar_pix_recorrente(_conta_atual(), recorrente_id)
            flash("Pagamento recorrente reativado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.pix_recorrentes"))


@banking_bp.route("/pagamentos-recorrentes/<int:recorrente_id>/cancelar", methods=["POST"])
@login_required
def pix_recorrente_cancelar(recorrente_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            cancelar_pix_recorrente(_conta_atual(), recorrente_id)
            flash("Pagamento recorrente cancelado.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.pix_recorrentes"))


# ---------------------------------------------------------------------------
# 7 — Notificações
# ---------------------------------------------------------------------------

@banking_bp.route("/notificacoes")
@login_required
def notificacoes():
    return render_template(
        "banking/notificacoes.html",
        notificacoes=listar_notificacoes(current_user), acao_form=AcaoForm(),
    )


@banking_bp.route("/notificacoes/<int:notificacao_id>/ler", methods=["POST"])
@login_required
def notificacao_ler(notificacao_id):
    form = AcaoForm()
    if form.validate_on_submit():
        try:
            marcar_notificacao_lida(current_user, notificacao_id)
        except RegraNegocioError:
            pass
    destino = request.form.get("proximo") or url_for("banking.notificacoes")
    return redirect(destino)


@banking_bp.route("/notificacoes/marcar-todas", methods=["POST"])
@login_required
def notificacoes_marcar_todas():
    form = AcaoForm()
    if form.validate_on_submit():
        marcar_todas_lidas(current_user)
        flash("Todas as notificações foram marcadas como lidas.", "success")
    return redirect(url_for("banking.notificacoes"))


# ---------------------------------------------------------------------------
# 8 — Perfil
# ---------------------------------------------------------------------------

@banking_bp.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    form = PerfilForm(obj=current_user)
    if form.validate_on_submit():
        try:
            atualizar_perfil(current_user, form.nome.data, form.email.data)
            flash("Perfil atualizado com sucesso!", "success")
            return redirect(url_for("banking.perfil"))
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return render_template("banking/perfil.html", form=form)


# ---------------------------------------------------------------------------
# 9 — Configurações
# ---------------------------------------------------------------------------

@banking_bp.route("/configuracoes")
@login_required
def configuracoes():
    senha_form = SenhaForm()
    preferencias_form = PreferenciasForm(
        tema=current_user.tema, notificacoes_email_ativas=current_user.notificacoes_email_ativas,
    )
    return render_template(
        "banking/configuracoes.html",
        senha_form=senha_form, preferencias_form=preferencias_form, acao_form=AcaoForm(),
    )


@banking_bp.route("/configuracoes/senha", methods=["POST"])
@login_required
def configuracoes_senha():
    form = SenhaForm()
    if form.validate_on_submit():
        try:
            alterar_senha(current_user, form.senha_atual.data, form.nova_senha.data)
            flash("Senha alterada com sucesso!", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    else:
        flash("Não foi possível alterar a senha. Confira os dados informados.", "error")
    return redirect(url_for("banking.configuracoes"))


@banking_bp.route("/configuracoes/preferencias", methods=["POST"])
@login_required
def configuracoes_preferencias():
    form = PreferenciasForm()
    if form.validate_on_submit():
        atualizar_preferencias(current_user, form.tema.data, form.notificacoes_email_ativas.data)
        flash("Preferências salvas.", "success")
    return redirect(url_for("banking.configuracoes"))


@banking_bp.route("/configuracoes/bloquear-conta", methods=["POST"])
@login_required
def configuracoes_bloquear_conta():
    form = AcaoForm()
    if form.validate_on_submit():
        bloquear_conta(current_user)
        from flask_login import logout_user
        logout_user()
        flash("Sua conta foi bloqueada por segurança. Entre em contato com o suporte para reativá-la.", "info")
        return redirect(url_for("auth.login"))
    return redirect(url_for("banking.configuracoes"))


# ---------------------------------------------------------------------------
# 10 — Atividade da conta (histórico de acessos)
# ---------------------------------------------------------------------------

@banking_bp.route("/atividade")
@login_required
def atividade():
    return render_template("banking/atividade.html", eventos=listar_login_eventos(current_user))


# ---------------------------------------------------------------------------
# 11 — Sessões / dispositivos conectados
# ---------------------------------------------------------------------------

@banking_bp.route("/sessoes")
@login_required
def sessoes():
    from flask import session as flask_session
    token_atual = flask_session.get("sessao_token")
    return render_template(
        "banking/sessoes.html",
        sessoes=listar_sessoes(current_user), token_atual=token_atual, acao_form=AcaoForm(),
    )


@banking_bp.route("/sessoes/<int:sessao_id>/encerrar", methods=["POST"])
@login_required
def sessao_encerrar(sessao_id):
    from flask import session as flask_session
    from flask_login import logout_user

    form = AcaoForm()
    if form.validate_on_submit():
        try:
            token_atual = flask_session.get("sessao_token")
            era_a_atual = encerrar_sessao(current_user, sessao_id, token_atual)
            if era_a_atual:
                logout_user()
                flash("Sessão encerrada. Faça login novamente.", "info")
                return redirect(url_for("auth.login"))
            flash("Sessão encerrada.", "success")
        except RegraNegocioError as erro:
            flash(str(erro), "error")
    return redirect(url_for("banking.sessoes"))


@banking_bp.route("/sessoes/encerrar-outras", methods=["POST"])
@login_required
def sessoes_encerrar_outras():
    from flask import session as flask_session

    form = AcaoForm()
    if form.validate_on_submit():
        token_atual = flask_session.get("sessao_token")
        quantidade = encerrar_outras_sessoes(current_user, token_atual)
        flash(f"{quantidade} outra(s) sessão(ões) encerrada(s).", "success")
    return redirect(url_for("banking.sessoes"))
