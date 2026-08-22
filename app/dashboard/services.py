from datetime import datetime, timedelta, date, time
from calendar import monthrange

from sqlalchemy import func, and_, or_

from ..extensions import db
from ..models import Usuario, Conta, Transacao
from ..models.transacao import CATEGORIAS, CATEGORIA_PADRAO


class PixError(Exception):
    """Erro de negócio ao tentar realizar uma transferência Pix."""


# ---------------------------------------------------------------------------
# FASE 1 — Central Financeira
# Funções de agregação. Tudo é calculado no backend (SQL agregado, não Python
# puro sobre listas grandes) para evitar carregar o extrato inteiro na
# memória a cada acesso ao dashboard.
# ---------------------------------------------------------------------------

MESES_ABREV = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
               "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

FILTROS_PERIODO_VALIDOS = {"hoje", "7dias", "30dias", "mes_atual", "mes_anterior", "personalizado", "todos"}


def _inicio_fim_mes(referencia: date):
    """Retorna (primeiro_dia, ultimo_dia) do mês de `referencia`."""
    primeiro = referencia.replace(day=1)
    ultimo_dia_num = monthrange(referencia.year, referencia.month)[1]
    ultimo = referencia.replace(day=ultimo_dia_num)
    return primeiro, ultimo


def _mes_anterior(referencia: date) -> date:
    primeiro_dia_mes_atual = referencia.replace(day=1)
    return primeiro_dia_mes_atual - timedelta(days=1)


def _somar_entradas_saidas(conta_id: int, inicio: date, fim: date):
    """
    Soma, agregado no banco (SUM + CASE), entradas e saídas (em centavos)
    de uma conta dentro do intervalo [inicio, fim] (datas inclusive).
    """
    inicio_dt = datetime.combine(inicio, time.min)
    fim_dt = datetime.combine(fim, time.max)

    resultado = db.session.query(
        func.coalesce(
            func.sum(func.max(Transacao.valor_centavos, 0)), 0
        ).label("entradas"),
        func.coalesce(
            func.sum(func.abs(func.min(Transacao.valor_centavos, 0))), 0
        ).label("saidas"),
    ).filter(
        Transacao.conta_id == conta_id,
        Transacao.criado_em >= inicio_dt,
        Transacao.criado_em <= fim_dt,
    ).one()

    return int(resultado.entradas or 0), int(resultado.saidas or 0)


def _variacao_percentual(atual: int, anterior: int):
    """
    Retorna a variação percentual entre dois valores em centavos, ou None
    quando não há dado suficiente do mês anterior para comparar.
    """
    if anterior == 0:
        return None
    variacao = ((atual - anterior) / abs(anterior)) * 100
    return round(variacao, 1)


def resumo_financeiro(conta) -> dict:
    """
    Monta os cards do topo do dashboard: saldo, total investido, entradas do
    mês, gastos do mês, fatura atual — com comparativo percentual em relação
    ao mês anterior (quando existir dado).
    """
    hoje = date.today()
    inicio_atual, fim_atual = _inicio_fim_mes(hoje)
    inicio_anterior, fim_anterior = _inicio_fim_mes(_mes_anterior(hoje))

    entradas_mes, gastos_mes = _somar_entradas_saidas(conta.id, inicio_atual, fim_atual)
    entradas_mes_ant, gastos_mes_ant = _somar_entradas_saidas(conta.id, inicio_anterior, fim_anterior)

    return {
        "saldo_centavos": conta.saldo_centavos,
        "saldo_reais": conta.saldo_reais,
        "investido_centavos": conta.investimentos_centavos,
        "investido_reais": conta.investimentos_reais,
        "fatura_centavos": conta.fatura_cartao_centavos,
        "fatura_reais": conta.fatura_cartao_reais,
        "entradas_mes_centavos": entradas_mes,
        "entradas_mes_reais": _formatar_reais_centavos(entradas_mes),
        "gastos_mes_centavos": gastos_mes,
        "gastos_mes_reais": _formatar_reais_centavos(gastos_mes),
        "variacao_entradas": _variacao_percentual(entradas_mes, entradas_mes_ant),
        "variacao_gastos": _variacao_percentual(gastos_mes, gastos_mes_ant),
    }


