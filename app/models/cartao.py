import random
import secrets
from datetime import datetime, timedelta

from ..extensions import db

BANDEIRAS = ["Visa", "Mastercard", "Elo"]

STATUS_ATIVO = "ativo"
STATUS_BLOQUEADO = "bloqueado"
STATUS_REVOGADO = "revogado"

TIPO_FISICO = "fisico"
TIPO_VIRTUAL = "virtual"


class Cartao(db.Model):
    """
    Cartão do usuário — físico (um por conta, criado automaticamente na
    primeira visita a "Meu Cartão") ou virtual (gerado sob demanda, quantos
    o usuário quiser, sempre vinculado à mesma conta/titular).

    Número e CVV completos ficam armazenados apenas para permitir a própria
    pessoa "mostrar/ocultar" na sua página — nunca são logados nem expostos
    para outro usuário (todo acesso passa por `conta_id == conta do usuário
    autenticado`).
    """
    __tablename__ = "cartoes"

    id = db.Column(db.Integer, primary_key=True)
    conta_id = db.Column(db.Integer, db.ForeignKey("contas.id"), nullable=False, index=True)
    cartao_pai_id = db.Column(db.Integer, db.ForeignKey("cartoes.id"), nullable=True)

    tipo = db.Column(db.String(10), nullable=False, default=TIPO_FISICO)  # fisico | virtual
    apelido = db.Column(db.String(60), nullable=True)

    numero = db.Column(db.String(19), nullable=False)  # "XXXX XXXX XXXX XXXX"
    cvv = db.Column(db.String(4), nullable=False)
    validade_mes = db.Column(db.Integer, nullable=False)
    validade_ano = db.Column(db.Integer, nullable=False)
    bandeira = db.Column(db.String(20), nullable=False, default="Visa")

    limite_total_centavos = db.Column(db.BigInteger, nullable=False, default=500000)  # R$ 5.000,00
    limite_utilizado_centavos = db.Column(db.BigInteger, nullable=False, default=0)

    fechamento_dia = db.Column(db.Integer, nullable=False, default=25)
    vencimento_dia = db.Column(db.Integer, nullable=False, default=10)

    status = db.Column(db.String(12), nullable=False, default=STATUS_ATIVO, index=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    filhos = db.relationship(
        "Cartao", backref=db.backref("pai", remote_side=[id]),
        cascade="all, delete-orphan"
    )

    # ---- geração ---------------------------------------------------------

    @staticmethod
    def gerar_numero() -> str:
        grupos = [str(secrets.randbelow(9000) + 1000) for _ in range(4)]
        return " ".join(grupos)

    @staticmethod
    def gerar_cvv() -> str:
        return f"{secrets.randbelow(900) + 100}"

    @classmethod
    def criar(cls, conta_id: int, tipo: str = TIPO_FISICO, cartao_pai_id: int = None,
              limite_total_centavos: int = 500000, apelido: str = None):
        hoje = datetime.utcnow()
        validade = hoje.replace(year=hoje.year + 5)
        cartao = cls(
            conta_id=conta_id,
            cartao_pai_id=cartao_pai_id,
            tipo=tipo,
            apelido=apelido,
            numero=cls.gerar_numero(),
            cvv=cls.gerar_cvv(),
            validade_mes=validade.month,
            validade_ano=validade.year,
            bandeira=random.choice(BANDEIRAS),
            limite_total_centavos=limite_total_centavos,
            limite_utilizado_centavos=0,
            status=STATUS_ATIVO,
        )
        return cartao

    # ---- exibição ----------------------------------------------------------

    @property
    def numero_mascarado(self) -> str:
        return f"•••• •••• •••• {self.numero.replace(' ', '')[-4:]}"

    @property
    def cvv_mascarado(self) -> str:
        return "•" * len(self.cvv)

    @property
    def validade_formatada(self) -> str:
        return f"{self.validade_mes:02d}/{str(self.validade_ano)[2:]}"

    @property
    def limite_disponivel_centavos(self) -> int:
        return max(self.limite_total_centavos - self.limite_utilizado_centavos, 0)

    @property
    def esta_ativo(self) -> bool:
        return self.status == STATUS_ATIVO

    def _fmt(self, centavos: int) -> str:
        valor = centavos / 100
        texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"R$ {texto}"

    @property
    def limite_total_reais(self) -> str:
        return self._fmt(self.limite_total_centavos)

    @property
    def limite_utilizado_reais(self) -> str:
        return self._fmt(self.limite_utilizado_centavos)

    @property
    def limite_disponivel_reais(self) -> str:
        return self._fmt(self.limite_disponivel_centavos)

    def to_dict(self, revelar: bool = False):
        return {
            "id": self.id,
            "tipo": self.tipo,
            "apelido": self.apelido,
            "numero": self.numero if revelar else self.numero_mascarado,
            "cvv": self.cvv if revelar else self.cvv_mascarado,
            "validade": self.validade_formatada,
            "bandeira": self.bandeira,
            "status": self.status,
            "criado_em": self.criado_em.strftime("%d/%m/%Y") if self.criado_em else None,
        }
