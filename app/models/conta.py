from ..extensions import db


class Conta(db.Model):
    __tablename__ = "contas"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)

    # Dinheiro SEMPRE em centavos (inteiro). Nunca use float para valores monetários.
    saldo_centavos = db.Column(db.BigInteger, default=0, nullable=False)
    investimentos_centavos = db.Column(db.BigInteger, default=0, nullable=False)
    fatura_cartao_centavos = db.Column(db.BigInteger, default=0, nullable=False)

    tipo = db.Column(db.String(20), default="corrente")

    transacoes = db.relationship(
        "Transacao", backref="conta", lazy="dynamic",
        order_by="desc(Transacao.criado_em)", cascade="all, delete-orphan"
    )

    @property
    def saldo_reais(self) -> str:
        return _formatar_reais(self.saldo_centavos)

    @property
    def investimentos_reais(self) -> str:
        return _formatar_reais(self.investimentos_centavos)

    @property
    def fatura_cartao_reais(self) -> str:
        return _formatar_reais(self.fatura_cartao_centavos)


def _formatar_reais(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"
