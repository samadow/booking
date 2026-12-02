// Админ-панель: статистика, пользователи, отели, бронирования.
import { api, state } from "../api.js";
import {
  bindTabs, confirmDialog, emptyState, esc, fmtDate, icon, money, openModal, ROLES, statusBadge,
  toast, withLoading,
} from "../ui.js";

const STATUS_LABELS = { pending: "Ожидают оплаты", confirmed: "Подтверждены", completed: "Завершены", cancelled: "Отменены" };

export async function render({ app }) {
  const stats = await api("/admin/stats");

  app.innerHTML = `
  <div class="container section">
    <div class="page-title"><h1>Админ-панель</h1><p class="muted">Управление платформой StayHub</p></div>

    <div class="stats-grid">
      ${statCard("users", "Пользователи", stats.users_total, "violet")}
      ${statCard("building", "Отели", stats.hotels_total, "blue")}
      ${statCard("calendar", "Бронирования", stats.bookings_total, "amber")}
      ${statCard("wallet", "Выручка", money(stats.revenue_total), "green")}
    </div>

    <div class="tabs">
      <button class="active" data-tab="overview">${icon("chart", 16)} Обзор</button>
      <button data-tab="users">${icon("users", 16)} Пользователи</button>
      <button data-tab="hotels">${icon("building", 16)} Отели</button>
      <button data-tab="bookings">${icon("calendar", 16)} Бронирования</button>
      <button data-tab="flights">${icon("plane", 16)} Рейсы</button>
      <button data-tab="tickets">${icon("card", 16)} Авиабилеты</button>
    </div>

    <div data-panel="overview">${overview(stats)}</div>
    <div data-panel="users" hidden></div>
    <div data-panel="hotels" hidden></div>
    <div data-panel="bookings" hidden></div>
    <div data-panel="flights" hidden></div>
    <div data-panel="tickets" hidden></div>
  </div>`;

  const loaders = {
    users: loadUsers, hotels: loadHotels, bookings: loadBookings, flights: loadFlights, tickets: loadTickets,
  };
  bindTabs(app, (tab) => {
    const panel = app.querySelector(`[data-panel=${tab}]`);
    if (loaders[tab]) loaders[tab](panel);
  });
}

function statCard(iconName, label, value, tone) {
  return `<div class="stat-card card">
    <span class="stat-icon tone-${tone}">${icon(iconName, 22)}</span>
    <div><small class="muted">${label}</small><b>${value}</b></div>
  </div>`;
}

function overview(s) {
  const max = Math.max(1, ...Object.values(s.bookings_by_status));
  const bars = Object.entries(STATUS_LABELS).map(([key, label]) => {
    const value = s.bookings_by_status[key] || 0;
    return `<div class="hbar"><span>${label}</span>
      <div class="hbar-track"><div class="hbar-fill st-${key}" style="width:${(value / max) * 100}%"></div></div>
      <b>${value}</b></div>`;
  }).join("");

  const roles = Object.entries(ROLES).map(([key, label]) =>
    `<div class="role-stat"><b>${s.users_by_role[key] || 0}</b><small class="muted">${label}</small></div>`).join("");

  return `
  <div class="grid-2">
    <div class="card"><h3>Бронирования по статусам</h3>${bars}</div>
    <div class="card"><h3>Пользователи по ролям</h3><div class="role-stats">${roles}</div>
      <hr><div class="role-stats">
        <div class="role-stat"><b>${s.rooms_total}</b><small class="muted">номеров</small></div>
        <div class="role-stat"><b>${s.reviews_total}</b><small class="muted">отзывов</small></div>
        <div class="role-stat"><b>${s.average_rating || "—"}</b><small class="muted">средняя оценка</small></div>
        <div class="role-stat"><b>${s.flights_total}</b><small class="muted">рейсов</small></div>
        <div class="role-stat"><b>${s.flight_bookings_total}</b><small class="muted">авиабилетов</small></div>
      </div></div>
  </div>
  <div class="card">
    <h3>Топ отелей по бронированиям</h3>
    ${s.top_hotels.length ? `<div class="top-list">${s.top_hotels.map((h, i) => `
      <a class="top-item" href="#/hotel/${h.id}"><span class="top-rank">${i + 1}</span>
        <span><b>${esc(h.name)}</b><small class="muted"> · ${esc(h.city)}</small></span>
        <span class="chip chip-soft">${h.bookings} брон.</span></a>`).join("")}</div>`
      : `<p class="muted">Пока нет данных</p>`}
  </div>`;
}