def grafico_entradas_saidas(conta, meses: int = 6) -> list:
    """
    Série mensal (últimos `meses` meses, incluindo o atual) de entradas x
    saídas reais, agregada no banco por mês.
    """
    hoje = date.today()

    # Ponto de partida: primeiro dia do mês há (meses - 1) meses atrás.
    ano = hoje.year
    mes = hoje.month - (meses - 1)
    while mes <= 0:
        mes += 12
        ano -= 1
    inicio_intervalo = date(ano, mes, 1)
    inicio_dt = datetime.combine(inicio_intervalo, time.min)

    linhas = db.session.query(
        func.strftime("%Y-%m", Transacao.criado_em).label("ano_mes"),
        func.coalesce(func.sum(func.max(Transacao.valor_centavos, 0)), 0).label("entradas"),
        func.coalesce(func.sum(func.abs(func.min(Transacao.valor_centavos, 0))), 0).label("saidas"),
    ).filter(
        Transacao.conta_id == conta.id,
        Transacao.criado_em >= inicio_dt,
    ).group_by("ano_mes").all()

    por_mes = {linha.ano_mes: (int(linha.entradas or 0), int(linha.saidas or 0)) for linha in linhas}

    serie = []
    ano_cursor, mes_cursor = ano, mes
    for _ in range(meses):
        chave = f"{ano_cursor:04d}-{mes_cursor:02d}"
        entradas, saidas = por_mes.get(chave, (0, 0))
        serie.append({
            "mes": f"{MESES_ABREV[mes_cursor - 1]}/{str(ano_cursor)[2:]}",
            "entradas": round(entradas / 100, 2),
            "saidas": round(saidas / 100, 2),
        })
        mes_cursor += 1
        if mes_cursor > 12:
            mes_cursor = 1
            ano_cursor += 1

    return serie


def resumo_categorias_mes(conta, referencia: date = None) -> list:
    """
    "Para onde está indo seu dinheiro?" — soma os gastos (saídas) do mês por
    categoria, com percentual sobre o total gasto no mês.
    """
    referencia = referencia or date.today()
    inicio, fim = _inicio_fim_mes(referencia)
    inicio_dt = datetime.combine(inicio, time.min)
    fim_dt = datetime.combine(fim, time.max)

    linhas = db.session.query(
        func.coalesce(Transacao.categoria, CATEGORIA_PADRAO).label("categoria"),
        func.sum(func.abs(Transacao.valor_centavos)).label("total"),
    ).filter(
        Transacao.conta_id == conta.id,
        Transacao.criado_em >= inicio_dt,
        Transacao.criado_em <= fim_dt,
        Transacao.valor_centavos < 0,
    ).group_by("categoria").order_by(func.sum(func.abs(Transacao.valor_centavos)).desc()).all()

    total_geral = sum(int(linha.total) for linha in linhas) or 0

    resultado = []
    for linha in linhas:
        valor = int(linha.total)
        percentual = round((valor / total_geral) * 100, 1) if total_geral else 0.0
        resultado.append({
            "categoria": linha.categoria or CATEGORIA_PADRAO,
            "valor_centavos": valor,
            "valor_reais": _formatar_reais_centavos(valor),
            "percentual": percentual,
        })

    return resultado


