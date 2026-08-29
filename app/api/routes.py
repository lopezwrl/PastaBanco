import csv
import io
from datetime import date

from flask import Blueprint, jsonify, request, Response, current_app
from flask_login import login_required, current_user

from ..models.transacao import CATEGORIAS
from ..dashboard.services import (
    montar_query_extrato,
    resolver_periodo,
    grafico_entradas_saidas,
    resumo_categorias_mes,
    resumo_financeiro,
)

api_bp = Blueprint("api", __name__)


def _conta_do_usuario():
    """
    Única fonte de verdade para "qual conta estamos consultando": SEMPRE a
    conta do usuário autenticado (flask_login garante o login; aqui
    garantimos que nenhum id de conta arbitrário jamais é aceito via query
    string). Isso é o que impede um usuário de ler dado de outro.
    """
    return current_user.contas.first()


def _filtros_da_query():
    return dict(
        texto=request.args.get("q", ""),
        periodo=request.args.get("periodo", ""),
        data_inicio=request.args.get("data_inicio", ""),
        data_fim=request.args.get("data_fim", ""),
        categoria=request.args.get("categoria", ""),
        tipo_operacao=request.args.get("tipo_operacao", ""),
        direcao=request.args.get("direcao", ""),
    )


@api_bp.route("/transacoes")
@login_required
def transacoes():
    """
    Extrato inteligente: busca por texto + filtros de período, categoria,
    tipo de operação e entrada/saída. Substitui o filtro antigo (só texto)
    de forma retrocompatível — sem parâmetros extras, o comportamento é
    idêntico ao anterior.
    """
    conta = _conta_do_usuario()
    if conta is None:
        return jsonify([])

    filtros = _filtros_da_query()
    pagina = request.args.get("page", 1, type=int)
    por_pagina = min(request.args.get("per_page", 50, type=int), 200)

    query = montar_query_extrato(conta, **filtros)
    paginado = query.paginate(page=pagina, per_page=por_pagina, error_out=False)

    return jsonify({
        "resultados": [t.to_dict() for t in paginado.items],
        "total": paginado.total,
        "pagina": paginado.page,
        "paginas": paginado.pages,
        "tem_proxima": paginado.has_next,
    })


@api_bp.route("/dashboard/grafico")
@login_required
def dashboard_grafico():
    conta = _conta_do_usuario()
    if conta is None:
        return jsonify([])
    return jsonify(grafico_entradas_saidas(conta, meses=6))


@api_bp.route("/dashboard/categorias")
@login_required
def dashboard_categorias():
    conta = _conta_do_usuario()
    if conta is None:
        return jsonify([])
    return jsonify(resumo_categorias_mes(conta))


@api_bp.route("/dashboard/resumo")
@login_required
def dashboard_resumo():
    conta = _conta_do_usuario()
    if conta is None:
        return jsonify({})
    return jsonify(resumo_financeiro(conta))


@api_bp.route("/extrato/exportar/csv")
@login_required
def exportar_csv():
    conta = _conta_do_usuario()
    if conta is None:
        return Response("Nenhuma conta encontrada.", status=404)

    filtros = _filtros_da_query()
    transacoes_filtradas = montar_query_extrato(conta, **filtros).all()

    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["Data", "Hora", "Nome", "Tipo", "Categoria", "Direção", "Valor (R$)"])

    for t in transacoes_filtradas:
        escritor.writerow([
            t.criado_em.strftime("%d/%m/%Y"),
            t.criado_em.strftime("%H:%M"),
            t.nome,
            t.tipo,
            t.categoria,
            "Entrada" if t.is_entrada else "Saída",
            f"{t.valor_centavos / 100:.2f}".replace(".", ","),
        ])

    conteudo = "\ufeff" + buffer.getvalue()  # BOM para acentuação correta no Excel
    nome_arquivo = f"extrato_{current_user.nome.split()[0].lower()}_{date.today().isoformat()}.csv"

    return Response(
        conteudo,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}"},
    )


@api_bp.route("/extrato/exportar/pdf")
@login_required
def exportar_pdf():
    conta = _conta_do_usuario()
    if conta is None:
        return Response("Nenhuma conta encontrada.", status=404)

    filtros = _filtros_da_query()
    transacoes_filtradas = montar_query_extrato(conta, **filtros).all()

    from ..dashboard.pdf_extrato import gerar_pdf_extrato

    pdf_bytes = gerar_pdf_extrato(
        usuario=current_user,
        conta=conta,
        transacoes=transacoes_filtradas,
        filtros=filtros,
    )

    nome_arquivo = f"extrato_{current_user.nome.split()[0].lower()}_{date.today().isoformat()}.pdf"

    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}"},
    )