// ---------- Пользователи ----------
async function loadUsers(panel, search = "") {
  const users = await api("/admin/users", { query: { search } });
  panel.innerHTML = `
  <div class="panel-head"><h2>Пользователи</h2>
    <form id="user-search" class="inline-search">${icon("search", 16)}<input class="input" name="q" placeholder="Имя или email" value="${esc(search)}"></form></div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Пользователь</th><th>Роль</th><th>Регистрация</th><th>Статус</th><th></th></tr></thead>
    <tbody>${users.map((u) => {
      const me = u.id === state.user.id;
      return `<tr>
        <td><b>${esc(u.full_name)}</b><br><small class="muted">${esc(u.email)}</small></td>
        <td><select class="input select-sm" data-role="${u.id}" ${me ? "disabled" : ""}>
          ${Object.entries(ROLES).map(([v, l]) => `<option value="${v}" ${u.role === v ? "selected" : ""}>${l}</option>`).join("")}
        </select></td>
        <td>${fmtDate(u.created_at)}</td>
        <td>${u.is_active ? `<span class="badge badge-success">Активен</span>` : `<span class="badge badge-danger">Заблокирован</span>`}</td>
        <td>${me ? `<span class="muted small">это вы</span>` : `<button class="btn btn-sm ${u.is_active ? "btn-danger-outline" : "btn-ghost"}" data-toggle="${u.id}" data-active="${u.is_active}">
          ${u.is_active ? "Заблокировать" : "Разблокировать"}</button>`}</td></tr>`;
    }).join("")}</tbody></table></div>`;

  panel.querySelector("#user-search").onsubmit = (e) => { e.preventDefault(); loadUsers(panel, e.target.elements.q.value); };

  const update = async (id, body) => {
    try { await api(`/admin/users/${id}`, { method: "PATCH", body }); toast("Сохранено"); }
    catch (err) { toast(err.message, "error"); }
    loadUsers(panel, search);
  };
  panel.querySelectorAll("[data-role]").forEach((s) => s.onchange = () => update(s.dataset.role, { role: s.value }));
  panel.querySelectorAll("[data-toggle]").forEach((b) => b.onclick = () => update(b.dataset.toggle, { is_active: b.dataset.active !== "true" }));
}

// ---------- Отели ----------
async function loadHotels(panel) {
  const hotels = await api("/admin/hotels");
  panel.innerHTML = hotels.length ? `
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Отель</th><th>Город</th><th>Звёзды</th><th>Рейтинг</th><th>Цена от</th><th></th></tr></thead>
    <tbody>${hotels.map((h) => `<tr>
      <td><a href="#/hotel/${h.id}"><b>${esc(h.name)}</b></a></td>
      <td>${esc(h.city)}</td>
      <td>${"★".repeat(h.stars)}</td>
      <td>${h.rating ? h.rating.toFixed(1) : "—"} <small class="muted">(${h.reviews_count})</small></td>
      <td>${h.min_price != null ? money(h.min_price) : "—"}</td>
      <td class="right">
        <a class="icon-btn" href="#/owner/hotel/${h.id}" title="Управлять">${icon("edit", 16)}</a>
        <button class="icon-btn danger" data-delete="${h.id}" data-name="${esc(h.name)}" title="Удалить">${icon("trash", 16)}</button></td></tr>`).join("")}
    </tbody></table></div>` : emptyState("building", "Отелей нет");

  panel.querySelectorAll("[data-delete]").forEach((b) => b.onclick = async () => {
    if (!await confirmDialog(`Удалить «${b.dataset.name}»? Все брони отеля тоже удалятся.`, { okText: "Удалить", danger: true })) return;
    try { await api(`/hotels/${b.dataset.delete}`, { method: "DELETE" }); toast("Отель удалён"); loadHotels(panel); }
    catch (err) { toast(err.message, "error"); }
  });
}

