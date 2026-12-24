// токен
async function registerUser() {
    const result = await window.pywebview.api.register(
        document.getElementById("reg_login").value,
        document.getElementById("reg_email").value,
        document.getElementById("reg_password").value,
        document.getElementById("reg_name").value
    );

    showResult(result);
}

async function loginUser() {
    const result = await window.pywebview.api.login(
        document.getElementById("login").value,
        document.getElementById("password").value
    );

    showResult(result);
}

async function checkSession() {
    const result = await window.pywebview.api.check_session();

    if (result.ok) {
        document.getElementById("account").textContent =
            "Вы вошли как: " + result.user.full_name;
    } else {
        document.getElementById("account").textContent =
            "Вы не авторизованы";
    }
}

async function logoutUser() {
    const result = await window.pywebview.api.logout();

    showResult(result);

    document.getElementById("account").textContent =
        "Вы не авторизованы";
}

function showResult(result) {
    document.getElementById("message").textContent =
        result.message || "Неизвестный результат";

    if (result.ok) {
        checkSession();
    }
}

window.addEventListener("pywebviewready", checkSession);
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

  const stars = s.avg_rating ? '★'.repeat(Math.round(s.avg_rating)) : '';
  document.getElementById('space-content').innerHTML = `
    <h1>${s.name}</h1>
    <div class="space-layout">
      <div class="space-main">
        <img src="${s.photo || ''}" alt="${s.name}">
        <div class="about-box">
          <h2>О пространстве</h2>
          <p>${s.description || ''}</p>
          <div class="amenity-chips">
            ${s.amenities.map(a => `<span>${a}</span>`).join('')}
          </div>
        </div>
      </div>
      <aside class="space-side">
        <span class="type-tag">${s.type || s.floor}</span>
        <div class="rating">${stars} ${s.avg_rating || ''}</div>
        <div class="price-big">${s.tariff.rate} ₽ <span>/ ${s.tariff.billing}</span></div>
        <div class="info-line">${s.location}, ${s.address}</div>
        <div class="info-line">${s.metro || ''}</div>
        <a href="/space/${s.space_id}/book" class="btn-primary">Выбрать дату и время</a>
        <a href="/catalog" class="btn-secondary">Вернуться в каталог</a>
      </aside>
    </div>

    <div class="about-box">
      <h2>Отзывы</h2>
      ${s.reviews.length ? s.reviews.map(r => `
        <div class="booking-row">
          <div><b>${r.author}</b> — ${r.rating} ★<br>${r.comment}</div>
          <div class="status">${r.date}</div>
        </div>`).join('') : '<p>Отзывов пока нет.</p>'}
    </div>`;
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
  const saveBtn = document.getElementById('save-profile-btn');
  if (saveBtn) saveBtn.onclick = saveProfile;
}

async function cancelBooking(id) {
  if (!confirm('Отменить бронь?')) return;
  const r = await fetch('/api/cancel/' + id, { method: 'POST' });
  if (r.ok) location.reload();
}

