from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from ..extensions import db, login_manager


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    cpf = db.Column(db.String(14), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    # ---- FASE 2: perfil, preferências e segurança -------------------------
    avatar_filename = db.Column(db.String(255), nullable=True)
    tema = db.Column(db.String(10), nullable=False, default="light", server_default="light")
    notificacoes_email_ativas = db.Column(db.Boolean, nullable=False, default=True, server_default="1")
    conta_bloqueada = db.Column(db.Boolean, nullable=False, default=False, server_default="0")

    contas = db.relationship("Conta", backref="titular", lazy="dynamic", cascade="all, delete-orphan")

    def set_senha(self, senha: str):
        self.senha_hash = generate_password_hash(senha)

    def checar_senha(self, senha: str) -> bool:
        return check_password_hash(self.senha_hash, senha)

    @property
    def cpf_mascarado(self) -> str:
        digitos = "".join(filter(str.isdigit, self.cpf or ""))
        if len(digitos) != 11:
            return self.cpf
        return f"{digitos[:3]}.***.***-{digitos[9:]}"

    @property
    def iniciais(self) -> str:
        return (self.nome or "?")[:2].upper()

    def __repr__(self):
        return f"<Usuario {self.email}>"


@login_manager.user_loader
def carregar_usuario(user_id):
    return Usuario.query.get(int(user_id))
