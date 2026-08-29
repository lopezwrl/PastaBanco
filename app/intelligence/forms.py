from flask_wtf import FlaskForm
from wtforms import StringField, DecimalField, DateField, SelectField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from ..models import CATEGORIAS_META, TIPOS_INVESTIMENTO


class AcaoForm(FlaskForm):
    """Form vazio só para CSRF em botões de ação simples (cancelar meta, remover investimento etc.)."""
    submit = SubmitField()


class MetaForm(FlaskForm):
    nome = StringField("Nome da meta", validators=[DataRequired(), Length(max=120)])
    categoria = SelectField("Categoria", choices=[(c, c) for c in CATEGORIAS_META], validators=[DataRequired()])
    valor_objetivo = DecimalField("Valor objetivo (R$)", validators=[DataRequired(), NumberRange(min=1)], places=2)
    valor_inicial = DecimalField("Valor inicial (R$)", validators=[Optional(), NumberRange(min=0)],
                                  places=2, default=0)
    prazo = DateField("Prazo (opcional)", validators=[Optional()])
    descricao = TextAreaField("Descrição (opcional)", validators=[Optional(), Length(max=280)])
    submit = SubmitField("Criar meta")


class ContribuicaoForm(FlaskForm):
    valor = DecimalField("Valor (R$)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    data = DateField("Data", validators=[DataRequired()])
    observacao = StringField("Observação (opcional)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Adicionar dinheiro")


class RetiradaForm(FlaskForm):
    valor = DecimalField("Valor (R$)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    data = DateField("Data", validators=[DataRequired()])
    observacao = StringField("Observação (opcional)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Retirar valor")


class InvestimentoForm(FlaskForm):
    nome = StringField("Nome do investimento", validators=[DataRequired(), Length(max=120)])
    tipo = SelectField("Tipo", choices=[(t, t) for t in TIPOS_INVESTIMENTO], validators=[DataRequired()])
    valor_aplicado = DecimalField("Valor aplicado (R$)", validators=[DataRequired(), NumberRange(min=0.01)], places=2)
    valor_atual = DecimalField("Valor atual (R$)", validators=[DataRequired(), NumberRange(min=0)], places=2)
    data_aplicacao = DateField("Data da aplicação", validators=[DataRequired()])
    instituicao = StringField("Instituição (opcional)", validators=[Optional(), Length(max=120)])
    observacao = StringField("Observação (opcional)", validators=[Optional(), Length(max=200)])
    submit = SubmitField("Adicionar investimento")


class PerguntaIAForm(FlaskForm):
    pergunta = StringField("Pergunta", validators=[DataRequired(), Length(max=300)])
    submit = SubmitField("Enviar")


class BuscaForm(FlaskForm):
    q = StringField("Buscar", validators=[DataRequired(), Length(max=140)])
    submit = SubmitField("Buscar")