// BOOK: выбор даты/времени 
async function initBookPage() {
  const spaceId = document.getElementById('book-view').dataset.id;
  const grid = document.getElementById('calendar-grid');
  const monthTitle = document.getElementById('month-title');
  const slotsBox = document.getElementById('slots-box');
  const summary = document.getElementById('booking-summary');
  const totalEl = document.getElementById('summary-total');
  const confirmBtn = document.getElementById('confirm-btn');

  let current = new Date();
  let selectedDate = null;
  let selectedHours = [];

  const spaceRes = await fetch('/api/space/' + spaceId);
  const space = await spaceRes.json();
  const rate = space.tariff.rate;
  const billing = space.tariff.billing;

  async function renderCalendar() {
    const year = current.getFullYear();
    const month = current.getMonth();
    monthTitle.textContent = current.toLocaleString('ru-RU', { month: 'long', year: 'numeric' });
    grid.innerHTML = '';

    ['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].forEach(d => {
      const el = document.createElement('div');
      el.className = 'dow';
      el.textContent = d;
      grid.appendChild(el);
    });

    const first = new Date(year, month, 1);
    const startDow = (first.getDay() + 6) % 7;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const today = new Date(); today.setHours(0,0,0,0);

    for (let i = 0; i < startDow; i++) {
      grid.appendChild(document.createElement('div'));
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const dateObj = new Date(year, month, d);
      const el = document.createElement('button');
      el.className = 'calendar-day';
      el.textContent = d;
      if (dateObj < today) { el.classList.add('disabled'); el.disabled = true; }
      if (selectedDate && dateObj.toDateString() === selectedDate.toDateString()) {
        el.classList.add('selected');
      }
      el.onclick = () => {
        selectedDate = dateObj;
        selectedHours = [];
        renderCalendar();
        loadSlots();
      };
      grid.appendChild(el);
    }
  }

  async function loadSlots() {
    if (!selectedDate) { slotsBox.innerHTML = '<p>Выберите дату</p>'; return; }
    const iso = selectedDate.toISOString().slice(0, 10);
    const res = await fetch(`/api/space/${spaceId}/slots?date=${iso}`);
    const data = await res.json();

    slotsBox.innerHTML = '';
    const title = document.createElement('h3');
    title.textContent = selectedDate.toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long' });
    slotsBox.appendChild(title);

    const list = document.createElement('div');
    list.className = 'slots';
    slotsBox.appendChild(list);

    for (let h = 9; h < 21; h++) {
      const start = new Date(selectedDate); start.setHours(h, 0, 0, 0);
      const end = new Date(selectedDate); end.setHours(h + 1, 0, 0, 0);
      const busy = data.busy.some(b => {
        const bs = new Date(b.start), be = new Date(b.end);
        return start < be && end > bs;
      });
      const btn = document.createElement('button');
      btn.className = 'slot' + (busy ? ' busy' : '');
      btn.textContent = `${String(h).padStart(2,'0')}:00`;
      btn.disabled = busy;
      if (selectedHours.includes(h)) btn.classList.add('selected');
      btn.onclick = () => {
        if (selectedHours.includes(h)) selectedHours = selectedHours.filter(x => x !== h);
        else selectedHours.push(h);
        selectedHours.sort((a,b)=>a-b);
        loadSlots();
      };
      list.appendChild(btn);
    }
    updateSummary();
  }

  function updateSummary() {
    if (!selectedDate || !selectedHours.length) {
      summary.textContent = '';
      totalEl.textContent = '0 ₽';
      confirmBtn.disabled = true;
      return;
    }
    const first = Math.min(...selectedHours);
    const last = Math.max(...selectedHours) + 1;
    const hours = last - first;
    const total = billing === 'руб/день' ? rate : hours * rate;
    summary.textContent = `${selectedDate.toLocaleDateString('ru-RU')} ${String(first).padStart(2,'0')}:00–${String(last).padStart(2,'0')}:00 · ${hours} ч`;
    totalEl.textContent = `${total} ₽`;
    confirmBtn.disabled = false;
    confirmBtn.onclick = () => {
      const start = new Date(selectedDate); start.setHours(first, 0, 0, 0);
      const end = new Date(selectedDate); end.setHours(last, 0, 0, 0);
      const cart = JSON.parse(sessionStorage.getItem('cart') || '[]');
      cart.push({
        space_id: parseInt(spaceId),
        space_name: space.name,
        location: space.location,
        rate,
        billing,
        start: start.toISOString(),
        end: end.toISOString(),
        hours,
        total,
      });
      sessionStorage.setItem('cart', JSON.stringify(cart));
      window.location = '/cart';
    };
  }

  document.getElementById('prev-month').onclick = () => { current.setMonth(current.getMonth() - 1); renderCalendar(); };
  document.getElementById('next-month').onclick = () => { current.setMonth(current.getMonth() + 1); renderCalendar(); };

  await renderCalendar();
  await loadSlots();
}

