from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user

api_bp = Blueprint("api", __name__)


@api_bp.route("/transacoes")
@login_required
def transacoes():
    """
    Usado pelo JS de busca em tempo real do dashboard (substitui o filtro
    que hoje roda 100% no client, e permite paginação real).
    """
    termo = request.args.get("q", "").strip().lower()
    conta = current_user.contas.first()

    query = conta.transacoes
    if termo:
        query = query.filter(
            (conta.transacoes.property.mapper.class_.nome.ilike(f"%{termo}%")) |
            (conta.transacoes.property.mapper.class_.tipo.ilike(f"%{termo}%"))
        )

    resultados = [t.to_dict() for t in query.limit(50).all()]
    return jsonify(resultados)