// ---------- Бронирования ----------
async function loadBookings(panel, status = "") {
  const list = await api("/admin/bookings", { query: { status } });
  panel.innerHTML = `
  <div class="panel-head"><h2>Бронирования</h2>
    <select class="input select-sm" id="status-filter">
      <option value="">Все статусы</option>
      ${Object.entries(STATUS_LABELS).map(([v, l]) => `<option value="${v}" ${status === v ? "selected" : ""}>${l}</option>`).join("")}
    </select></div>
  ${list.length ? `<div class="card table-wrap"><table class="table">
    <thead><tr><th>№</th><th>Гость</th><th>Отель / номер</th><th>Даты</th><th>Сумма</th><th>Статус</th></tr></thead>
    <tbody>${list.map((b) => `<tr>
      <td class="muted">#${b.id}</td>
      <td>${esc(b.guest_name)}</td>
      <td><b>${esc(b.hotel.name)}</b><br><small class="muted">${esc(b.room.name)}</small></td>
      <td>${fmtDate(b.check_in)} — ${fmtDate(b.check_out)}</td>
      <td><b>${money(b.total_price)}</b></td>
      <td><select class="input select-sm" data-status="${b.id}">
        ${Object.keys(STATUS_LABELS).map((v) => `<option value="${v}" ${b.status === v ? "selected" : ""}>${STATUS_LABELS[v]}</option>`).join("")}
      </select></td></tr>`).join("")}
    </tbody></table></div>` : emptyState("calendar", "Бронирований нет")}`;

  panel.querySelector("#status-filter").onchange = (e) => loadBookings(panel, e.target.value);
  panel.querySelectorAll("[data-status]").forEach((s) => s.onchange = async () => {
    try { await api(`/admin/bookings/${s.dataset.status}`, { method: "PATCH", body: { status: s.value } }); toast("Статус обновлён"); }
    catch (err) { toast(err.message, "error"); }
  });
}


// ---------- Рейсы ----------
const hhmm = (iso) => iso.slice(11, 16);

async function loadFlights(panel) {
  const flights = await api("/admin/flights");
  panel.innerHTML = `
  <div class="panel-head"><h2>Рейсы <small class="muted">(${flights.length} предстоящих)</small></h2>
    <button class="btn btn-primary" id="add-flight">${icon("plus", 16)} Добавить рейс</button></div>
  ${flights.length ? `<div class="card table-wrap"><table class="table">
    <thead><tr><th>Рейс</th><th>Маршрут</th><th>Вылет — прилёт</th><th>Цена</th><th>Места</th><th></th></tr></thead>
    <tbody>${flights.map((f) => `<tr>
      <td><b>${esc(f.flight_number)}</b><br><small class="muted">${esc(f.airline)}</small></td>
      <td>${esc(f.from_city)} <small class="muted">${esc(f.from_airport)}</small> → ${esc(f.to_city)} <small class="muted">${esc(f.to_airport)}</small></td>
      <td>${fmtDate(f.departure_at)}<br><small class="muted">${hhmm(f.departure_at)} — ${hhmm(f.arrival_at)}</small></td>
      <td><b>${money(f.price)}</b></td>
      <td>${f.seats_left} / ${f.seats_total}</td>
      <td class="right">
        <button class="icon-btn" data-edit="${f.id}" title="Изменить">${icon("edit", 16)}</button>
        <button class="icon-btn danger" data-delete="${f.id}" title="Удалить">${icon("trash", 16)}</button></td></tr>`).join("")}
    </tbody></table></div>` : emptyState("plane", "Рейсов нет", "Добавьте первый рейс.")}`;

  panel.querySelector("#add-flight").onclick = () => flightForm(null, () => loadFlights(panel));
  panel.querySelectorAll("[data-edit]").forEach((b) => b.onclick = () =>
    flightForm(flights.find((f) => f.id === +b.dataset.edit), () => loadFlights(panel)));
  panel.querySelectorAll("[data-delete]").forEach((b) => b.onclick = async () => {
    if (!await confirmDialog("Удалить рейс?", { okText: "Удалить", danger: true })) return;
    try { await api(`/admin/flights/${b.dataset.delete}`, { method: "DELETE" }); toast("Рейс удалён"); loadFlights(panel); }
    catch (err) { toast(err.message, "error"); }
  });
}