async function saveProfile() {
  const payload = {
    login: document.getElementById('login').value.trim(),
    full_name: document.getElementById('full_name').value.trim(),
    email: document.getElementById('email').value.trim(),
    phone: document.getElementById('phone').value.trim(),
    company: document.getElementById('company').value.trim(),
  };
  const res = await fetch('/api/me', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  const result = document.getElementById('profile-result');
  if (res.ok) {
    result.textContent = 'Сохранено';
    result.style.color = 'var(--accent)';
    document.querySelectorAll('.user-link').forEach(el => el.textContent = data.full_name);
  } else {
    result.textContent = 'Ошибка: ' + (data.detail || 'не удалось сохранить');
    result.style.color = 'var(--error)';
  }
}

// CART
async function initCart() {
  const raw = sessionStorage.getItem('cart');
  const body = document.getElementById('cart-body');
  const totalEl = document.getElementById('cart-total');
  const confirmBtn = document.getElementById('confirm-booking');

  if (!raw) {
    body.innerHTML = '<div class="card"><p>Корзина пуста.</p><a href="/catalog" class="btn-primary">В каталог</a></div>';
    confirmBtn.disabled = true;
    return;
  }
  const cart = JSON.parse(raw);
  if (!Array.isArray(cart) || !cart.length) {
    body.innerHTML = '<div class="card"><p>Корзина пуста.</p><a href="/catalog" class="btn-primary">В каталог</a></div>';
    confirmBtn.disabled = true;
    return;
  }

  const grandTotal = cart.reduce((sum, c) => sum + c.total, 0);

  body.innerHTML = cart.map((c, i) => `
    <div class="card">
      <div class="booking-row">
        <div>
          <b>${c.space_name}</b><br>
          <span class="meta">${c.location}</span>
        </div>
        <button onclick="removeCartItem(${i})">Удалить</button>
      </div>
      <div class="booking-row">
        <div>${new Date(c.start).toLocaleString('ru-RU')} — ${new Date(c.end).toLocaleTimeString('ru-RU', {hour:'2-digit', minute:'2-digit'})} · ${c.hours} ч</div>
        <div>${c.rate} ₽ / ч</div>
      </div>
      <div class="booking-row"><b>Итого</b><b>${c.total} ₽</b></div>
    </div>`).join('');

  totalEl.textContent = grandTotal + ' ₽';

  confirmBtn.onclick = async () => {
    const results = [];
    for (const c of cart) {
      const res = await fetch('/api/book', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ space_id: c.space_id, start: c.start, end: c.end }),
      });
      const data = await res.json();
      if (!res.ok) {
        alert('Ошибка для ' + c.space_name + ': ' + (data.detail || 'не удалось'));
        return;
      }
      results.push({
        number: data.booking_number,
        space_name: c.space_name,
        location: c.location,
        start: c.start,
        end: c.end,
        total: data.total,
      });
    }
    sessionStorage.setItem('last_booking', JSON.stringify(results));
    sessionStorage.removeItem('cart');
    window.location = '/booking/success';
  };
}

function removeCartItem(index) {
  const cart = JSON.parse(sessionStorage.getItem('cart') || '[]');
  cart.splice(index, 1);
  sessionStorage.setItem('cart', JSON.stringify(cart));
  location.reload();
}

// SUCCESS 
function initSuccess() {
  const raw = sessionStorage.getItem('last_booking');
  const box = document.getElementById('success-content');
  if (!raw) { box.innerHTML = '<p>Нет данных о брони.</p>'; return; }
  const list = JSON.parse(raw);
  const arr = Array.isArray(list) ? list : [list];
  box.innerHTML = arr.map(b => `
    <div class="booking-row"><b>Бронь № ${b.number}</b><span class="status-pill confirmed">Подтверждена</span></div>
    <div class="booking-row">${b.space_name} · ${b.location}</div>
    <div class="booking-row">${new Date(b.start).toLocaleString('ru-RU')} — ${new Date(b.end).toLocaleTimeString('ru-RU', {hour:'2-digit', minute:'2-digit'})}</div>
    <div class="booking-row"><b>К оплате</b><b>${b.total} ₽</b></div>
  `).join('<hr style="border:none;border-top:1px solid var(--border);margin:12px 0">');
}

