(() => {
    "use strict";

    const DADOS = window.__DASHBOARD__ || { graficoMensal: [], categoriasMes: [], categoriasDisponiveis: [] };

    const CORES_CATEGORIA = {
        "Alimentação": "#3E6FF0",
        "Transporte": "#2F5FE0",
        "Moradia": "#1E4FC0",
        "Compra": "#7C93F5",
        "Entretenimento": "#157A4F",
        "Saúde": "#C23838",
        "Educação": "#E0A82F",
        "Assinaturas": "#8A5CF5",
        "Contas": "#5B6373",
        "Outros": "#A7AEBC",
    };
    const corCategoria = (nome) => CORES_CATEGORIA[nome] || "#A7AEBC";

    /* ==================== Menu mobile (preservado do dashboard antigo) ==================== */

    const sidebar = document.getElementById("sidebar");
    const menuToggle = document.getElementById("menuToggle");
    const overlay = document.getElementById("sidebarOverlay");

    function fecharMenu() {
        sidebar.classList.remove("open");
        overlay.classList.remove("show");
    }

    menuToggle?.addEventListener("click", () => {
        sidebar.classList.toggle("open");
        overlay.classList.toggle("show");
    });
    overlay?.addEventListener("click", fecharMenu);
    document.querySelectorAll(".menu a").forEach((a) => a.addEventListener("click", fecharMenu));

    document.getElementById("verExtrato")?.addEventListener("click", () => {
        document.getElementById("extrato").scrollIntoView({ behavior: "smooth", block: "start" });
    });

    /* ==================== Gráfico Entradas x Saídas ==================== */

    function renderizarGraficoMensal() {
        const canvas = document.getElementById("graficoEntradasSaidas");
        if (!canvas || typeof Chart === "undefined") return;

        const labels = DADOS.graficoMensal.map((m) => m.mes);
        const entradas = DADOS.graficoMensal.map((m) => m.entradas);
        const saidas = DADOS.graficoMensal.map((m) => m.saidas);

        new Chart(canvas.getContext("2d"), {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        label: "Entradas",
                        data: entradas,
                        backgroundColor: "#157A4F",
                        borderRadius: 5,
                        maxBarThickness: 26,
                    },
                    {
                        label: "Saídas",
                        data: saidas,
                        backgroundColor: "#2F5FE0",
                        borderRadius: 5,
                        maxBarThickness: 26,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatarReais(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    x: { grid: { display: false }, ticks: { font: { size: 11 } } },
                    y: {
                        grid: { color: "rgba(13,18,32,0.06)" },
                        ticks: {
                            font: { size: 11 },
                            callback: (v) => "R$ " + Number(v).toLocaleString("pt-BR"),
                        },
                    },
                },
            },
        });
    }

    /* ==================== Doughnut de categorias ==================== */

    let graficoCategoriasChart = null;

    function formatarReais(valor) {
        return "R$ " + Number(valor).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function renderizarCategorias(categorias) {
        const canvas = document.getElementById("graficoCategorias");
        const lista = document.getElementById("categoriasLista");
        const totalValorEl = document.getElementById("categoriasTotalValor");
        if (!canvas || !lista) return;

        if (!categorias || categorias.length === 0) {
            lista.innerHTML = '<p class="categorias-vazio">Nenhum gasto registrado neste mês ainda.</p>';
            if (graficoCategoriasChart) { graficoCategoriasChart.destroy(); graficoCategoriasChart = null; }
            if (totalValorEl) totalValorEl.textContent = "R$ 0,00";
            return;
        }

        const totalCentavos = categorias.reduce((acc, c) => acc + c.valor_centavos, 0);
        if (totalValorEl) totalValorEl.textContent = formatarReais(totalCentavos / 100);

        const labels = categorias.map((c) => c.categoria);
        const valores = categorias.map((c) => c.valor_centavos / 100);
        const cores = categorias.map((c) => corCategoria(c.categoria));

        if (graficoCategoriasChart) graficoCategoriasChart.destroy();

        if (typeof Chart !== "undefined") {
            graficoCategoriasChart = new Chart(canvas.getContext("2d"), {
                type: "doughnut",
                data: {
                    labels,
                    datasets: [{ data: valores, backgroundColor: cores, borderWidth: 2, borderColor: "#FFFFFF" }],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "72%",
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `${ctx.label}: ${formatarReais(ctx.raw)}`,
                            },
                        },
                    },
                },
            });
        }

        lista.innerHTML = categorias
            .map(
                (c) => `
                <div class="categoria-linha">
                    <span class="dot" style="background:${corCategoria(c.categoria)}"></span>
                    <span class="nome">${c.categoria}</span>
                    <span class="pct">${c.percentual}%</span>
                    <span class="val">${c.valor_reais}</span>
                </div>`
            )
            .join("");
    }

    /* ==================== Extrato inteligente: filtros + paginação ==================== */

    const searchInput = document.getElementById("searchInput");
    const transactionsList = document.getElementById("transactionsList");
    const emptyState = document.getElementById("emptyState");
    const transCount = document.getElementById("transCount");
    const filtrosRapidos = document.getElementById("filtrosRapidos");
    const periodoPersonalizado = document.getElementById("periodoPersonalizado");
    const dataInicioInput = document.getElementById("dataInicio");
    const dataFimInput = document.getElementById("dataFim");
    const filtroCategoria = document.getElementById("filtroCategoria");
    const filtroTipoOperacao = document.getElementById("filtroTipoOperacao");
    const filtroDirecao = document.getElementById("filtroDirecao");
    const paginacaoWrap = document.getElementById("extratoPaginacao");
    const btnCarregarMais = document.getElementById("btnCarregarMais");
    const btnExportarCsv = document.getElementById("btnExportarCsv");
    const btnExportarPdf = document.getElementById("btnExportarPdf");

    let paginaAtual = 1;
    let temProxima = false;
    let ultimaRequisicaoId = 0;

    function estadoFiltros() {
        const periodoAtivo = filtrosRapidos?.querySelector(".chip-filtro.active")?.dataset.periodo || "todos";
        return {
            q: searchInput?.value.trim() || "",
            periodo: periodoAtivo === "todos" ? "" : periodoAtivo,
            data_inicio: periodoAtivo === "personalizado" ? (dataInicioInput?.value || "") : "",
            data_fim: periodoAtivo === "personalizado" ? (dataFimInput?.value || "") : "",
            categoria: filtroCategoria?.value || "todas",
            tipo_operacao: filtroTipoOperacao?.value || "todos",
            direcao: filtroDirecao?.value || "",
        };
    }

    function construirQueryString(extra = {}) {
        const filtros = { ...estadoFiltros(), ...extra };
        const params = new URLSearchParams();
        Object.entries(filtros).forEach(([chave, valor]) => {
            if (valor) params.set(chave, valor);
        });
        return params.toString();
    }

    function iconeEValor(t) {
        const seta = t.entrada ? "fa-arrow-down" : "fa-arrow-up";
        const classe = t.entrada ? "positive" : "negative";
        return { seta, classe };
    }

    function itemTransacaoHTML(t) {
        const { seta, classe } = iconeEValor(t);
        return `
            <div class="transaction" data-nome="${t.nome.toLowerCase()}" data-tipo="${t.tipo.toLowerCase()}">
                <div class="left">
                    <div class="icon"><i class="fas ${seta}"></i></div>
                    <div class="info">
                        <h4>${t.nome}</h4>
                        <p>${t.tipo} · ${t.data}</p>
                        <span class="categoria-tag">${t.categoria || "Outros"}</span>
                    </div>
                </div>
                <div class="value ${classe}">${t.valor}</div>
            </div>`;
    }

    async function buscarExtrato({ paginaSeguinte = false } = {}) {
        const idRequisicao = ++ultimaRequisicaoId;

        const pagina = paginaSeguinte ? paginaAtual + 1 : 1;
        const qs = construirQueryString({ page: pagina, per_page: 15 });

        try {
            const resposta = await fetch(`/api/transacoes?${qs}`);

            // Uma requisição mais recente já foi disparada (usuário mudou o
            // filtro de novo antes desta responder) — descarta esta resposta
            // desatualizada para nunca sobrescrever o resultado mais atual.
            if (idRequisicao !== ultimaRequisicaoId) return;

            if (!resposta.ok) return;
            const dados = await resposta.json();

            if (!paginaSeguinte) {
                transactionsList.innerHTML = "";
            }
            dados.resultados.forEach((t) => {
                transactionsList.insertAdjacentHTML("beforeend", itemTransacaoHTML(t));
            });

            paginaAtual = dados.pagina;
            temProxima = dados.tem_proxima;

            const totalNaTela = transactionsList.children.length;
            emptyState.style.display = totalNaTela === 0 ? "block" : "none";
            transCount.textContent = dados.total + (dados.total === 1 ? " transação" : " transações");

            paginacaoWrap.style.display = temProxima ? "flex" : "none";
            if (btnCarregarMais) btnCarregarMais.disabled = false;
        } catch (erro) {
            console.error("Erro ao buscar transações:", erro);
        }
    }

    // Chips de período rápido
    filtrosRapidos?.addEventListener("click", (e) => {
        const chip = e.target.closest(".chip-filtro");
        if (!chip) return;

        filtrosRapidos.querySelectorAll(".chip-filtro").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");

        const ehPersonalizado = chip.dataset.periodo === "personalizado";
        periodoPersonalizado?.classList.toggle("show", ehPersonalizado);

        if (!ehPersonalizado) {
            buscarExtrato();
        } else if (dataInicioInput?.value && dataFimInput?.value) {
            buscarExtrato();
        }
    });

    [dataInicioInput, dataFimInput].forEach((input) => {
        input?.addEventListener("change", () => {
            if (dataInicioInput.value && dataFimInput.value) buscarExtrato();
        });
    });

    [filtroCategoria, filtroTipoOperacao, filtroDirecao].forEach((select) => {
        select?.addEventListener("change", () => buscarExtrato());
    });

    let debounceTimer;
    searchInput?.addEventListener("input", () => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => buscarExtrato(), 300);
    });

    btnCarregarMais?.addEventListener("click", () => {
        btnCarregarMais.disabled = true;
        buscarExtrato({ paginaSeguinte: true });
    });

    transCount && (transCount.textContent = document.querySelectorAll(".transaction").length + " transações");

    /* ==================== Exportação (respeita filtros ativos) ==================== */

    function exportar(caminho) {
        const qs = construirQueryString();
        window.location.href = `${caminho}?${qs}`;
    }

    btnExportarCsv?.addEventListener("click", () => exportar("/api/extrato/exportar/csv"));
    btnExportarPdf?.addEventListener("click", () => exportar("/api/extrato/exportar/pdf"));

    /* ==================== Inicialização ==================== */

    renderizarGraficoMensal();
    renderizarCategorias(DADOS.categoriasMes);
})();
