document.addEventListener('DOMContentLoaded', () => {

    // Efeito "shine" sutil nos botões primários no hover
    document.querySelectorAll('.primary-btn, .pix-submit').forEach((btn) => {
        btn.addEventListener('mouseenter', () => {
            const antiga = btn.querySelector('.btn-shine');
            if (antiga) antiga.remove();

            const shine = document.createElement('span');
            shine.className = 'btn-shine';
            btn.style.position = btn.style.position || 'relative';
            btn.style.overflow = 'hidden';
            btn.appendChild(shine);
            shine.addEventListener('animationend', () => shine.remove());
        });
    });

    // Contador numérico nos valores em reais — dá a sensação de saldo
    // "carregando" em tempo real, sem exagero (900ms, ease-out).
    function animarContador(elemento, duracaoMs = 800) {
        const textoOriginal = elemento.textContent.trim();
        const numero = parseFloat(
            textoOriginal.replace(/[^\d,.-]/g, '').replace(/\./g, '').replace(',', '.')
        );
        if (Number.isNaN(numero)) return;

        const prefixo = (textoOriginal.match(/^[^\d-]*/) || [''])[0];
        const inicio = performance.now();

        function passo(agora) {
            const progresso = Math.min((agora - inicio) / duracaoMs, 1);
            const facilitado = 1 - Math.pow(1 - progresso, 3);
            const valorAtual = numero * facilitado;

            const formatado = valorAtual.toLocaleString('pt-BR', {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });
            elemento.textContent = `${prefixo}${formatado}`;

            if (progresso < 1) requestAnimationFrame(passo);
        }
        requestAnimationFrame(passo);
    }

    document.querySelectorAll('[data-contador]').forEach((el) => animarContador(el));

    // Auto-formata o campo de valor do Pix como dinheiro, digitando da direita pra esquerda
    const valorPix = document.querySelector('.pix-amount-input-wrap input');
    if (valorPix) {
        valorPix.addEventListener('input', () => {
            let digitos = valorPix.value.replace(/\D/g, '');
            if (digitos === '') { valorPix.value = ''; return; }
            const numero = parseInt(digitos, 10) / 100;
            valorPix.value = numero.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        });
    }
});