from flask_wtf import FlaskForm
from wtforms import StringField, DecimalField, SubmitField
from wtforms.validators import DataRequired, Email, NumberRange


class PixForm(FlaskForm):
    email_destino = StringField(
        "Email do destinatário",
        validators=[DataRequired(), Email()]
    )
    valor = DecimalField(
        "Valor (R$)",
        validators=[DataRequired(), NumberRange(min=0.01, message="O valor precisa ser maior que zero.")],
        places=2
    )
    submit = SubmitField("Transferir")