import secrets
from calendar import monthrange
from datetime import datetime, date, time, timedelta

from ..extensions import db
from ..models import (
    Cartao, TIPO_FISICO, TIPO_VIRTUAL,
    CARTAO_ATIVO, CARTAO_BLOQUEADO, CARTAO_REVOGADO,
    PixAgendado, PixRecorrente,
    STATUS_AGENDADO, STATUS_CANCELADO,
    PERIODICIDADE_SEMANAL, PERIODICIDADE_QUINZENAL, PERIODICIDADE_MENSAL,
    Notificacao, criar_notificacao,
    LoginEvento, SessaoAtiva, resumir_user_agent,
    Transacao,
)
from ..models.transacao import CATEGORIA_PADRAO


class RegraNegocioError(Exception):
    """Erro de validação de uma operação da FASE 2 (mensagem amigável)."""


def _fmt_reais(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


# ---------------------------------------------------------------------------
# 1 e 2 — Cartão digital e cartão virtual
# ---------------------------------------------------------------------------

def obter_ou_criar_cartao_fisico(conta) -> Cartao:
    """Todo usuário tem exatamente um cartão físico — criado na primeira visita."""
    cartao = Cartao.query.filter_by(conta_id=conta.id, tipo=TIPO_FISICO).first()
    if cartao is None:
        # O limite do cartão nasce coerente com o que a conta já usa como
        # "fatura atual" (dado real da FASE 1), nunca um valor fictício solto.
        limite_sugerido = max(conta.fatura_cartao_centavos * 3, 300000)
        cartao = Cartao.criar(conta.id, tipo=TIPO_FISICO, limite_total_centavos=limite_sugerido)
        cartao.limite_utilizado_centavos = conta.fatura_cartao_centavos
        db.session.add(cartao)
        db.session.commit()
    return cartao


def listar_cartoes_virtuais(conta) -> list:
    cartao_fisico = Cartao.query.filter_by(conta_id=conta.id, tipo=TIPO_FISICO).first()
    if cartao_fisico is None:
        return []
    return (
        Cartao.query.filter_by(conta_id=conta.id, tipo=TIPO_VIRTUAL)
        .order_by(Cartao.criado_em.desc()).all()
    )


def gerar_cartao_virtual(conta, apelido: str, limite_centavos: int) -> Cartao:
    cartao_fisico = obter_ou_criar_cartao_fisico(conta)
    virtual = Cartao.criar(
        conta.id, tipo=TIPO_VIRTUAL, cartao_pai_id=cartao_fisico.id,
        limite_total_centavos=limite_centavos, apelido=apelido or "Cartão virtual",
    )
    db.session.add(virtual)
    db.session.commit()
    return virtual


def _cartao_da_conta_ou_falha(conta, cartao_id: int) -> Cartao:
    """Garante que o cartão pertence à conta do usuário autenticado."""
    cartao = Cartao.query.filter_by(id=cartao_id, conta_id=conta.id).first()
    if cartao is None:
        raise RegraNegocioError("Cartão não encontrado.")
    return cartao


def bloquear_cartao(conta, cartao_id: int) -> Cartao:
    cartao = _cartao_da_conta_ou_falha(conta, cartao_id)
    cartao.status = CARTAO_BLOQUEADO
    db.session.commit()
    return cartao


def desbloquear_cartao(conta, cartao_id: int) -> Cartao:
    cartao = _cartao_da_conta_ou_falha(conta, cartao_id)
    cartao.status = CARTAO_ATIVO
    db.session.commit()
    return cartao


def revogar_cartao_virtual(conta, cartao_id: int) -> Cartao:
    cartao = _cartao_da_conta_ou_falha(conta, cartao_id)
    if cartao.tipo != TIPO_VIRTUAL:
        raise RegraNegocioError("Apenas cartões virtuais podem ser excluídos.")
    cartao.status = CARTAO_REVOGADO
    db.session.commit()
    return cartao


# ---------------------------------------------------------------------------
# 3 — Fatura (usa dados reais: fatura_cartao_centavos da conta + transações
# de saída reais do usuário como "compras" do período em aberto)
# ---------------------------------------------------------------------------

def _proximo_dia_no_mes(referencia: date, dia: int, avancar_mes: bool = False) -> date:
    """Devolve uma data com `dia` no mês de `referencia` (ou no mês seguinte)."""
    ano, mes = referencia.year, referencia.month
    if avancar_mes:
        mes += 1
        if mes > 12:
            mes = 1
            ano += 1
    dia_valido = min(dia, monthrange(ano, mes)[1])
    return date(ano, mes, dia_valido)


def dados_fatura(conta, cartao: Cartao) -> dict:
    """
    Ciclo simplificado: fatura fecha todo mês no dia `fechamento_dia` e
    vence no dia `vencimento_dia` do mês seguinte ao fechamento. As
    "compras da fatura" são as saídas reais do mês corrente até hoje.
    """
    hoje = date.today()

    fechamento = _proximo_dia_no_mes(hoje, cartao.fechamento_dia)
    inicio_ciclo = hoje.replace(day=1)
    fim_ciclo = hoje

    vencimento = _proximo_dia_no_mes(hoje, cartao.vencimento_dia)
    if vencimento <= hoje:
        vencimento = _proximo_dia_no_mes(hoje, cartao.vencimento_dia, avancar_mes=True)

    inicio_dt = datetime.combine(inicio_ciclo, time.min)
    fim_dt = datetime.combine(fim_ciclo, time.max)

    compras = (
        Transacao.query.filter(
            Transacao.conta_id == conta.id,
            Transacao.valor_centavos < 0,
            Transacao.criado_em >= inicio_dt,
            Transacao.criado_em <= fim_dt,
        ).order_by(Transacao.criado_em.desc()).all()
    )

    total_fatura = conta.fatura_cartao_centavos
    dias_para_vencer = (vencimento - hoje).days

    if dias_para_vencer < 0:
        status = "vencida"
    elif dias_para_vencer <= 3:
        status = "proxima_vencimento"
    else:
        status = "em_aberto"

    return {
        "valor_atual_centavos": total_fatura,
        "valor_atual_reais": _fmt_reais(total_fatura),
        "limite_total_reais": cartao.limite_total_reais,
        "limite_disponivel_reais": cartao.limite_disponivel_reais,
        "fechamento": fechamento,
        "vencimento": vencimento,
        "status": status,
        "dias_para_vencer": dias_para_vencer,
        "compras": compras,
        "total_fatura_reais": _fmt_reais(total_fatura),
        "valor_pago_reais": _fmt_reais(0),
        "valor_restante_reais": _fmt_reais(total_fatura),
    }


# ---------------------------------------------------------------------------
# 5 — Pix agendado
# ---------------------------------------------------------------------------

def agendar_pix(conta, *, destinatario_nome, destinatario_chave, valor_centavos,
                 data_pagamento: date, descricao: str = None, recorrente_id: int = None) -> PixAgendado:
    if valor_centavos <= 0:
        raise RegraNegocioError("O valor precisa ser maior que zero.")
    if data_pagamento < date.today() and recorrente_id is None:
        raise RegraNegocioError("A data do agendamento não pode ser no passado.")

    pix = PixAgendado(
        conta_id=conta.id,
        recorrente_id=recorrente_id,
        destinatario_nome=destinatario_nome.strip(),
        destinatario_chave=destinatario_chave.strip(),
        valor_centavos=valor_centavos,
        data_pagamento=data_pagamento,
        descricao=(descricao or "").strip() or None,
    )
    db.session.add(pix)
    db.session.commit()
    return pix


def listar_pix_agendados(conta) -> list:
    return (
        PixAgendado.query.filter_by(conta_id=conta.id)
        .order_by(PixAgendado.data_pagamento.asc()).all()
    )


def cancelar_pix_agendado(conta, pix_id: int) -> PixAgendado:
    pix = PixAgendado.query.filter_by(id=pix_id, conta_id=conta.id).first()
    if pix is None:
        raise RegraNegocioError("Pix agendado não encontrado.")
    if not pix.pode_cancelar:
        raise RegraNegocioError("Só é possível cancelar um Pix que ainda está agendado.")
    pix.status = STATUS_CANCELADO
    db.session.commit()
    return pix


# ---------------------------------------------------------------------------
# 6 — Pix recorrente
# ---------------------------------------------------------------------------

def criar_pix_recorrente(conta, *, destinatario_nome, destinatario_chave, valor_centavos,
                          periodicidade, data_inicial: date, data_final: date = None,
                          descricao: str = None) -> PixRecorrente:
    if valor_centavos <= 0:
        raise RegraNegocioError("O valor precisa ser maior que zero.")
    if periodicidade not in {PERIODICIDADE_SEMANAL, PERIODICIDADE_QUINZENAL, PERIODICIDADE_MENSAL}:
        raise RegraNegocioError("Periodicidade inválida.")
    if data_final and data_final < data_inicial:
        raise RegraNegocioError("A data final não pode ser anterior à data inicial.")

    recorrente = PixRecorrente(
        conta_id=conta.id,
        destinatario_nome=destinatario_nome.strip(),
        destinatario_chave=destinatario_chave.strip(),
        valor_centavos=valor_centavos,
        periodicidade=periodicidade,
        data_inicial=data_inicial,
        data_final=data_final,
        descricao=(descricao or "").strip() or None,
        status="ativo",
    )
    db.session.add(recorrente)
    db.session.flush()

    # A primeira ocorrência já nasce agendada — próximas seriam geradas por
    # uma rotina periódica (fora do escopo desta simulação).
    db.session.add(PixAgendado(
        conta_id=conta.id,
        recorrente_id=recorrente.id,
        destinatario_nome=recorrente.destinatario_nome,
        destinatario_chave=recorrente.destinatario_chave,
        valor_centavos=recorrente.valor_centavos,
        data_pagamento=data_inicial,
        descricao=recorrente.descricao,
    ))
    db.session.commit()
    return recorrente


def listar_pix_recorrentes(conta) -> list:
    return (
        PixRecorrente.query.filter_by(conta_id=conta.id)
        .order_by(PixRecorrente.criado_em.desc()).all()
    )


def _recorrente_da_conta_ou_falha(conta, recorrente_id: int) -> PixRecorrente:
    recorrente = PixRecorrente.query.filter_by(id=recorrente_id, conta_id=conta.id).first()
    if recorrente is None:
        raise RegraNegocioError("Pix recorrente não encontrado.")
    return recorrente


def pausar_pix_recorrente(conta, recorrente_id: int) -> PixRecorrente:
    recorrente = _recorrente_da_conta_ou_falha(conta, recorrente_id)
    recorrente.status = "pausado"
    db.session.commit()
    return recorrente


def ativar_pix_recorrente(conta, recorrente_id: int) -> PixRecorrente:
    recorrente = _recorrente_da_conta_ou_falha(conta, recorrente_id)
    recorrente.status = "ativo"
    db.session.commit()
    return recorrente


def cancelar_pix_recorrente(conta, recorrente_id: int) -> PixRecorrente:
    recorrente = _recorrente_da_conta_ou_falha(conta, recorrente_id)
    recorrente.status = "cancelado"
    for ocorrencia in recorrente.ocorrencias.filter_by(status=STATUS_AGENDADO):
        ocorrencia.status = STATUS_CANCELADO
    db.session.commit()
    return recorrente


# ---------------------------------------------------------------------------
# 7 — Notificações
# ---------------------------------------------------------------------------

def listar_notificacoes(usuario, apenas_nao_lidas: bool = False, limite: int = 50) -> list:
    query = Notificacao.query.filter_by(usuario_id=usuario.id)
    if apenas_nao_lidas:
        query = query.filter_by(lida=False)
    return query.order_by(Notificacao.criado_em.desc()).limit(limite).all()


def contar_nao_lidas(usuario) -> int:
    return Notificacao.query.filter_by(usuario_id=usuario.id, lida=False).count()


def marcar_notificacao_lida(usuario, notificacao_id: int) -> Notificacao:
    notificacao = Notificacao.query.filter_by(id=notificacao_id, usuario_id=usuario.id).first()
    if notificacao is None:
        raise RegraNegocioError("Notificação não encontrada.")
    notificacao.lida = True
    db.session.commit()
    return notificacao


def marcar_todas_lidas(usuario) -> int:
    quantidade = Notificacao.query.filter_by(usuario_id=usuario.id, lida=False).update({"lida": True})
    db.session.commit()
    return quantidade


def notificar_pix_enviado(usuario, valor_centavos: int):
    criar_notificacao(
        usuario.id, "Pix enviado", f"Pix de {_fmt_reais(valor_centavos)} realizado com sucesso.",
        tipo="pix_enviado",
    )


def notificar_pix_recebido(usuario, valor_centavos: int):
    criar_notificacao(
        usuario.id, "Pix recebido", f"Você recebeu {_fmt_reais(valor_centavos)}.",
        tipo="pix_recebido",
    )


# ---------------------------------------------------------------------------
# 8/9 — Perfil e configurações
# ---------------------------------------------------------------------------

def atualizar_perfil(usuario, nome: str, email: str):
    from ..models import Usuario

    email = email.lower().strip()
    if email != usuario.email:
        if Usuario.query.filter(Usuario.email == email, Usuario.id != usuario.id).first():
            raise RegraNegocioError("Já existe uma conta com este email.")
        usuario.email = email

    usuario.nome = nome.strip()
    db.session.commit()
    return usuario


def alterar_senha(usuario, senha_atual: str, nova_senha: str):
    if not usuario.checar_senha(senha_atual):
        raise RegraNegocioError("A senha atual informada está incorreta.")
    usuario.set_senha(nova_senha)
    db.session.commit()
    criar_notificacao(
        usuario.id, "Senha alterada", "A senha da sua conta foi alterada com sucesso.",
        tipo="seguranca",
    )
    db.session.commit()


def atualizar_preferencias(usuario, tema: str, notificacoes_email_ativas: bool):
    if tema not in {"light", "dark"}:
        raise RegraNegocioError("Tema inválido.")
    usuario.tema = tema
    usuario.notificacoes_email_ativas = notificacoes_email_ativas
    db.session.commit()
    return usuario


def bloquear_conta(usuario):
    usuario.conta_bloqueada = True
    encerrar_todas_sessoes(usuario)
    db.session.commit()


def desbloquear_conta(usuario):
    usuario.conta_bloqueada = False
    db.session.commit()


# ---------------------------------------------------------------------------
# 10/11 — Histórico de acesso e sessões
# ---------------------------------------------------------------------------

def registrar_login_evento(usuario, ip: str, user_agent: str, tipo: str = "login"):
    evento = LoginEvento(
        usuario_id=usuario.id, tipo=tipo,
        dispositivo=resumir_user_agent(user_agent), ip=ip,
    )
    db.session.add(evento)
    db.session.commit()
    return evento


def listar_login_eventos(usuario, limite: int = 30) -> list:
    return (
        LoginEvento.query.filter_by(usuario_id=usuario.id)
        .order_by(LoginEvento.criado_em.desc()).limit(limite).all()
    )


def abrir_sessao(usuario, ip: str, user_agent: str) -> str:
    """Cria uma sessão real no banco e devolve o token a gravar no cookie."""
    token = secrets.token_hex(24)
    sessao = SessaoAtiva(
        usuario_id=usuario.id, session_token=token,
        dispositivo=resumir_user_agent(user_agent), ip=ip,
    )
    db.session.add(sessao)
    db.session.commit()
    return token


def sessao_valida(usuario_id: int, token: str) -> bool:
    if not token:
        return False
    sessao = SessaoAtiva.query.filter_by(session_token=token, usuario_id=usuario_id, ativa=True).first()
    if sessao is None:
        return False
    sessao.ultimo_acesso = datetime.utcnow()
    db.session.commit()
    return True


def listar_sessoes(usuario) -> list:
    return (
        SessaoAtiva.query.filter_by(usuario_id=usuario.id, ativa=True)
        .order_by(SessaoAtiva.ultimo_acesso.desc()).all()
    )


def encerrar_sessao(usuario, sessao_id: int, token_atual: str):
    sessao = SessaoAtiva.query.filter_by(id=sessao_id, usuario_id=usuario.id).first()
    if sessao is None:
        raise RegraNegocioError("Sessão não encontrada.")
    sessao.ativa = False
    db.session.commit()
    return sessao.session_token == token_atual  # True se o usuário encerrou a própria sessão atual


def encerrar_outras_sessoes(usuario, token_atual: str) -> int:
    quantidade = (
        SessaoAtiva.query.filter(
            SessaoAtiva.usuario_id == usuario.id,
            SessaoAtiva.session_token != token_atual,
            SessaoAtiva.ativa.is_(True),
        ).update({"ativa": False}, synchronize_session=False)
    )
    db.session.commit()
    return quantidade


def encerrar_todas_sessoes(usuario):
    SessaoAtiva.query.filter_by(usuario_id=usuario.id, ativa=True).update({"ativa": False})
    db.session.commit()
