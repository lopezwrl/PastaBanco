from datetime import datetime, date

from ..extensions import db

# ---------------------------------------------------------------------------
# Pix agendado / recorrente — FASE 2, item 5 e 6.
# São SIMULAÇÕES: nenhum saldo é debitado automaticamente. Servem para o
# usuário organizar pagamentos futuros dentro do próprio sistema.
# ---------------------------------------------------------------------------

STATUS_AGENDADO = "agendado"
STATUS_PROCESSADO = "processado"
STATUS_CANCELADO = "cancelado"
STATUS_FALHOU = "falhou"

STATUS_VALIDOS = {STATUS_AGENDADO, STATUS_PROCESSADO, STATUS_CANCELADO, STATUS_FALHOU}

PERIODICIDADE_SEMANAL = "semanal"
PERIODICIDADE_QUINZENAL = "quinzenal"
PERIODICIDADE_MENSAL = "mensal"

PERIODICIDADES_VALIDAS = {PERIODICIDADE_SEMANAL, PERIODICIDADE_QUINZENAL, PERIODICIDADE_MENSAL}

PERIODICIDADE_LABEL = {
    PERIODICIDADE_SEMANAL: "Semanal",
    PERIODICIDADE_QUINZENAL: "Quinzenal",
    PERIODICIDADE_MENSAL: "Mensal",
}


class PixAgendado(db.Model):
    __tablename__ = "pix_agendados"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False, index=True)
    recorrente_id = db.Column(db.Integer, db.ForeignKey("pix_recorrentes.id"), nullable=True)

    destinatario_nome = db.Column(db.String(120), nullable=False)
    destinatario_chave = db.Column(db.String(140), nullable=False)
    valor_centavos = db.Column(db.BigInteger, nullable=False)
    data_pagamento = db.Column(db.Date, nullable=False, index=True)
    descricao = db.Column(db.String(200), nullable=True)

    status = db.Column(db.String(12), nullable=False, default=STATUS_AGENDADO, index=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def valor_reais(self) -> str:
        valor = self.valor_centavos / 100
        texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {texto}"

    @property
    def pode_cancelar(self) -> bool:
        return self.status == STATUS_AGENDADO

    @property
    def esta_atrasado(self) -> bool:
        return self.status == STATUS_AGENDADO and self.data_pagamento < date.today()


class PixRecorrente(db.Model):
    __tablename__ = "pix_recorrentes"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False, index=True)

    destinatario_nome = db.Column(db.String(120), nullable=False)
    destinatario_chave = db.Column(db.String(140), nullable=False)
    valor_centavos = db.Column(db.BigInteger, nullable=False)
    periodicidade = db.Column(db.String(12), nullable=False, default=PERIODICIDADE_MENSAL)
    data_inicial = db.Column(db.Date, nullable=False)
    data_final = db.Column(db.Date, nullable=True)
    descricao = db.Column(db.String(200), nullable=True)

    status = db.Column(db.String(12), nullable=False, default="ativo", index=True)  # ativo | pausado | cancelado
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    ocorrencias = db.relationship(
        "PixAgendado", backref="recorrencia", lazy="dynamic",
        foreign_keys="PixAgendado.recorrente_id"
    )

    @property
    def valor_reais(self) -> str:
        valor = self.valor_centavos / 100
        texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {texto}"

    @property
    def periodicidade_label(self) -> str:
        return PERIODICIDADE_LABEL.get(self.periodicidade, self.periodicidade)
