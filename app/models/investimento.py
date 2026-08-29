from datetime import datetime, date

from ..extensions import db

TIPOS_INVESTIMENTO = ["CDB", "Tesouro", "Fundos", "Ações", "Renda fixa", "Outros"]


def _fmt(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


class Investimento(db.Model):
    """
    Investimento SIMULADO — cadastrado manualmente pelo usuário, sem
    qualquer conexão com corretoras ou instituições reais.
    """
    __tablename__ = "investimentos"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False, index=True)

    nome = db.Column(db.String(120), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default="Outros")
    instituicao = db.Column(db.String(120), nullable=True)
    observacao = db.Column(db.String(280), nullable=True)

    valor_aplicado_centavos = db.Column(db.BigInteger, nullable=False)
    valor_atual_centavos = db.Column(db.BigInteger, nullable=False)
    data_aplicacao = db.Column(db.Date, nullable=False, default=date.today)

    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def rendimento_centavos(self) -> int:
        return self.valor_atual_centavos - self.valor_aplicado_centavos

    @property
    def rentabilidade_percentual(self):
        if self.valor_aplicado_centavos <= 0:
            return None
        return round((self.rendimento_centavos / self.valor_aplicado_centavos) * 100, 2)

    @property
    def valor_aplicado_reais(self): return _fmt(self.valor_aplicado_centavos)
    @property
    def valor_atual_reais(self): return _fmt(self.valor_atual_centavos)
    @property
    def rendimento_reais(self): return _fmt(abs(self.rendimento_centavos))
