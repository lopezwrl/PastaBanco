"""
Geração do PDF de extrato exportado pelo usuário.
Mantido isolado do restante do dashboard para não acoplar a lib de PDF
(reportlab) ao resto da aplicação.
"""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_RIGHT

AZUL = colors.HexColor("#2F5FE0")
TINTA = colors.HexColor("#10131F")
CINZA = colors.HexColor("#5B6373")
LINHA = colors.HexColor("#E4E7EF")
VERDE = colors.HexColor("#157A4F")

FILTRO_PERIODO_LABEL = {
    "hoje": "Hoje",
    "7dias": "Últimos 7 dias",
    "30dias": "Últimos 30 dias",
    "mes_atual": "Este mês",
    "mes_anterior": "Mês anterior",
    "personalizado": "Período personalizado",
    "": "Todo o período",
    "todos": "Todo o período",
}


def _descricao_filtros(filtros: dict) -> str:
    partes = []
    periodo = filtros.get("periodo") or ""
    if periodo == "personalizado" and filtros.get("data_inicio") and filtros.get("data_fim"):
        partes.append(f"Período: {filtros['data_inicio']} a {filtros['data_fim']}")
    else:
        partes.append(f"Período: {FILTRO_PERIODO_LABEL.get(periodo, 'Todo o período')}")

    if filtros.get("categoria") and filtros["categoria"] not in ("", "todas"):
        partes.append(f"Categoria: {filtros['categoria']}")
    if filtros.get("tipo_operacao") and filtros["tipo_operacao"] not in ("", "todos"):
        partes.append(f"Tipo: {filtros['tipo_operacao']}")
    if filtros.get("direcao") == "entrada":
        partes.append("Somente entradas")
    elif filtros.get("direcao") == "saida":
        partes.append("Somente saídas")
    if filtros.get("texto"):
        partes.append(f'Busca: "{filtros["texto"]}"')

    return "  •  ".join(partes)


def gerar_pdf_extrato(*, usuario, conta, transacoes: list, filtros: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=18 * mm, bottomMargin=16 * mm,
        leftMargin=16 * mm, rightMargin=16 * mm,
        title="Extrato — BN Bank",
    )

    estilos = getSampleStyleSheet()
    titulo = ParagraphStyle("Titulo", parent=estilos["Heading1"], textColor=TINTA,
                             fontSize=18, spaceAfter=2)
    subtitulo = ParagraphStyle("Subtitulo", parent=estilos["Normal"], textColor=CINZA,
                                fontSize=9.5, spaceAfter=10)
    rotulo = ParagraphStyle("Rotulo", parent=estilos["Normal"], textColor=CINZA, fontSize=8.5)
    valor_resumo = ParagraphStyle("ValorResumo", parent=estilos["Normal"], textColor=TINTA,
                                   fontSize=13, leading=16)
    filtros_style = ParagraphStyle("Filtros", parent=estilos["Normal"], textColor=CINZA,
                                    fontSize=8.5, spaceAfter=14)

    elementos = []

    elementos.append(Paragraph("BN Bank — Extrato de conta", titulo))
    agora = datetime.now().strftime("%d/%m/%Y às %H:%M")
    elementos.append(Paragraph(
        f"{usuario.nome} · {usuario.email} &nbsp;|&nbsp; Gerado em {agora}",
        subtitulo,
    ))

    total_entradas = sum(t.valor_centavos for t in transacoes if t.valor_centavos >= 0)
    total_saidas = sum(-t.valor_centavos for t in transacoes if t.valor_centavos < 0)
    saldo_periodo = total_entradas - total_saidas

    def fmt(centavos):
        sinal = "-" if centavos < 0 else ""
        v = abs(centavos) / 100
        texto = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{sinal}R$ {texto}"

    resumo_tabela = Table(
        [[
            Paragraph("SALDO ATUAL DA CONTA", rotulo),
            Paragraph("ENTRADAS NO PERÍODO", rotulo),
            Paragraph("SAÍDAS NO PERÍODO", rotulo),
            Paragraph("RESULTADO DO PERÍODO", rotulo),
        ], [
            Paragraph(conta.saldo_reais, valor_resumo),
            Paragraph(fmt(total_entradas), valor_resumo),
            Paragraph(fmt(-total_saidas), valor_resumo),
            Paragraph(fmt(saldo_periodo), valor_resumo),
        ]],
        colWidths=[45 * mm] * 4,
    )
    resumo_tabela.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7F8FB")),
        ("BOX", (0, 0), (-1, -1), 0.5, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    elementos.append(resumo_tabela)
    elementos.append(Spacer(1, 10))
    elementos.append(Paragraph(_descricao_filtros(filtros), filtros_style))

    cabecalho = ["Data", "Hora", "Descrição", "Categoria", "Direção", "Valor"]
    linhas = [cabecalho]
    for t in transacoes:
        linhas.append([
            t.criado_em.strftime("%d/%m/%Y"),
            t.criado_em.strftime("%H:%M"),
            t.nome,
            t.categoria or "Outros",
            "Entrada" if t.is_entrada else "Saída",
            t.valor_reais,
        ])

    if len(linhas) == 1:
        linhas.append(["—", "—", "Nenhuma transação encontrada para os filtros aplicados.", "—", "—", "—"])

    tabela = Table(
        linhas,
        colWidths=[20 * mm, 14 * mm, 55 * mm, 30 * mm, 22 * mm, 29 * mm],
        repeatRows=1,
    )

    estilo_tabela = [
        ("BACKGROUND", (0, 0), (-1, 0), TINTA),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (-2, 0), (-2, -1), "CENTER"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, TINTA),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINHA),
        ("TOPPADDING", (0, 1), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FBFBFD")]),
    ]
    for i, t in enumerate(transacoes, start=1):
        cor = VERDE if t.is_entrada else TINTA
        estilo_tabela.append(("TEXTCOLOR", (-1, i), (-1, i), cor))

    tabela.setStyle(TableStyle(estilo_tabela))
    elementos.append(tabela)

    elementos.append(Spacer(1, 14))
    rodape = ParagraphStyle("Rodape", parent=estilos["Normal"], textColor=CINZA, fontSize=7.5)
    elementos.append(Paragraph(
        f"{len(transacoes)} transação(ões) neste extrato. Documento gerado automaticamente pelo BN Bank "
        "e não substitui o extrato oficial disponível em caso de disputa.",
        rodape,
    ))

    doc.build(elementos)
    return buffer.getvalue()
