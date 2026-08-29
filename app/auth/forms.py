from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError
from ..models import Usuario


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    senha = PasswordField("Senha", validators=[DataRequired()])
    lembrar = BooleanField("Manter conectado")
    submit = SubmitField("Entrar no Banco")


class CadastroForm(FlaskForm):
    nome = StringField("Nome completo", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    cpf = StringField("CPF", validators=[DataRequired(), Length(min=11, max=14)])
    senha = PasswordField("Senha", validators=[DataRequired(), Length(min=8)])
    confirmar_senha = PasswordField(
        "Confirmar senha",
        validators=[DataRequired(), EqualTo("senha", message="As senhas não coincidem")]
    )
    termos = BooleanField(
        "Li e aceito os termos de uso e a política de privacidade",
        validators=[DataRequired(message="É preciso aceitar os termos para continuar.")]
    )
    submit = SubmitField("Criar minha conta")

    def validate_email(self, field):
        if Usuario.query.filter_by(email=field.data.lower()).first():
            raise ValidationError("Já existe uma conta com este email.")

    def validate_cpf(self, field):
        cpf_limpo = "".join(filter(str.isdigit, field.data))
        if Usuario.query.filter_by(cpf=cpf_limpo).first():
            raise ValidationError("Já existe uma conta com este CPF.")
