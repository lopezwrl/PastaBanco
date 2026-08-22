from flask_wtf import FlaskForm
from wtforms import StringField, DecimalField, DateField, SelectField, BooleanField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, Email, EqualTo


class AcaoForm(FlaskForm):
    """
    Form vazio, usado só para ter proteção CSRF em botões de ação simples
    (bloquear cartão, marcar notificação como lida, cancelar Pix, etc.),
    sem precisar de JavaScript/fetch para cada ação.
    """
    submit = SubmitField()


class CartaoVirtualForm(FlaskForm):
    apelido = StringField("Apelido (opcional)", validators=[Optional(), Length(max=60)])
    limite = DecimalField(
        "Limite do cartão virtual (R$)",
        validators=[DataRequired(), NumberRange(min=10, message="Informe um limite de pelo menos R$ 10,00.")],
        places=2, default=1000,
    )
    submit = SubmitField("Gerar cartão virtual")


class PixAgendarForm(FlaskForm):
    destinatario_nome = StringField("Nome do destinatário", validators=[DataRequired(), Length(max=120)])
    destinatario_chave = StringField("Chave Pix", validators=[DataRequired(), Length(max=140)])
    valor = DecimalField("Valor (R$)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    data_pagamento = DateField("Data do pagamento", validators=[DataRequired()])
    descricao = StringField("Descrição (opcional)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Agendar Pix")


class PixRecorrenteForm(FlaskForm):
    destinatario_nome = StringField("Nome do destinatário", validators=[DataRequired(), Length(max=120)])
    destinatario_chave = StringField("Chave Pix", validators=[DataRequired(), Length(max=140)])
    valor = DecimalField("Valor (R$)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    periodicidade = SelectField("Periodicidade", choices=[
        ("semanal", "Semanal"), ("quinzenal", "Quinzenal"), ("mensal", "Mensal"),
    ], validators=[DataRequired()])
    data_inicial = DateField("Data inicial", validators=[DataRequired()])
    data_final = DateField("Data final (opcional)", validators=[Optional()])
    descricao = StringField("Descrição (opcional)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Criar Pix recorrente")


class PerfilForm(FlaskForm):
    nome = StringField("Nome completo", validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    submit = SubmitField("Salvar alterações")


class SenhaForm(FlaskForm):
    senha_atual = PasswordField("Senha atual", validators=[DataRequired()])
    nova_senha = PasswordField("Nova senha", validators=[DataRequired(), Length(min=8)])
    confirmar_senha = PasswordField(
        "Confirmar nova senha",
        validators=[DataRequired(), EqualTo("nova_senha", message="As senhas não coincidem")]
    )
    submit = SubmitField("Alterar senha")


class PreferenciasForm(FlaskForm):
    tema = SelectField("Tema", choices=[("light", "Claro"), ("dark", "Escuro")], validators=[DataRequired()])
    notificacoes_email_ativas = BooleanField("Receber notificações por email")
    submit = SubmitField("Salvar preferências")