// MY BOOKINGS 
async function initMyBookings() {
  const res = await fetch('/api/me/bookings');
  const data = await res.json();
  const tbody = document.getElementById('bookings-tbody');
  if (!data.bookings.length) {
    tbody.innerHTML = '<tr><td colspan="6">Броней пока нет</td></tr>';
    return;
  }
  tbody.innerHTML = data.bookings.map(b => {
    const pillClass =
      b.status === 'Подтверждена' ? 'confirmed' :
      b.status === 'Ожидает подтверждения' ? 'waiting' :
      b.status === 'Отменена' ? 'cancelled' : 'done';
    const action = b.active
      ? `<button onclick="cancelBooking(${b.id})">Отменить</button>`
      : `<button onclick="openBooking('${b.number}', '', '${b.space}', '${b.start}', '${b.end}', ${b.total}, '${b.status}')">Подробнее</button>`;
    return `<tr>
      <td><b>${b.number}</b></td>
      <td>${b.space}</td>
      <td>${b.start} — ${b.end}</td>
      <td>${b.total} ₽</td>
      <td><span class="status-pill ${pillClass}">${b.status}</span></td>
      <td>${action}</td>
    </tr>`;
  }).join('');
}

//  МЕНЕДЖЕР 
async function initManager() {
  const stats = document.getElementById('mgr-stats');
  const sRes = await fetch('/api/manager/stats');
  if (sRes.ok) {
    const s = await sRes.json();
    stats.innerHTML = `
      <div class="card"><b>${s.today}</b><div class="meta">Брони на сегодня</div></div>
      <div class="card"><b>${s.waiting}</b><div class="meta">Ожидают решения</div></div>
      <div class="card"><b>${s.confirmed}</b><div class="meta">Подтверждены</div></div>`;
  }

  async function load() {
    const status = document.getElementById('mgr-status').value;
    const res = await fetch('/api/manager/bookings?status=' + encodeURIComponent(status));
    const data = await res.json();
    const tbody = document.getElementById('mgr-tbody');
    tbody.innerHTML = data.bookings.length ? data.bookings.map(b => {
      const pill = b.status === 'Подтверждена' ? 'confirmed'
                : b.status === 'Отменена' ? 'cancelled'
                : b.status === 'Завершена' ? 'done' : 'waiting';
      const actions = b.status === 'Ожидает подтверждения'
        ? `<button onclick="confirmBooking(${b.id})">Подтвердить</button>`
        : `<button onclick="openBooking('${b.number}', '${b.client}', '${b.space}', '${b.start}', '${b.end}', ${b.total}, '${b.status}')">Открыть</button>`;
      return `<tr>
        <td><b>${b.number}</b> — ${b.client}</td>
        <td>${b.space} · ${b.location}</td>
        <td>${b.start} — ${b.end}</td>
        <td><span class="status-pill ${pill}">${b.status}</span></td>
        <td>${actions}</td>
      </tr>`;
    }).join('') : '<tr><td colspan="5">Нет броней</td></tr>';
  }

  document.getElementById('mgr-status').addEventListener('input', load);
  load();
}

async function confirmBooking(id) {
  const res = await fetch('/api/admin/confirm/' + id, { method: 'POST' });
  if (res.ok) location.reload();
  else alert('Не удалось подтвердить');
}

//  АДМИН: ОБЗОР 
async function initAdminOverview() {
  const stats = document.getElementById('admin-stats');
  const sRes = await fetch('/api/admin/stats');
  if (sRes.ok) {
    const s = await sRes.json();
    stats.innerHTML = `
      <div class="card"><b>${s.locations}</b><div class="meta">Локации</div></div>
      <div class="card"><b>${s.spaces}</b><div class="meta">Рабочие места</div></div>
      <div class="card"><b>${s.users}</b><div class="meta">Пользователи</div></div>`;
  }

  const uRes = await fetch('/api/admin/users');
  const data = await uRes.json();
  const tbody = document.getElementById('admin-team-tbody');
  tbody.innerHTML = data.users
    .filter(u => u.role === 'администратор' || u.role === 'менеджер')
    .map(u => `<tr>
      <td><b>${u.full_name}</b></td>
      <td>${u.email}</td>
      <td>${u.role}</td>
      <td><span class="status-pill ${u.active ? 'confirmed' : 'cancelled'}">${u.active ? 'Активен' : 'Отключён'}</span></td>
      <td><button onclick="adminUserMenu(${u.id}, '${u.role}')">Редактировать</button></td>
    </tr>`).join('') || '<tr><td colspan="5">Нет сотрудников</td></tr>';
}

