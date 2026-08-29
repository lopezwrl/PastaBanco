from datetime import datetime

from ..extensions import db

TIPO_PIX_RECEBIDO = "pix_recebido"
TIPO_PIX_ENVIADO = "pix_enviado"
TIPO_FATURA = "fatura"
TIPO_RESUMO = "resumo"
TIPO_META = "meta"
TIPO_SEGURANCA = "seguranca"

ICONE_POR_TIPO = {
    TIPO_PIX_RECEBIDO: "fa-arrow-down",
    TIPO_PIX_ENVIADO: "fa-arrow-up",
    TIPO_FATURA: "fa-triangle-exclamation",
    TIPO_RESUMO: "fa-chart-pie",
    TIPO_META: "fa-bullseye",
    TIPO_SEGURANCA: "fa-shield-halved",
}


class Notificacao(db.Model):
    __tablename__ = "notificacoes"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False, index=True)

    titulo = db.Column(db.String(120), nullable=False)
    mensagem = db.Column(db.String(280), nullable=False)
    tipo = db.Column(db.String(20), nullable=False, default=TIPO_RESUMO, index=True)

    lida = db.Column(db.Boolean, nullable=False, default=False, index=True)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    @property
    def icone(self) -> str:
        return ICONE_POR_TIPO.get(self.tipo, "fa-bell")

    @property
    def tempo_relativo(self) -> str:
        delta = datetime.utcnow() - self.criado_em
        segundos = delta.total_seconds()
        if segundos < 60:
            return "agora"
        if segundos < 3600:
            return f"há {int(segundos // 60)} min"
        if segundos < 86400:
            return f"há {int(segundos // 3600)} h"
        return f"há {int(segundos // 86400)} d"

    def to_dict(self):
        return {
            "id": self.id,
            "titulo": self.titulo,
            "mensagem": self.mensagem,
            "tipo": self.tipo,
            "icone": self.icone,
            "lida": self.lida,
            "tempo": self.tempo_relativo,
            "data": self.criado_em.strftime("%d/%m/%Y %H:%M"),
        }


def criar_notificacao(usuario_id: int, titulo: str, mensagem: str, tipo: str = TIPO_RESUMO):
    """Helper único para criar notificações — não commita, quem chama decide quando."""
    notificacao = Notificacao(usuario_id=usuario_id, titulo=titulo, mensagem=mensagem, tipo=tipo)
    db.session.add(notificacao)
    return notificacao
