document.addEventListener('DOMContentLoaded', () => {

    // ---------- Sidebar mobile (mesmo comportamento da FASE 1) ----------
    const sidebar = document.getElementById('sidebar');
    const menuToggle = document.getElementById('menuToggle');
    const overlay = document.getElementById('sidebarOverlay');

    menuToggle?.addEventListener('click', () => {
        sidebar?.classList.toggle('open');
        overlay?.classList.toggle('show');
    });
    overlay?.addEventListener('click', () => {
        sidebar?.classList.remove('open');
        overlay?.classList.remove('show');
    });

    // ---------- Confirmação nativa em ações sensíveis ----------
    // Qualquer <form data-confirm="Mensagem..."> pede confirmação antes de
    // enviar — usado em bloquear cartão, excluir cartão virtual, cancelar
    // Pix, encerrar sessão e bloquear conta.
    document.querySelectorAll('form[data-confirm]').forEach((form) => {
        form.addEventListener('submit', (evento) => {
            const mensagem = form.getAttribute('data-confirm');
            if (mensagem && !window.confirm(mensagem)) {
                evento.preventDefault();
            }
        });
    });

    // ---------- Mostrar/ocultar número e CVV do cartão ----------
    document.querySelectorAll('[data-toggle-secret]').forEach((botao) => {
        botao.addEventListener('click', () => {
            const alvo = document.getElementById(botao.dataset.toggleSecret);
            if (!alvo) return;
            const revelado = alvo.dataset.revelado === '1';
            alvo.textContent = revelado ? alvo.dataset.mascarado : alvo.dataset.real;
            alvo.dataset.revelado = revelado ? '0' : '1';
            const icone = botao.querySelector('i');
            if (icone) {
                icone.classList.toggle('fa-eye', revelado);
                icone.classList.toggle('fa-eye-slash', !revelado);
            }
        });
    });

    // ---------- Auto-formata campos de valor em R$ ----------
    document.querySelectorAll('[data-valor-money]').forEach((campo) => {
        campo.addEventListener('input', () => {
            let digitos = campo.value.replace(/\D/g, '');
            if (digitos === '') { campo.value = ''; return; }
            const numero = parseInt(digitos, 10) / 100;
            campo.value = numero.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        });
        const form = campo.closest('form');
        form?.addEventListener('submit', () => {
            if (campo.value) {
                campo.value = campo.value.replace(/\./g, '').replace(',', '.');
            }
        });
    });

    // ---------- Toggle de tema (envia o form assim que a pessoa escolhe) ----------
    document.querySelectorAll('[data-auto-submit]').forEach((input) => {
        input.addEventListener('change', () => input.closest('form')?.requestSubmit());
    });
});