def _formatar_reais_centavos(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


# ---------------------------------------------------------------------------
# Extrato inteligente — filtros
# ---------------------------------------------------------------------------

def resolver_periodo(periodo: str, data_inicio_str: str = None, data_fim_str: str = None):
    """
    Traduz um filtro rápido (hoje/7dias/30dias/mes_atual/mes_anterior/
    personalizado/todos) em (inicio, fim) como datetimes cobrindo o dia
    inteiro. Retorna (None, None) para "todos" ou filtro inválido/ausente.
    """
    hoje = date.today()

    if periodo == "hoje":
        inicio, fim = hoje, hoje
    elif periodo == "7dias":
        inicio, fim = hoje - timedelta(days=6), hoje
    elif periodo == "30dias":
        inicio, fim = hoje - timedelta(days=29), hoje
    elif periodo == "mes_atual":
        inicio, fim = _inicio_fim_mes(hoje)
    elif periodo == "mes_anterior":
        inicio, fim = _inicio_fim_mes(_mes_anterior(hoje))
    elif periodo == "personalizado" and data_inicio_str and data_fim_str:
        try:
            inicio = datetime.strptime(data_inicio_str, "%Y-%m-%d").date()
            fim = datetime.strptime(data_fim_str, "%Y-%m-%d").date()
        except ValueError:
            return None, None
    else:
        return None, None

    if inicio > fim:
        inicio, fim = fim, inicio

    return datetime.combine(inicio, time.min), datetime.combine(fim, time.max)


def montar_query_extrato(conta, *, texto: str = "", periodo: str = "", data_inicio: str = "",
                          data_fim: str = "", categoria: str = "", tipo_operacao: str = "",
                          direcao: str = ""):
    """
    Monta a query filtrada do extrato de UMA conta específica (sempre a
    conta do usuário autenticado — o isolamento por usuário é garantido
    porque o chamador sempre passa `current_user.contas`, nunca um id livre).
    """
    query = Transacao.query.filter(Transacao.conta_id == conta.id)

    texto = (texto or "").strip()
    if texto:
        padrao = f"%{texto}%"
        query = query.filter(or_(Transacao.nome.ilike(padrao), Transacao.tipo.ilike(padrao)))

    inicio_dt, fim_dt = resolver_periodo(periodo, data_inicio, data_fim)
    if inicio_dt and fim_dt:
        query = query.filter(and_(Transacao.criado_em >= inicio_dt, Transacao.criado_em <= fim_dt))

    categoria = (categoria or "").strip()
    if categoria and categoria != "todas":
        query = query.filter(Transacao.categoria == categoria)

    tipo_operacao = (tipo_operacao or "").strip()
    if tipo_operacao and tipo_operacao != "todos":
        query = query.filter(Transacao.tipo == tipo_operacao)

    if direcao == "entrada":
        query = query.filter(Transacao.valor_centavos >= 0)
    elif direcao == "saida":
        query = query.filter(Transacao.valor_centavos < 0)

    return query.order_by(Transacao.criado_em.desc())


def tipos_operacao_disponiveis(conta) -> list:
    """Lista distinta de valores de `tipo` já usados nas transações da conta, para o filtro."""
    linhas = db.session.query(Transacao.tipo).filter(
        Transacao.conta_id == conta.id
    ).distinct().order_by(Transacao.tipo.asc()).all()
    return [linha[0] for linha in linhas]


def calcular_saudacao() -> str:
    hora = datetime.now().hour
    if hora < 12:
        return "Bom dia"
    elif hora < 18:
        return "Boa tarde"
    return "Boa noite"


def obter_extrato_paginado(conta, pagina: int = 1, por_pagina: int = 15):
    """Evita carregar todas as transacoes de uma vez."""
    return conta.transacoes.paginate(page=pagina, per_page=por_pagina, error_out=False)


def realizar_transferencia_pix(usuario_origem, email_destino: str, valor_centavos: int):
    """
    Move saldo da conta do usuario_origem para a conta do usuario dono do email_destino.
    Lança PixError com mensagem amigável em qualquer caso inválido.
    A operação inteira (débito + crédito + 2 transações) é atômica: ou tudo
    commita, ou tudo é desfeito via rollback.
    """
    if valor_centavos <= 0:
        raise PixError("O valor precisa ser maior que zero.")

    email_destino = email_destino.lower().strip()

    if email_destino == usuario_origem.email:
        raise PixError("Você não pode fazer um Pix para si mesmo.")

    usuario_destino = Usuario.query.filter_by(email=email_destino).first()
    if usuario_destino is None:
        raise PixError("Não encontramos nenhuma conta com esse email.")

    conta_origem = usuario_origem.contas.first()
    conta_destino = usuario_destino.contas.first()

    if conta_origem is None or conta_destino is None:
        raise PixError("Conta de origem ou destino não encontrada.")

    if conta_origem.saldo_centavos < valor_centavos:
        raise PixError("Saldo insuficiente para essa transferência.")

    try:
        conta_origem.saldo_centavos -= valor_centavos
        conta_destino.saldo_centavos += valor_centavos

        transacao_saida = Transacao(
            conta_id=conta_origem.id,
            nome=f"Pix para {usuario_destino.nome}",
            tipo="Pix enviado",
            categoria=CATEGORIA_PADRAO,
            valor_centavos=-valor_centavos,
        )
        db.session.add(transacao_saida)
        db.session.add(Transacao(
            conta_id=conta_destino.id,
            nome=f"Pix de {usuario_origem.nome}",
            tipo="Pix recebido",
            categoria=CATEGORIA_PADRAO,
            valor_centavos=valor_centavos,
        ))

        # FASE 2: notificações reais para quem envia e quem recebe
        from ..banking.services import notificar_pix_enviado, notificar_pix_recebido
        notificar_pix_enviado(usuario_origem, valor_centavos)
        notificar_pix_recebido(usuario_destino, valor_centavos)

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise PixError("Não foi possível concluir a transferência. Tente novamente.")

    return transacao_saida