// АДМИН: ПОЛЬЗОВАТЕЛИ 
async function initAdminUsers() {
  const res = await fetch('/api/admin/users');
  const data = await res.json();
  const tbody = document.getElementById('admin-users-tbody');
  tbody.innerHTML = data.users.map(u => `
    <tr>
      <td><b>${u.login}</b></td>
      <td>${u.company || '—'}</td>
      <td>${u.full_name}</td>
      <td>${u.email}</td>
      <td>${u.role}</td>
      <td>${u.registered}</td>
      <td><span class="status-pill ${u.active ? 'confirmed' : 'cancelled'}">${u.active ? 'Активен' : 'Отключён'}</span></td>
      <td><button onclick="adminUserMenu(${u.id}, '${u.role}')">…</button></td>
    </tr>`).join('');
}

async function adminUserMenu(id, role) {
  const action = prompt(
    'Действие:\n1 — Сменить роль\n2 — Активировать/отключить\n3 — Удалить',
    '1'
  );
  if (action === '1') {
    const newRole = prompt('Роль: администратор / менеджер / авторизованный клиент', role);
    if (!newRole) return;
    await fetch(`/api/admin/users/${id}/role`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role: newRole }),
    });
    location.reload();
  } else if (action === '2') {
    await fetch(`/api/admin/users/${id}/toggle`, { method: 'POST' });
    location.reload();
  } else if (action === '3') {
    if (!confirm('Удалить пользователя?')) return;
    await fetch(`/api/admin/users/${id}`, { method: 'DELETE' });
    location.reload();
  }
}

//  АДМИН: МЕСТА 
async function initAdminSpaces() {
  const res = await fetch('/api/admin/spaces');
  const data = await res.json();
  const tbody = document.getElementById('admin-spaces-tbody');
  tbody.innerHTML = data.spaces.map(s => `
    <tr>
      <td><b>${s.name}</b></td>
      <td>${s.location}</td>
      <td>${s.type}</td>
      <td>${s.capacity} чел.</td>
      <td>${s.tariff}</td>
      <td><span class="status-pill confirmed">Активно</span></td>
      <td><button onclick="adminSpaceMenu(${s.id})">…</button></td>
    </tr>`).join('');

  document.getElementById('add-space-btn').onclick = async () => {
    const name = prompt('Название места');
    if (!name) return;
    const capacity = prompt('Вместимость', '1') || '1';
    await fetch('/api/admin/spaces', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, capacity }),
    });
    location.reload();
  };
}

async function adminSpaceMenu(id) {
  const action = prompt('Действие для места:\n1 — Редактировать\n2 — Удалить', '1');
  if (action === '1') {
    const name = prompt('Новое название');
    if (!name) return;
    await fetch(`/api/admin/spaces/${id}`, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    location.reload();
  } else if (action === '2') {
    if (!confirm('Удалить место?')) return;
    await fetch(`/api/admin/spaces/${id}`, { method: 'DELETE' });
    location.reload();
  }
}

// АДМИН: БРОНИ 
async function initAdminBookings() {
  const res = await fetch('/api/admin/bookings');
  const data = await res.json();
  const tbody = document.getElementById('admin-bookings-tbody');
  tbody.innerHTML = data.bookings.map(b => {
    const pill = b.status === 'Подтверждена' ? 'confirmed'
              : b.status === 'Отменена' ? 'cancelled'
              : b.status === 'Завершена' ? 'done' : 'waiting';
    return `<tr>
      <td><b>${b.number}</b></td>
      <td>${b.manager || '—'}</td>
      <td>${b.client}</td>
      <td>${b.space} · ${b.location}</td>
      <td>${b.start} — ${b.end}</td>
      <td>${b.total} ₽</td>
      <td><span class="status-pill ${pill}">${b.status}</span></td>
      <td><button onclick="cancelBooking(${b.id})">Отменить</button></td>
    </tr>`;
  }).join('');
}

function openBooking(number, client, space, start, end, total, status) {
  alert(`Бронь ${number}\nКлиент: ${client}\nМесто: ${space}\nВремя: ${start} — ${end}\nСумма: ${total} ₽\nСтатус: ${status}`);
}