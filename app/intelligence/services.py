from calendar import monthrange
from datetime import datetime, date, time, timedelta

from sqlalchemy import func

from ..extensions import db
from ..models import (
    MetaFinanceira, ContribuicaoMeta, CATEGORIAS_META,
    META_ATIVA, META_CONCLUIDA, META_CANCELADA, TIPO_CONTRIBUICAO, TIPO_RETIRADA,
    Investimento, TIPOS_INVESTIMENTO,
    Transacao,
)
from ..models.transacao import CATEGORIA_PADRAO
from ..dashboard.services import (
    _inicio_fim_mes, _mes_anterior, _somar_entradas_saidas, _variacao_percentual,
    resumo_categorias_mes, MESES_ABREV,
)


class RegraNegocioError(Exception):
    """Erro de validação de uma operação da FASE 3 (mensagem amigável)."""


def _fmt(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


# ---------------------------------------------------------------------------
# 1/2/3 — Metas financeiras, contribuições e histórico
# ---------------------------------------------------------------------------

def listar_metas(conta, apenas_ativas: bool = False) -> list:
    query = MetaFinanceira.query.filter_by(conta_id=conta.id)
    if apenas_ativas:
        query = query.filter_by(status=META_ATIVA)
    return query.order_by(MetaFinanceira.criado_em.desc()).all()


def _meta_da_conta_ou_falha(conta, meta_id: int) -> MetaFinanceira:
    meta = MetaFinanceira.query.filter_by(id=meta_id, conta_id=conta.id).first()
    if meta is None:
        raise RegraNegocioError("Meta não encontrada.")
    return meta


def obter_meta(conta, meta_id: int) -> MetaFinanceira:
    return _meta_da_conta_ou_falha(conta, meta_id)


def criar_meta(conta, *, nome, categoria, valor_objetivo_centavos, valor_inicial_centavos=0,
                prazo=None, descricao=None) -> MetaFinanceira:
    if valor_objetivo_centavos <= 0:
        raise RegraNegocioError("O valor objetivo precisa ser maior que zero.")
    if categoria not in CATEGORIAS_META:
        categoria = "Outros"

    meta = MetaFinanceira(
        conta_id=conta.id, nome=nome.strip(), categoria=categoria,
        valor_objetivo_centavos=valor_objetivo_centavos,
        valor_atual_centavos=max(valor_inicial_centavos or 0, 0),
        prazo=prazo, descricao=(descricao or "").strip() or None,
    )
    db.session.add(meta)
    db.session.flush()

    if meta.valor_atual_centavos > 0:
        db.session.add(ContribuicaoMeta(
            meta_id=meta.id, valor_centavos=meta.valor_atual_centavos,
            tipo=TIPO_CONTRIBUICAO, observacao="Valor inicial da meta", data=date.today(),
        ))

    _atualizar_status_meta(meta)
    db.session.commit()
    return meta


def _atualizar_status_meta(meta: MetaFinanceira):
    if meta.status == META_ATIVA and meta.valor_atual_centavos >= meta.valor_objetivo_centavos:
        meta.status = META_CONCLUIDA


def contribuir_meta(conta, meta_id: int, valor_centavos: int, data_operacao: date, observacao: str = None):
    meta = _meta_da_conta_ou_falha(conta, meta_id)
    if meta.status != META_ATIVA:
        raise RegraNegocioError("Só é possível contribuir para uma meta ativa.")
    if valor_centavos <= 0:
        raise RegraNegocioError("O valor precisa ser maior que zero.")

    meta.valor_atual_centavos += valor_centavos
    db.session.add(ContribuicaoMeta(
        meta_id=meta.id, valor_centavos=valor_centavos, tipo=TIPO_CONTRIBUICAO,
        observacao=(observacao or "").strip() or None, data=data_operacao,
    ))
    _atualizar_status_meta(meta)
    db.session.commit()
    return meta


def retirar_da_meta(conta, meta_id: int, valor_centavos: int, data_operacao: date, observacao: str = None):
    meta = _meta_da_conta_ou_falha(conta, meta_id)
    if meta.status != META_ATIVA:
        raise RegraNegocioError("Só é possível ajustar uma meta ativa.")
    if valor_centavos <= 0:
        raise RegraNegocioError("O valor precisa ser maior que zero.")
    if valor_centavos > meta.valor_atual_centavos:
        raise RegraNegocioError("Você não pode retirar mais do que já foi acumulado nesta meta.")

    meta.valor_atual_centavos -= valor_centavos
    db.session.add(ContribuicaoMeta(
        meta_id=meta.id, valor_centavos=-valor_centavos, tipo=TIPO_RETIRADA,
        observacao=(observacao or "").strip() or None, data=data_operacao,
    ))
    db.session.commit()
    return meta


def cancelar_meta(conta, meta_id: int):
    meta = _meta_da_conta_ou_falha(conta, meta_id)
    meta.status = META_CANCELADA
    db.session.commit()
    return meta


def historico_meta(meta: MetaFinanceira) -> list:
    return meta.contribuicoes.order_by(ContribuicaoMeta.data.desc(), ContribuicaoMeta.criado_em.desc()).all()


def metas_resumo_dashboard(conta, limite: int = 2) -> list:
    """As metas mais recentes, para a seção "Suas metas" do dashboard."""
    return (
        MetaFinanceira.query.filter_by(conta_id=conta.id, status=META_ATIVA)
        .order_by(MetaFinanceira.criado_em.desc()).limit(limite).all()
    )


# ---------------------------------------------------------------------------
# 6/7/8/9/10 — Investimentos
# ---------------------------------------------------------------------------

def _sincronizar_total_investido(conta):
    """
    Mantém `conta.investimentos_centavos` (já usado pelo card 'Investido' da
    FASE 1) igual à soma real dos investimentos cadastrados — única fonte
    de verdade, sem dado inventado.
    """
    total = db.session.query(func.coalesce(func.sum(Investimento.valor_atual_centavos), 0)) \
        .filter(Investimento.conta_id == conta.id).scalar()
    conta.investimentos_centavos = int(total or 0)


def listar_investimentos(conta) -> list:
    return Investimento.query.filter_by(conta_id=conta.id).order_by(Investimento.data_aplicacao.desc()).all()


def criar_investimento(conta, *, nome, tipo, valor_aplicado_centavos, valor_atual_centavos,
                        data_aplicacao, instituicao=None, observacao=None) -> Investimento:
    if valor_aplicado_centavos <= 0:
        raise RegraNegocioError("O valor aplicado precisa ser maior que zero.")
    if valor_atual_centavos < 0:
        raise RegraNegocioError("O valor atual não pode ser negativo.")
    if tipo not in TIPOS_INVESTIMENTO:
        tipo = "Outros"

    investimento = Investimento(
        conta_id=conta.id, nome=nome.strip(), tipo=tipo,
        valor_aplicado_centavos=valor_aplicado_centavos, valor_atual_centavos=valor_atual_centavos,
        data_aplicacao=data_aplicacao, instituicao=(instituicao or "").strip() or None,
        observacao=(observacao or "").strip() or None,
    )
    db.session.add(investimento)
    db.session.flush()
    _sincronizar_total_investido(conta)
    db.session.commit()
    return investimento


def remover_investimento(conta, investimento_id: int):
    investimento = Investimento.query.filter_by(id=investimento_id, conta_id=conta.id).first()
    if investimento is None:
        raise RegraNegocioError("Investimento não encontrado.")
    db.session.delete(investimento)
    db.session.flush()
    _sincronizar_total_investido(conta)
    db.session.commit()


def resumo_investimentos(conta) -> dict:
    investimentos = listar_investimentos(conta)

    total_aplicado = sum(i.valor_aplicado_centavos for i in investimentos)
    total_atual = sum(i.valor_atual_centavos for i in investimentos)
    rendimento = total_atual - total_aplicado
    rentabilidade = round((rendimento / total_aplicado) * 100, 2) if total_aplicado > 0 else None

    por_tipo = {}
    for i in investimentos:
        por_tipo.setdefault(i.tipo, 0)
        por_tipo[i.tipo] += i.valor_atual_centavos

    distribuicao = []
    for tipo, valor in sorted(por_tipo.items(), key=lambda x: x[1], reverse=True):
        percentual = round((valor / total_atual) * 100, 1) if total_atual > 0 else 0.0
        distribuicao.append({"tipo": tipo, "valor_centavos": valor, "valor_reais": _fmt(valor), "percentual": percentual})

    return {
        "quantidade": len(investimentos),
        "total_aplicado_centavos": total_aplicado,
        "total_aplicado_reais": _fmt(total_aplicado),
        "total_atual_centavos": total_atual,
        "total_atual_reais": _fmt(total_atual),
        "rendimento_centavos": rendimento,
        "rendimento_reais": _fmt(abs(rendimento)),
        "rentabilidade_percentual": rentabilidade,
        "distribuicao": distribuicao,
        "investimentos": investimentos,
    }


def evolucao_patrimonio_investido(conta, meses: int = 6) -> list:
    """
    Evolução mensal do patrimônio INVESTIDO (soma acumulada do valor
    aplicado nos investimentos cadastrados até o fim de cada mês) — 100%
    derivado dos investimentos reais que o usuário cadastrou, nunca
    inventado. Meses sem nenhum investimento cadastrado ainda aparecem
    com R$ 0,00.
    """
    hoje = date.today()
    ano, mes = hoje.year, hoje.month - (meses - 1)
    while mes <= 0:
        mes += 12
        ano -= 1

    investimentos = Investimento.query.filter_by(conta_id=conta.id).order_by(Investimento.data_aplicacao.asc()).all()

    serie = []
    for _ in range(meses):
        ultimo_dia = date(ano, mes, monthrange(ano, mes)[1])
        acumulado = sum(i.valor_aplicado_centavos for i in investimentos if i.data_aplicacao <= ultimo_dia)
        serie.append({
            "mes": f"{MESES_ABREV[mes - 1]}/{str(ano)[2:]}",
            "valor_centavos": acumulado,
            "valor": round(acumulado / 100, 2),
        })
        mes += 1
        if mes > 12:
            mes = 1
            ano += 1

    return serie


# ---------------------------------------------------------------------------
# 14/15 — Insights e alertas financeiros (calculados sob demanda, não persistidos)
# ---------------------------------------------------------------------------

def gerar_insights(conta) -> list:
    """
    Observações e alertas derivados apenas dos dados reais da conta. Cada
    item tem um `tipo` (insight comum ou alerta) e nunca afirma uma
    garantia — só descreve o que já aconteceu ou uma projeção simples.
    """
    hoje = date.today()
    inicio_atual, fim_atual = _inicio_fim_mes(hoje)
    inicio_anterior, fim_anterior = _inicio_fim_mes(_mes_anterior(hoje))

    entradas_mes, gastos_mes = _somar_entradas_saidas(conta.id, inicio_atual, fim_atual)
    entradas_ant, gastos_ant = _somar_entradas_saidas(conta.id, inicio_anterior, fim_anterior)

    insights = []

    # Economia do mês vs mês anterior
    economia_atual = entradas_mes - gastos_mes
    economia_anterior = entradas_ant - gastos_ant
    if entradas_ant or gastos_ant:
        diferenca = economia_atual - economia_anterior
        if diferenca > 0:
            insights.append({
                "tipo": "insight", "icone": "fa-piggy-bank",
                "texto": f"Você economizou {_fmt(diferenca)} a mais do que no mês passado.",
            })
        elif diferenca < 0:
            insights.append({
                "tipo": "alerta", "icone": "fa-triangle-exclamation",
                "texto": f"Sua economia caiu {_fmt(abs(diferenca))} em relação ao mês passado.",
            })

    # Gastos por categoria: maior variação vs média dos últimos 3 meses
    categorias_atual = {c["categoria"]: c["valor_centavos"] for c in resumo_categorias_mes(conta, hoje)}
    if categorias_atual:
        maior_categoria = max(categorias_atual, key=categorias_atual.get)
        valor_maior = categorias_atual[maior_categoria]

        # média dos 2 meses anteriores na mesma categoria, para dar contexto de variação
        somas_anteriores = []
        for deslocamento in (1, 2):
            ref = hoje.replace(day=1)
            for _ in range(deslocamento):
                ref = (ref - timedelta(days=1)).replace(day=1)
            valores = {c["categoria"]: c["valor_centavos"] for c in resumo_categorias_mes(conta, ref)}
            if maior_categoria in valores:
                somas_anteriores.append(valores[maior_categoria])

        if somas_anteriores:
            media_anterior = sum(somas_anteriores) / len(somas_anteriores)
            if media_anterior > 0:
                variacao = round(((valor_maior - media_anterior) / media_anterior) * 100)
                if variacao >= 15:
                    insights.append({
                        "tipo": "alerta", "icone": "fa-chart-line",
                        "texto": f"Seus gastos com {maior_categoria.lower()} aumentaram {variacao}% este mês.",
                    })

    # Gastos do mês acima da média dos últimos 3 meses (alerta geral)
    medias = []
    for deslocamento in (1, 2, 3):
        ref = hoje.replace(day=1)
        for _ in range(deslocamento):
            ref = (ref - timedelta(days=1)).replace(day=1)
        ini, fim = _inicio_fim_mes(ref)
        _, gasto_ref = _somar_entradas_saidas(conta.id, ini, fim)
        if gasto_ref:
            medias.append(gasto_ref)
    if medias and gastos_mes:
        media_gastos = sum(medias) / len(medias)
        if media_gastos > 0:
            variacao_geral = round(((gastos_mes - media_gastos) / media_gastos) * 100)
            if variacao_geral >= 20:
                insights.append({
                    "tipo": "alerta", "icone": "fa-triangle-exclamation",
                    "texto": f"Seus gastos este mês estão {variacao_geral}% acima da sua média.",
                })

    # Metas
    for meta in listar_metas(conta, apenas_ativas=True):
        if meta.progresso_percentual >= 90:
            insights.append({
                "tipo": "meta", "icone": "fa-bullseye",
                "texto": f"Você está muito próximo de atingir a meta \"{meta.nome}\" ({meta.progresso_percentual:.0f}%).",
            })
        elif meta.progresso_percentual >= 50:
            insights.append({
                "tipo": "meta", "icone": "fa-bullseye",
                "texto": f"Sua meta \"{meta.nome}\" já está {meta.progresso_percentual:.0f}% concluída.",
            })

    return insights[:6]


# ---------------------------------------------------------------------------
# 17 — Resumo do mês
# ---------------------------------------------------------------------------

def resumo_do_mes(conta, referencia: date = None) -> dict:
    referencia = referencia or date.today()
    inicio_atual, fim_atual = _inicio_fim_mes(referencia)
    inicio_anterior, fim_anterior = _inicio_fim_mes(_mes_anterior(referencia))

    entradas, gastos = _somar_entradas_saidas(conta.id, inicio_atual, fim_atual)
    entradas_ant, gastos_ant = _somar_entradas_saidas(conta.id, inicio_anterior, fim_anterior)
    economia = entradas - gastos
    economia_ant = entradas_ant - gastos_ant

    categorias = resumo_categorias_mes(conta, referencia)
    maior_categoria = categorias[0] if categorias else None

    inicio_dt = datetime.combine(inicio_atual, time.min)
    fim_dt = datetime.combine(fim_atual, time.max)
    maior_gasto = (
        Transacao.query.filter(
            Transacao.conta_id == conta.id, Transacao.valor_centavos < 0,
            Transacao.criado_em >= inicio_dt, Transacao.criado_em <= fim_dt,
        ).order_by(Transacao.valor_centavos.asc()).first()
    )

    metas_ativas = listar_metas(conta, apenas_ativas=True)

    return {
        "mes_label": f"{MESES_ABREV[referencia.month - 1]} de {referencia.year}",
        "entradas_reais": _fmt(entradas),
        "gastos_reais": _fmt(gastos),
        "economia_centavos": economia,
        "economia_reais": _fmt(abs(economia)),
        "economia_negativa": economia < 0,
        "maior_categoria": maior_categoria,
        "maior_gasto": maior_gasto,
        "variacao_economia": _variacao_percentual(economia, economia_ant) if economia_ant else None,
        "total_investido_reais": conta.investimentos_reais,
        "metas_ativas": metas_ativas,
        "categorias": categorias,
    }


# ---------------------------------------------------------------------------
# 16 — Busca financeira estruturada
# ---------------------------------------------------------------------------

def interpretar_busca(texto: str) -> dict:
    """
    Interpreta uma busca em linguagem natural simples e a traduz em filtros
    estruturados que o extrato da FASE 1 já entende (sem IA). Base para uma
    interpretação mais avançada no futuro.
    """
    texto_original = (texto or "").strip()
    termo = texto_original.lower()
    filtros = {"texto": "", "categoria": "", "valor_min_centavos": None, "periodo": "", "direcao": ""}

    import re

    # "acima de R$ 500" / "maior que 500"
    match_valor = re.search(r"(?:acima de|maior que|mais de)\s*r?\$?\s*([\d.,]+)", termo)
    if match_valor:
        valor_str = match_valor.group(1).replace(".", "").replace(",", ".")
        try:
            filtros["valor_min_centavos"] = int(round(float(valor_str) * 100))
        except ValueError:
            pass
        termo = termo[:match_valor.start()] + termo[match_valor.end():]

    # "de <nome>" -> busca por nome do envolvido
    match_nome = re.search(r"\bde\s+([a-zà-ú]+(?:\s+[a-zà-ú]+)?)", termo)
    if match_nome:
        filtros["texto"] = match_nome.group(1).strip()
        termo = termo[:match_nome.start()] + termo[match_nome.end():]

    # categorias conhecidas
    from ..models import CATEGORIAS as CATEGORIAS_TRANSACAO
    for categoria in CATEGORIAS_TRANSACAO:
        if categoria.lower() in termo:
            filtros["categoria"] = categoria
            termo = termo.replace(categoria.lower(), "")
            break

    # meses
    meses_nomes = {
        "janeiro": "01", "fevereiro": "02", "março": "03", "marco": "03", "abril": "04",
        "maio": "05", "junho": "06", "julho": "07", "agosto": "08", "setembro": "09",
        "outubro": "10", "novembro": "11", "dezembro": "12",
    }
    for nome_mes, numero in meses_nomes.items():
        if nome_mes in termo:
            ano = date.today().year
            primeiro = date(ano, int(numero), 1)
            ultimo = date(ano, int(numero), monthrange(ano, int(numero))[1])
            filtros["periodo"] = "personalizado"
            filtros["data_inicio"] = primeiro.isoformat()
            filtros["data_fim"] = ultimo.isoformat()
            termo = termo.replace(nome_mes, "")
            break

    if "recebi" in termo or "recebido" in termo or "entrada" in termo:
        filtros["direcao"] = "entrada"
    elif "gastei" in termo or "gasto" in termo or "saída" in termo or "saida" in termo:
        filtros["direcao"] = "saida"

    if not filtros["texto"]:
        resto = termo.strip()
        for palavra_ignorada in ("compras", "de", "com", "em", "gastos", "gasto", "pix"):
            resto = re.sub(rf"\b{palavra_ignorada}\b", "", resto)
        resto = resto.strip()
        if resto:
            filtros["texto"] = resto

    return filtros
