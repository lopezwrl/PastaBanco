"""
Geração do PDF de comprovante de Pix — mesma linha visual do
`pdf_extrato.py` da FASE 1, isolado nesta função para não acoplar reportlab
ao resto do app.
"""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

AZUL = colors.HexColor("#2F5FE0")
TINTA = colors.HexColor("#10131F")
CINZA = colors.HexColor("#5B6373")
LINHA = colors.HexColor("#E4E7EF")
VERDE = colors.HexColor("#157A4F")


def gerar_pdf_comprovante(*, pagador_nome: str, pagador_email: str, recebedor_nome: str,
                           valor_reais: str, data_str: str, hora_str: str,
                           identificador: str, tipo_operacao: str = "Pix", status: str = "Concluído") -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=20 * mm, bottomMargin=18 * mm,
        leftMargin=18 * mm, rightMargin=18 * mm,
        title="Comprovante de Pix — BN Bank",
    )

    estilos = getSampleStyleSheet()
    titulo = ParagraphStyle("Titulo", parent=estilos["Heading1"], textColor=TINTA, fontSize=18, spaceAfter=2)
    subtitulo = ParagraphStyle("Subtitulo", parent=estilos["Normal"], textColor=CINZA, fontSize=9.5, spaceAfter=18)
    rotulo = ParagraphStyle("Rotulo", parent=estilos["Normal"], textColor=CINZA, fontSize=8.5)
    valor_grande = ParagraphStyle("ValorGrande", parent=estilos["Normal"], textColor=VERDE, fontSize=26,
                                   leading=30, spaceAfter=4)
    rodape = ParagraphStyle("Rodape", parent=estilos["Normal"], textColor=CINZA, fontSize=8, alignment=1)

    elementos = []
    elementos.append(Paragraph("BN Bank — Comprovante de transação", titulo))
    elementos.append(Paragraph("Documento gerado automaticamente pelo sistema BN Bank.", subtitulo))

    elementos.append(Paragraph("VALOR", rotulo))
    elementos.append(Paragraph(valor_reais, valor_grande))
    elementos.append(Paragraph(f"Status: {status}", ParagraphStyle(
        "Status", parent=estilos["Normal"], textColor=VERDE, fontSize=10.5, fontName="Helvetica-Bold",
        spaceAfter=16,
    )))

    linhas = [
        ["Tipo de operação", tipo_operacao],
        ["Pagador", pagador_nome],
        ["Email do pagador", pagador_email],
        ["Recebedor", recebedor_nome],
        ["Data", data_str],
        ["Horário", hora_str],
        ["ID da transação", identificador],
    ]

    tabela = Table(
        [[Paragraph(f"<b>{a}</b>", ParagraphStyle("c1", parent=estilos["Normal"], textColor=CINZA, fontSize=9.5)),
          Paragraph(b, ParagraphStyle("c2", parent=estilos["Normal"], textColor=TINTA, fontSize=10.5))]
         for a, b in linhas],
        colWidths=[130, 330],
    )
    tabela.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -2), 0.6, LINHA),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elementos.append(tabela)

    elementos.append(Spacer(1, 26))
    elementos.append(Paragraph(
        "Este comprovante refere-se a uma transação simulada dentro do ambiente BN Bank. "
        "Nenhum dado sensível adicional (senha, CVV, chaves privadas) é exibido neste documento.",
        rodape,
    ))

    doc.build(elementos)
    return buffer.getvalue()
