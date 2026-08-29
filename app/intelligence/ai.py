"""
Assistente Financeiro — camada intermediária entre o usuário e a IA.

Fluxo: pergunta -> backend consulta SOMENTE os dados agregados necessários
-> monta um resumo financeiro seguro (sem PII sensível, sem dados de outros
usuários, sem CVV/senha/token) -> envia à IA -> resposta -> usuário.

Se a variável de ambiente AI_API_KEY (ou ANTHROPIC_API_KEY) não estiver
configurada, ou o pacote `anthropic` não estiver instalado, o assistente
responde com um aviso amigável e o resto do sistema continua funcionando
normalmente.
"""
import os
from datetime import date

from .services import resumo_investimentos, listar_metas
from ..dashboard.services import resumo_financeiro, resumo_categorias_mes

MODELO_PADRAO = "claude-sonnet-4-6"

PERGUNTAS_SUGERIDAS = [
    "💰 Quanto gastei este mês?",
    "📊 Onde estou gastando mais?",
    "🎯 Como estão minhas metas?",
    "📈 Como estão meus investimentos?",
    "💡 Como posso economizar?",
]


def ia_configurada() -> bool:
    chave = os.environ.get("AI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    if not chave:
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def montar_resumo_seguro(conta) -> dict:
    """
    Único ponto de acesso aos dados antes de qualquer envio à IA. Só
    valores agregados — nunca a lista bruta de transações, número de
    cartão, CVV, senha ou dado de outro usuário.
    """
    resumo = resumo_financeiro(conta)
    categorias = resumo_categorias_mes(conta)
    investimentos = resumo_investimentos(conta)
    metas = listar_metas(conta, apenas_ativas=True)

    return {
        "saldo": resumo["saldo_reais"],
        "entradas_mes": resumo["entradas_mes_reais"],
        "gastos_mes": resumo["gastos_mes_reais"],
        "variacao_gastos_percentual": resumo["variacao_gastos"],
        "fatura_atual": resumo["fatura_reais"],
        "gastos_por_categoria": [
            {"categoria": c["categoria"], "valor": c["valor_reais"], "percentual": c["percentual"]}
            for c in categorias
        ],
        "investimentos": {
            "total_aplicado": investimentos["total_aplicado_reais"],
            "total_atual": investimentos["total_atual_reais"],
            "rendimento": investimentos["rendimento_reais"],
            "rentabilidade_percentual": investimentos["rentabilidade_percentual"],
            "quantidade": investimentos["quantidade"],
        },
        "metas": [
            {
                "nome": m.nome, "objetivo": m.valor_objetivo_reais, "atual": m.valor_atual_reais,
                "progresso_percentual": m.progresso_percentual,
                "economia_mensal_sugerida": (
                    _fmt_centavos(m.economia_mensal_sugerida_centavos)
                    if m.economia_mensal_sugerida_centavos else None
                ),
            }
            for m in metas
        ],
        "data_referencia": date.today().strftime("%d/%m/%Y"),
    }


def _fmt_centavos(centavos: int) -> str:
    valor = centavos / 100
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


PROMPT_SISTEMA = (
    "Você é o Assistente Financeiro do BN Bank, integrado ao aplicativo bancário do usuário. "
    "Responda SOMENTE com base no resumo financeiro fornecido abaixo — não invente valores. "
    "Seja direto, breve (até ~4 frases) e use linguagem simples, em português do Brasil. "
    "Nunca dê recomendação de investimento como se fosse aconselhamento profissional; "
    "quando fizer projeções (como quanto economizar por mês), deixe claro que é uma estimativa, "
    "não uma garantia. Se o resumo não tiver dado suficiente para responder, diga isso claramente."
)


def perguntar_assistente(conta, pergunta: str) -> str:
    """
    Retorna a resposta em texto do assistente. Nunca lança exceção para o
    chamador — em caso de erro ou falta de configuração, devolve uma
    mensagem amigável.
    """
    if not ia_configurada():
        return (
            "Assistente de IA não configurado. Para habilitar o assistente financeiro, "
            "configure a variável de ambiente AI_API_KEY com uma chave de API válida."
        )

    resumo = montar_resumo_seguro(conta)

    try:
        import anthropic
        chave = os.environ.get("AI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        cliente = anthropic.Anthropic(api_key=chave)

        mensagem = cliente.messages.create(
            model=MODELO_PADRAO,
            max_tokens=400,
            system=PROMPT_SISTEMA,
            messages=[{
                "role": "user",
                "content": (
                    f"Resumo financeiro do usuário (JSON):\n{resumo}\n\n"
                    f"Pergunta do usuário: {pergunta.strip()}"
                ),
            }],
        )
        partes_texto = [bloco.text for bloco in mensagem.content if getattr(bloco, "type", None) == "text"]
        resposta = "\n".join(partes_texto).strip()
        return resposta or "Não consegui gerar uma resposta agora. Tente novamente em instantes."
    except Exception:
        return "Não foi possível falar com o assistente agora. Tente novamente em instantes."
