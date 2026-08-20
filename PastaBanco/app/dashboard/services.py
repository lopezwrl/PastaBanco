from datetime import datetime

from ..extensions import db
from ..models import Usuario, Conta, Transacao


class PixError(Exception):
    """Erro de negócio ao tentar realizar uma transferência Pix."""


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

        db.session.add(Transacao(
            conta_id=conta_origem.id,
            nome=f"Pix para {usuario_destino.nome}",
            tipo="Pix enviado",
            valor_centavos=-valor_centavos,
        ))
        db.session.add(Transacao(
            conta_id=conta_destino.id,
            nome=f"Pix de {usuario_origem.nome}",
            tipo="Pix recebido",
            valor_centavos=valor_centavos,
        ))

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise PixError("Não foi possível concluir a transferência. Tente novamente.")

    return conta_origem