// Форма добавления / изменения рейса. Маршрут у существующего рейса не меняется.
function flightForm(flight, onSaved) {
  const v = (key, def = "") => esc(flight ? flight[key] : def);
  const dt = (key) => (flight ? flight[key].slice(0, 16) : "");
  const routeFields = flight ? "" : `
    <div class="row-2">
      <div class="field"><label>Откуда (город)</label><input class="input" name="from_city" required placeholder="Душанбе"></div>
      <div class="field"><label>Код аэропорта</label><input class="input" name="from_airport" required maxlength="3" placeholder="DYU"></div>
    </div>
    <div class="row-2">
      <div class="field"><label>Куда (город)</label><input class="input" name="to_city" required placeholder="Москва"></div>
      <div class="field"><label>Код аэропорта</label><input class="input" name="to_airport" required maxlength="3" placeholder="VKO"></div>
    </div>`;

  const { el, close } = openModal({
    title: flight ? `Рейс ${flight.flight_number}: ${flight.from_city} → ${flight.to_city}` : "Новый рейс",
    body: `<form id="flight-admin-form">
      <div class="row-2">
        <div class="field"><label>Номер рейса</label><input class="input" name="flight_number" required value="${v("flight_number")}" placeholder="SZ 201"></div>
        <div class="field"><label>Авиакомпания</label><input class="input" name="airline" required value="${v("airline")}" placeholder="Somon Air"></div>
      </div>
      ${routeFields}
      <div class="row-2">
        <div class="field"><label>Вылет</label><input class="input" type="datetime-local" name="departure_at" required value="${dt("departure_at")}"></div>
        <div class="field"><label>Прилёт</label><input class="input" type="datetime-local" name="arrival_at" required value="${dt("arrival_at")}"></div>
      </div>
      <div class="row-2">
        <div class="field"><label>Цена за пассажира, $</label><input class="input" type="number" name="price" min="1" step="1" required value="${v("price")}"></div>
        <div class="field"><label>Мест всего</label><input class="input" type="number" name="seats_total" min="1" max="900" required value="${v("seats_total", 150)}"></div>
      </div>
      <div class="field"><label>Багаж, кг</label><input class="input" type="number" name="baggage_kg" min="0" max="50" value="${v("baggage_kg", 20)}"></div>
      <div class="modal-actions"><button class="btn btn-primary" type="submit">${flight ? "Сохранить" : "Добавить рейс"}</button></div>
    </form>`,
  });

  const form = el.querySelector("form");
  form.onsubmit = async (e) => {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(form).entries());
    for (const k of ["price", "seats_total", "baggage_kg"]) body[k] = Number(body[k]);
    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        if (flight) await api(`/admin/flights/${flight.id}`, { method: "PATCH", body });
        else await api("/admin/flights", { method: "POST", body });
        toast(flight ? "Рейс обновлён" : "Рейс добавлен");
        close();
        onSaved();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };
}

// ---------- Авиабилеты ----------
async function loadTickets(panel) {
  const tickets = await api("/admin/flight-bookings");
  panel.innerHTML = tickets.length ? `
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>№</th><th>Покупатель</th><th>Рейс</th><th>Пассажиры</th><th>Сумма</th><th>Статус</th><th></th></tr></thead>
    <tbody>${tickets.map((t) => `<tr>
      <td class="muted">#${t.id}</td>
      <td>${esc(t.guest_name)}</td>
      <td><b>${esc(t.flight.flight_number)}</b> ${esc(t.flight.from_city)} → ${esc(t.flight.to_city)}
        <br><small class="muted">${fmtDate(t.flight.departure_at)}, ${hhmm(t.flight.departure_at)}</small></td>
      <td><small>${t.passenger_names.map(esc).join("<br>")}</small></td>
      <td><b>${money(t.total_price)}</b></td>
      <td>${statusBadge(t.status)}</td>
      <td>${t.status === "pending" || t.status === "confirmed"
        ? `<button class="btn btn-sm btn-danger-outline" data-cancel="${t.id}">Отменить</button>` : ""}</td></tr>`).join("")}
    </tbody></table></div>` : emptyState("plane", "Авиабилетов пока нет");

  panel.querySelectorAll("[data-cancel]").forEach((b) => b.onclick = async () => {
    if (!await confirmDialog("Отменить билет? Оплата будет возвращена.", { okText: "Отменить", danger: true })) return;
    try { await api(`/flights/bookings/${b.dataset.cancel}/cancel`, { method: "POST" }); toast("Билет отменён"); loadTickets(panel); }
    catch (err) { toast(err.message, "error"); }
  });
}
