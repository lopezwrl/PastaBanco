from datetime import datetime
from ..extensions import db


class Transacao(db.Model):
    __tablename__ = "transacoes"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False)

    nome = db.Column(db.String(120), nullable=False)      # ex: "Netflix"
    tipo = db.Column(db.String(80), nullable=False)        # ex: "Assinatura mensal"
    valor_centavos = db.Column(db.BigInteger, nullable=False)  # negativo = saída, positivo = entrada
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    @property
    def valor_reais(self) -> str:
        sinal = "+" if self.valor_centavos >= 0 else "-"
        valor = abs(self.valor_centavos) / 100
        texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{sinal}R$ {texto}"

    @property
    def is_entrada(self) -> bool:
        return self.valor_centavos >= 0

    def to_dict(self):
        return {
            "id": self.id,
            "nome": self.nome,
            "tipo": self.tipo,
            "valor": self.valor_reais,
            "entrada": self.is_entrada,
            "data": self.criado_em.strftime("%d/%m/%Y"),
        }
