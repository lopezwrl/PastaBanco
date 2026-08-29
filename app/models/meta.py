from datetime import datetime, date

from ..extensions import db

CATEGORIAS_META = [
    "Viagem", "Notebook", "Carro", "Reserva de emergência",
    "Casa", "Estudos", "Outros",
]

STATUS_ATIVA = "ativa"
STATUS_CONCLUIDA = "concluida"
STATUS_CANCELADA = "cancelada"

TIPO_CONTRIBUICAO = "contribuicao"
TIPO_RETIRADA = "retirada"


def _fmt(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


class MetaFinanceira(db.Model):
    __tablename__ = "metas_financeiras"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False, index=True)

    nome = db.Column(db.String(120), nullable=False)
    categoria = db.Column(db.String(30), nullable=False, default="Outros")
    descricao = db.Column(db.String(280), nullable=True)

    valor_objetivo_centavos = db.Column(db.BigInteger, nullable=False)
    valor_atual_centavos = db.Column(db.BigInteger, nullable=False, default=0)
    prazo = db.Column(db.Date, nullable=True)

    status = db.Column(db.String(12), nullable=False, default=STATUS_ATIVA, index=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    contribuicoes = db.relationship(
        "ContribuicaoMeta", backref="meta", lazy="dynamic",
        order_by="desc(ContribuicaoMeta.data)", cascade="all, delete-orphan",
    )

    # ---- cálculos ----------------------------------------------------------

    @property
    def progresso_percentual(self) -> float:
        if self.valor_objetivo_centavos <= 0:
            return 0.0
        return min(round((self.valor_atual_centavos / self.valor_objetivo_centavos) * 100, 1), 100.0)

    @property
    def valor_restante_centavos(self) -> int:
        return max(self.valor_objetivo_centavos - self.valor_atual_centavos, 0)

    @property
    def dias_restantes(self):
        if not self.prazo:
            return None
        return (self.prazo - date.today()).days

    @property
    def economia_mensal_sugerida_centavos(self):
        """
        Quanto guardar por mês para chegar ao objetivo no prazo — só é
        calculado quando há prazo futuro e valor ainda restante. Não é uma
        garantia, só uma referência aritmética simples.
        """
        dias = self.dias_restantes
        if dias is None or dias <= 0 or self.valor_restante_centavos <= 0:
            return None
        meses_restantes = max(dias / 30.44, 1 / 30.44)
        return int(self.valor_restante_centavos / meses_restantes)

    def _fmt(self, centavos):
        return _fmt(centavos)

    @property
    def valor_objetivo_reais(self): return self._fmt(self.valor_objetivo_centavos)
    @property
    def valor_atual_reais(self): return self._fmt(self.valor_atual_centavos)
    @property
    def valor_restante_reais(self): return self._fmt(self.valor_restante_centavos)


class ContribuicaoMeta(db.Model):
    __tablename__ = "contribuicoes_meta"

    id = db.Column(db.Integer, primary_key=True)
    meta_id = db.Column(db.Integer, db.ForeignKey("metas_financeiras.id"), nullable=False, index=True)

    valor_centavos = db.Column(db.BigInteger, nullable=False)  # positivo = aporte, negativo = retirada
    tipo = db.Column(db.String(12), nullable=False, default=TIPO_CONTRIBUICAO)
    observacao = db.Column(db.String(200), nullable=True)
    data = db.Column(db.Date, nullable=False, default=date.today)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def valor_reais(self) -> str:
        return _fmt(abs(self.valor_centavos))
