(() => {
  const form = document.getElementById('gamesSettings');
  const status = document.getElementById('gamesStatus');
  const button = form.querySelector('button[type="submit"]');
  form.addEventListener('submit', async event => {
    event.preventDefault();
    button.disabled = true;
    const calendar = {};
    for (const card of form.querySelectorAll('[data-game]')) {
      calendar[card.dataset.game] = {
        starts_at: card.querySelector('[name="starts_at"]').value,
        ends_at: card.querySelector('[name="ends_at"]').value
      };
    }
    try {
      const res = await fetch('/api/admin/marina/settings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': document.querySelector('meta[name=csrf-token]').content
        },
        body: JSON.stringify({shown: new FormData(form).getAll('shown'), calendar})
      });
      if (res.ok) {
        location.reload();
        return;
      }
      const result = await res.json();
      status.textContent = result.error === 'game_invalid_calendar'
        ? 'Проверьте даты. Закрытие должно быть позже открытия.'
        : 'Расписание не сохранено.';
    } catch {
      status.textContent = 'Соединение прервалось. Повторите отправку.';
    } finally {
      button.disabled = false;
    }
  });
})();
