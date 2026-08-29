# BN Bank — PastaBanco

Sistema bancário digital simulado, construído com Flask. Um projeto educacional que reproduz a experiência de um banco digital moderno: dashboard financeiro, cartão e Pix digitais, e um módulo de inteligência financeira com metas, investimentos e um assistente com IA.

> ⚠️ **Este é um projeto de simulação/educacional.** Nenhuma operação financeira real é realizada, não há conexão com bancos, corretoras ou meios de pagamento reais.

---

## ✨ Funcionalidades

### FASE 1 — Dashboard Financeiro
- Dashboard com saldo, entradas, saídas e fatura
- Gráficos de entradas x saídas e gastos por categoria
- Extrato inteligente com filtros (período, categoria, tipo, texto)
- Exportação do extrato em PDF e CSV
- Totalmente responsivo (desktop, tablet, celular)

### FASE 2 — Banco Digital
- Cartão digital (físico) com número/CVV mascaráveis, bloqueio/desbloqueio
- Geração de cartões virtuais
- Fatura do cartão com histórico de compras
- Pix com comprovante em tela e exportação em PDF
- Pix agendado e Pix recorrente (simulados)
- Central de notificações
- Perfil do usuário e configurações (tema claro/escuro, preferências)
- Histórico de acessos e sessões ativas (com revogação real de sessão)
- Reforço de segurança: toda validação sensível ocorre no backend

### FASE 3 — Inteligência Financeira
- Metas financeiras com contribuições, retiradas e histórico
- Cálculo de quanto economizar por mês para atingir uma meta
- Carteira de investimentos simulada (CDB, Tesouro, Ações, Fundos, etc.)
- Evolução patrimonial e distribuição da carteira
- Assistente Financeiro com IA (chat), respondendo com base nos dados reais do usuário
- Insights e alertas financeiros automáticos no dashboard
- Busca financeira em linguagem natural (ex: *"gastos acima de R$ 500"*)
- Resumo do mês e relatório financeiro completo em PDF

---

## 🛠️ Stack

- **Backend:** Flask 3, SQLAlchemy, Flask-Migrate (Alembic), Flask-Login, Flask-WTF, Flask-Limiter
- **Banco de dados:** SQLite (padrão para desenvolvimento)
- **PDFs:** ReportLab
- **IA:** SDK da Anthropic (opcional — veja [Assistente Financeiro](#-assistente-financeiro-ia))
- **Frontend:** HTML + Jinja2, CSS puro (sem framework), JavaScript vanilla

---

## 🚀 Como rodar o projeto

### Pré-requisitos
- Python 3.11 ou 3.12

### Passo a passo

```bash
# 1. Clone o repositório
git clone https://github.com/lopezwrl/PastaBanco.git
cd PastaBanco

# 2. Crie e ative um ambiente virtual
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# Mac/Linux
source venv/bin/activate

# 3. Instale as dependências
pip install -r requirements.txt

# 4. (Opcional) Configure a chave da IA do Assistente Financeiro
# Windows (PowerShell): $env:AI_API_KEY="sua-chave-aqui"
# Mac/Linux:            export AI_API_KEY=sua-chave-aqui

# 5. Rode a aplicação
python wsgi.py
```

Acesse **http://127.0.0.1:5000** no navegador.

O banco de dados SQLite (`pastabanco.db`) já é criado/migrado automaticamente. Caso precise recriar as tabelas do zero:

```bash
flask db upgrade
```

---

## 🤖 Assistente Financeiro (IA)

O assistente é **opcional**. Sem a variável `AI_API_KEY` configurada, o restante do sistema funciona normalmente — a tela do assistente só exibe um aviso informando que a IA não está configurada.

Para habilitá-lo:

1. Crie uma conta em [console.anthropic.com](https://console.anthropic.com)
2. Gere uma chave de API em *API Keys → Create Key*
3. Defina a variável de ambiente `AI_API_KEY` (ou `ANTHROPIC_API_KEY`) com essa chave antes de rodar `python wsgi.py`

O assistente nunca recebe a lista bruta de transações, senha, CVV, número completo de cartão ou dados de outro usuário — apenas um resumo financeiro agregado da própria conta.

---

## 📁 Estrutura do projeto

```
PastaBanco/
├── app/
│   ├── auth/            # Login, cadastro, sessões
│   ├── dashboard/        # Dashboard, extrato, Pix (FASE 1)
│   ├── banking/           # Cartão, fatura, Pix agendado/recorrente, notificações,
│   │                      # perfil, configurações, segurança (FASE 2)
│   ├── intelligence/      # Metas, investimentos, assistente IA, insights (FASE 3)
│   ├── api/               # Endpoints JSON
│   ├── models/            # Modelos SQLAlchemy
│   ├── static/             # CSS e JS
│   └── templates/          # Templates Jinja2
├── migrations/            # Migrations do banco (Alembic)
├── requirements.txt
├── wsgi.py                # Ponto de entrada da aplicação
└── pastabanco.db          # Banco de dados SQLite (desenvolvimento)
```

---

## 🔒 Segurança

- Senhas nunca armazenadas em texto puro
- Todas as consultas são filtradas pelo usuário autenticado — não é possível acessar recursos de outra conta manipulando IDs na URL
- CVV, número de cartão completo e senha nunca aparecem em logs
- Sessões reais validadas a backend a cada requisição (revogar uma sessão em "Dispositivos conectados" desconecta o dispositivo de fato)
- Limitação de tentativas de login/cadastro (rate limiting)

---

## 📌 Roadmap (próximas fases)

- Open Finance / integração bancária real
- Pagamentos e investimentos reais via corretoras
- Empréstimos e crédito real

Este projeto permanece, por enquanto, uma plataforma simulada e educacional.
- Empréstimos e crédito real

Este projeto permanece, por enquanto, uma plataforma **simulada e educacional**.
