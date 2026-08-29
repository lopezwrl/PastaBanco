from datetime import datetime

from ..extensions import db

PAPEL_USUARIO = "usuario"
PAPEL_ASSISTENTE = "assistente"


class MensagemIA(db.Model):
    """
    Histórico de conversa com o Assistente Financeiro. Guardamos só o texto
    da pergunta e da resposta — nunca o resumo financeiro bruto enviado à
    IA (esse é remontado a cada pergunta, nunca persistido aqui).
    """
    __tablename__ = "mensagens_ia"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False, index=True)

    papel = db.Column(db.String(12), nullable=False)  # usuario | assistente
    conteudo = db.Column(db.Text, nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow, index=True)
