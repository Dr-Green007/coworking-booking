//КАТАЛОГ
async function initCatalog() {
  const cards = document.getElementById('cards');
  const search = document.getElementById('search');
  const type = document.getElementById('type');
  const amenity = document.getElementById('amenity');
  const sort = document.getElementById('sort');

  async function load() {
    const params = new URLSearchParams({
      q: search.value.trim(),
      type_: type.value,
      amenity: amenity.value,
      sort: sort.value,
    });
    const res = await fetch('/api/spaces?' + params);
    const data = await res.json();
    cards.innerHTML = '';
    if (!data.spaces.length) {
      cards.innerHTML = '<p>Ничего не найдено.</p>';
      return;
    }
    data.spaces.forEach(s => {
      const el = document.createElement('div');
      el.className = 'card space-card';
      el.innerHTML = `
        <img src="${s.photo || ''}" alt="${s.name}">
        <div class="body">
          <h3>${s.name}</h3>
          <div class="meta">${s.type} · ${s.location}</div>
          <div class="meta">Вместимость: ${s.capacity} чел.</div>
          <div class="price">${s.rate} ₽ ${s.billing}</div>
          <a href="/space/${s.space_id}" class="btn-primary">Подробнее</a>
        </div>`;
      cards.appendChild(el);
    });
  }

  [search, type, amenity, sort].forEach(el => el.addEventListener('input', load));
  load();
}

//СТРАНИЦА МЕСТА
async function initSpace() {
  const view = document.getElementById('space-view');
  const id = view.dataset.id;
  const res = await fetch('/api/space/' + id);
  if (!res.ok) { view.innerHTML = '<p>Не найдено</p>'; return; }
  const s = await res.json();

  document.getElementById('space-content').innerHTML = `
    <div class="card">
      <img src="${s.photo || ''}" style="width:100%;max-height:360px;object-fit:cover;border-radius:12px;">
      <h1 style="margin-top:16px">${s.name}</h1>
      <p>${s.description || ''}</p>
      <p><b>Локация:</b> ${s.location}, ${s.address}</p>
      <p><b>Метро:</b> ${s.metro || '—'} · <b>Этаж/зона:</b> ${s.floor}</p>
      <p><b>Вместимость:</b> ${s.capacity} чел.</p>
      <p><b>Тариф:</b> ${s.tariff.name} — ${s.tariff.rate} ₽ ${s.tariff.billing}</p>
      <p><b>Удобства:</b> ${s.amenities.join(', ')}</p>
      <p><b>Рейтинг:</b> ${s.avg_rating ? s.avg_rating + ' ★' : 'нет отзывов'}</p>
    </div>

    <div class="card">
      <h2>Отзывы</h2>
      ${s.reviews.length ? s.reviews.map(r => `
        <div class="booking-row">
          <div><b>${r.author}</b> — ${r.rating} ★<br>${r.comment}</div>
          <div class="status">${r.date}</div>
        </div>`).join('') : '<p>Отзывов пока нет.</p>'}
    </div>`;

  const section = document.getElementById('booking-section');
  section.hidden = false;

  const start = document.getElementById('start');
  const end = document.getElementById('end');
  const preview = document.getElementById('price-preview');

  function calc() {
    if (!start.value || !end.value) return;
    const hours = (new Date(end.value) - new Date(start.value)) / 3600000;
    if (hours <= 0) { preview.textContent = 'Некорректный интервал'; return; }
    const amount = s.tariff.billing === 'руб/день' ? s.tariff.rate : hours * s.tariff.rate;
    preview.textContent = `Итого: ${amount.toFixed(2)} ₽ (${hours.toFixed(1)} ч)`;
  }
  start.addEventListener('input', calc);
  end.addEventListener('input', calc);

  document.getElementById('book-btn').addEventListener('click', async () => {
    if (!start.value || !end.value) return;
    const r = await fetch('/api/book', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        space_id: parseInt(id),
        start: start.value,
        end: end.value,
      }),
    });
    const data = await r.json();
    document.getElementById('book-result').textContent =
      r.ok ? `Бронь создана: ${data.booking_number} на сумму ${data.total} ₽`
           : `Ошибка: ${data.detail || 'не удалось забронировать'}`;
  });
}

// ЛК
async function initProfile() {
  const bRes = await fetch('/api/me/bookings');
  if (bRes.ok) {
    const data = await bRes.json();
    const box = document.getElementById('bookings-list');
    box.innerHTML = data.bookings.length ? data.bookings.map(b => `
      <div class="booking-row">
        <div>
          <b>${b.number}</b> — ${b.space}<br>
          ${b.start} → ${b.end} · ${b.total} ₽
        </div>
        <div>
          <span class="status ${b.status === 'Отменена' ? 'cancelled' : ''}">${b.status}</span>
          ${b.active ? `<button onclick="cancelBooking(${b.id})">Отменить</button>` : ''}
        </div>
      </div>`).join('') : '<p>Броней пока нет.</p>';
  }

  const rRes = await fetch('/api/me/reviews');
  if (rRes.ok) {
    const data = await rRes.json();
    document.getElementById('reviews-list').innerHTML = data.reviews.length
      ? data.reviews.map(r => `
        <div class="booking-row">
          <div><b>${r.space}</b> — ${r.rating} ★<br>${r.comment}</div>
          <div class="status">${r.date}</div>
        </div>`).join('')
      : '<p>Отзывов пока нет.</p>';
  }
}

async function cancelBooking(id) {
  if (!confirm('Отменить бронь?')) return;
  const r = await fetch('/api/cancel/' + id, { method: 'POST' });
  if (r.ok) location.reload();
}