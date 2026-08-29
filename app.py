from flask import Flask, render_template
from datetime import datetime

app = Flask(__name__)

usuario = {

    "nome": "Wigvanny",
    "saldo": "R$ 28.450,90",
    "investimentos": "R$ 10.250,00",
    "cartao": "R$ 4.320,00"

}

transacoes = [

    {
        "nome": "Netflix",
        "tipo": "Assinatura mensal",
        "valor": "-R$ 39,90"
    },

    {
        "nome": "Pix Recebido",
        "tipo": "Transferência",
        "valor": "+R$ 850,00"
    },

    {
        "nome": "Amazon",
        "tipo": "Compra online",
        "valor": "-R$ 249,99"
    },

    {
        "nome": "Salário",
        "tipo": "Pagamento recebido",
        "valor": "+R$ 5.500,00"
    }

]


def calcular_saudacao():

    horario = datetime.now().hour

    if horario < 12:
        return "Bom dia"

    elif horario < 18:
        return "Boa tarde"

    else:
        return "Boa noite"


# TELA DE LOGIN (primeira tela — é aqui que o app começa)
@app.route('/')
def home():

    return render_template('index.html')


# DASHBOARD (depois do login)
@app.route('/dashboard')
def dashboard():

    return render_template(
        'dashboard.html',
        usuario=usuario,
        transacoes=transacoes,
        saudacao=calcular_saudacao()
    )


# CRIAR CONTA
@app.route('/cadastro')
def cadastro():

    return render_template('cadastro.html')


if __name__ == '__main__':

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )