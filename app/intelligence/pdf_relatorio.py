"""
Relatório financeiro em PDF — reúne resumo do mês, gastos por categoria,
metas, investimentos e insights. Segue a mesma linha visual dos outros
PDFs do sistema (pdf_extrato.py / pdf_comprovante.py).
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.graphics.shapes import Drawing, Rect, String

TINTA = colors.HexColor("#10131F")
CINZA = colors.HexColor("#5B6373")
LINHA = colors.HexColor("#E4E7EF")
AZUL = colors.HexColor("#2F5FE0")
VERDE = colors.HexColor("#157A4F")
VERMELHO = colors.HexColor("#C23838")
TRILHO = colors.HexColor("#EEF1F8")


def _barra_percentual(percentual: float, largura: int = 330, altura: int = 10) -> Drawing:
    desenho = Drawing(largura, altura)
    desenho.add(Rect(0, 0, largura, altura, fillColor=TRILHO, strokeColor=None, rx=altura / 2, ry=altura / 2))
    preenchido = max(min(largura * (percentual / 100), largura), 0)
    if preenchido > 0:
        desenho.add(Rect(0, 0, preenchido, altura, fillColor=AZUL, strokeColor=None, rx=altura / 2, ry=altura / 2))
    return desenho


def gerar_pdf_relatorio(*, usuario_nome: str, mes_label: str, resumo_mes: dict,
                         metas: list, investimentos_resumo: dict, insights: list) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=18 * mm, bottomMargin=16 * mm, leftMargin=18 * mm, rightMargin=18 * mm,
        title=f"Relatório financeiro — {mes_label}",
    )

    estilos = getSampleStyleSheet()
    titulo = ParagraphStyle("Titulo", parent=estilos["Heading1"], textColor=TINTA, fontSize=18, spaceAfter=2)
    subtitulo = ParagraphStyle("Subtitulo", parent=estilos["Normal"], textColor=CINZA, fontSize=9.5, spaceAfter=18)
    h2 = ParagraphStyle("H2", parent=estilos["Heading2"], textColor=TINTA, fontSize=13, spaceBefore=18, spaceAfter=8)
    corpo = ParagraphStyle("Corpo", parent=estilos["Normal"], textColor=TINTA, fontSize=10, leading=15)
    corpo_cinza = ParagraphStyle("CorpoCinza", parent=estilos["Normal"], textColor=CINZA, fontSize=9.5, leading=14)
    rodape = ParagraphStyle("Rodape", parent=estilos["Normal"], textColor=CINZA, fontSize=8, alignment=1)

    elementos = []
    elementos.append(Paragraph("BN Bank — Relatório financeiro", titulo))
    elementos.append(Paragraph(f"{usuario_nome} · Referente a {mes_label}", subtitulo))

    # ---- resumo do mês ----
    elementos.append(Paragraph("Resumo do mês", h2))
    linhas_resumo = [
        ["Entradas", resumo_mes["entradas_reais"]],
        ["Saídas", resumo_mes["gastos_reais"]],
        ["Economia", ("−" if resumo_mes["economia_negativa"] else "") + resumo_mes["economia_reais"]],
        ["Maior categoria de gasto", resumo_mes["maior_categoria"]["categoria"] if resumo_mes["maior_categoria"] else "—"],
        ["Total investido", resumo_mes["total_investido_reais"]],
    ]
    tabela_resumo = Table(
        [[Paragraph(f"<b>{a}</b>", corpo_cinza), Paragraph(str(b), corpo)] for a, b in linhas_resumo],
        colWidths=[220, 240],
    )
    tabela_resumo.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -2), 0.6, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elementos.append(tabela_resumo)

    # ---- gastos por categoria ----
    if resumo_mes["categorias"]:
        elementos.append(Paragraph("Gastos por categoria", h2))
        for cat in resumo_mes["categorias"]:
            linha = Table(
                [[Paragraph(f"{cat['categoria']}", corpo), Paragraph(f"{cat['valor_reais']} ({cat['percentual']}%)", corpo_cinza)]],
                colWidths=[240, 220],
            )
            linha.setStyle(TableStyle([("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            elementos.append(linha)
            elementos.append(_barra_percentual(cat["percentual"]))
            elementos.append(Spacer(1, 8))

    # ---- metas ----
    elementos.append(Paragraph("Metas financeiras", h2))
    if metas:
        for meta in metas:
            linha = Table(
                [[Paragraph(f"{meta.nome}", corpo),
                  Paragraph(f"{meta.valor_atual_reais} / {meta.valor_objetivo_reais} ({meta.progresso_percentual:.0f}%)", corpo_cinza)]],
                colWidths=[240, 220],
            )
            linha.setStyle(TableStyle([("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            elementos.append(linha)
            elementos.append(_barra_percentual(meta.progresso_percentual))
            elementos.append(Spacer(1, 8))
    else:
        elementos.append(Paragraph("Nenhuma meta cadastrada.", corpo_cinza))

    # ---- investimentos ----
    elementos.append(Paragraph("Investimentos (simulação)", h2))
    if investimentos_resumo["quantidade"] > 0:
        linhas_inv = [
            ["Total aplicado", investimentos_resumo["total_aplicado_reais"]],
            ["Valor atual", investimentos_resumo["total_atual_reais"]],
            ["Rendimento", investimentos_resumo["rendimento_reais"]],
            ["Rentabilidade", f"{investimentos_resumo['rentabilidade_percentual']}%"
                if investimentos_resumo["rentabilidade_percentual"] is not None else "Dados insuficientes para calcular."],
        ]
        tabela_inv = Table(
            [[Paragraph(f"<b>{a}</b>", corpo_cinza), Paragraph(str(b), corpo)] for a, b in linhas_inv],
            colWidths=[220, 240],
        )
        tabela_inv.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -2), 0.6, LINHA),
            ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        elementos.append(tabela_inv)
    else:
        elementos.append(Paragraph("Nenhum investimento cadastrado.", corpo_cinza))

    # ---- insights ----
    elementos.append(Paragraph("Insights financeiros", h2))
    if insights:
        for item in insights:
            elementos.append(Paragraph(f"• {item['texto']}", corpo))
            elementos.append(Spacer(1, 4))
    else:
        elementos.append(Paragraph("Sem observações relevantes neste período.", corpo_cinza))

    elementos.append(Spacer(1, 24))
    elementos.append(Paragraph(
        "Relatório gerado automaticamente com os dados reais desta conta. Os valores de investimentos são "
        "simulados. Este documento não constitui aconselhamento financeiro profissional.",
        rodape,
    ))

    doc.build(elementos)
    return buffer.getvalue()
