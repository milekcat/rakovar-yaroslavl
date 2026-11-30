(() => {
  const csrf = document.querySelector('meta[name=csrf-token]').content;
  const form = document.querySelector('#gift-form form');
  const errors = {
    amount_mismatch: 'Полученная сумма отличается от номинала.',
    payment_reference_used: 'Платёжный документ уже проведён.',
    gift_code_unavailable: 'Этот код недоступен. Проверьте его или обратитесь в магазин.',
    gift_invalid_code: 'Проверьте код сертификата.',
    gift_purchase_closed: 'Заявка уже обработана. Обновите страницу.'
  };
  for (const option of document.querySelectorAll('[data-gift-rub]')) {
    option.addEventListener('click', () => {
      if (form) form.elements.amount_rub.value = option.dataset.giftRub;
    });
  }
  for (const operation of document.querySelectorAll('[data-gift-endpoint]')) {
    const submit = operation.querySelector('button[type=submit]');
    const status = operation.querySelector('[data-gift-status]');
    let previous = '', key = '';
    operation.addEventListener('submit', async event => {
      event.preventDefault();
      if (submit.disabled) return;
      submit.disabled = true;
      status.textContent = 'Сохраняем…';
      const data = Object.fromEntries(new FormData(operation));
      if (data.amount_rub) data.amount_rub = Number(data.amount_rub);
      if (operation.dataset.amountMinor) {
        data.amount_minor = Number(operation.dataset.amountMinor);
        data.confirmed = data.confirmed === 'on';
      }
      const body = JSON.stringify(data);
      if (body !== previous || !key) {
        previous = body;
        key = Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2,'0')).join('');
      }
      try {
        const response = await fetch(operation.dataset.giftEndpoint, {
          method: 'POST', headers: {'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':key}, body
        });
        const result = await response.json();
        if (!response.ok) {
          status.textContent = errors[result.error] || 'Действие недоступно. Проверьте данные и повторите.';
        } else if (result.url) {
          location.assign(result.url);
        } else {
          location.reload();
        }
      } catch {
        status.textContent = 'Связь прервалась. Повторите отправку.';
      } finally {
        submit.disabled = false;
      }
    });
  }
  document.getElementById('gift-copy')?.addEventListener('click', async event => {
    try {
      await navigator.clipboard.writeText(document.getElementById('gift-code').textContent);
      event.target.textContent = 'Код скопирован';
    } catch {
      event.target.textContent = 'Скопируйте код из карточки';
    }
  });
  document.getElementById('gift-print')?.addEventListener('click', () => window.print());
})();
