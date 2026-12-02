// Кабинет владельца отеля: список отелей, номера, бронирования, настройки.
import { api } from "../api.js";
import {
  bindTabs, confirmDialog, emptyState, esc, fmtDate, formData, guestsText, icon, img, money,
  openModal, ROOM_TYPES, starsHTML, statusBadge, toast, withLoading,
} from "../ui.js";

// ---------- Список отелей ----------
export async function renderDashboard({ app }) {
  const hotels = await api("/hotels/my");

  app.innerHTML = `
  <div class="container section">
    <div class="page-title row">
      <div><h1>Мой бизнес</h1><p class="muted">Управляйте отелями, номерами и бронированиями</p></div>
      <button class="btn btn-primary" id="add-hotel">${icon("plus", 18)} Добавить отель</button>
    </div>
    <div class="owner-grid">
      ${hotels.length ? hotels.map(ownerHotelCard).join("") : ""}
    </div>
    ${hotels.length ? "" : emptyState("building", "У вас пока нет отелей", "Добавьте первый отель — это займёт пару минут.")}
  </div>`;

  app.querySelector("#add-hotel").onclick = () => hotelModal(null, (hotel) => {
    location.hash = `#/owner/hotel/${hotel.id}`;
  });
}

function ownerHotelCard(h) {
  return `
  <article class="card owner-card">
    <div class="oc-img">${img(h.image_url, h.name)}</div>
    <div class="oc-body">
      ${starsHTML(h.stars, 12)}
      <h3>${esc(h.name)}</h3>
      <p class="muted small">${icon("pin", 14)} ${esc(h.city)}</p>
      <div class="oc-stats">
        <div><b>${h.rating ? h.rating.toFixed(1) : "—"}</b><small>рейтинг</small></div>
        <div><b>${h.reviews_count}</b><small>отзывов</small></div>
        <div><b>${h.min_price != null ? money(h.min_price) : "—"}</b><small>от / ночь</small></div>
      </div>
      <div class="oc-actions">
        <a class="btn btn-primary btn-sm" href="#/owner/hotel/${h.id}">${icon("settings", 15)} Управлять</a>
        <a class="btn btn-ghost btn-sm" href="#/hotel/${h.id}">Открыть</a>
      </div>
    </div>
  </article>`;
}

// ---------- Управление одним отелем ----------
export async function renderHotel({ app, params: [id] }) {
  const hotel = await api(`/hotels/${id}`);

  app.innerHTML = `
  <div class="container section">
    <a href="#/owner" class="back-link dark">← Все отели</a>
    <div class="page-title row">
      <div class="title-with-img">
        ${img(hotel.image_url, hotel.name, "title-img")}
        <div><h1>${esc(hotel.name)}</h1><p class="muted">${icon("pin", 14)} ${esc(hotel.city)}, ${esc(hotel.address)}</p></div>
      </div>
      <a class="btn btn-ghost" href="#/hotel/${hotel.id}">Посмотреть как гость</a>
    </div>

    <div class="tabs">
      <button class="active" data-tab="rooms">${icon("bed", 16)} Номера</button>
      <button data-tab="bookings">${icon("calendar", 16)} Бронирования</button>
      <button data-tab="settings">${icon("settings", 16)} Настройки</button>
    </div>

    <div data-panel="rooms">
      <div class="panel-head"><h2>Номера (${hotel.rooms.length})</h2>
        <button class="btn btn-primary btn-sm" id="add-room">${icon("plus", 16)} Добавить номер</button></div>
      <div class="rooms-admin">${hotel.rooms.length ? hotel.rooms.map(roomRow).join("") : emptyState("bed", "Номеров пока нет", "Добавьте номер, чтобы гости могли бронировать.")}</div>
    </div>
    <div data-panel="bookings" hidden><div class="page-loader small"><span class="spinner"></span></div></div>
    <div data-panel="settings" hidden>
      <div class="card"><div id="hotel-settings"></div></div>
      <div class="card danger-zone">
        <div><h3>Удалить отель</h3><p class="muted small">Отель, номера и отзывы будут удалены навсегда.</p></div>
        <button class="btn btn-danger-outline" id="delete-hotel">${icon("trash", 16)} Удалить</button>
      </div>
    </div>
  </div>`;

  const reload = () => renderHotel({ app, params: [id] });

  let bookingsLoaded = false;
  bindTabs(app, async (tab) => {
    if (tab === "bookings" && !bookingsLoaded) {
      bookingsLoaded = true;
      const panel = app.querySelector("[data-panel=bookings]");
      const list = await api(`/bookings/hotel/${id}`);
      panel.innerHTML = list.length ? bookingsTable(list) : emptyState("calendar", "Бронирований пока нет");
    }
  });

  // Номера
  app.querySelector("#add-room").onclick = () => roomModal(hotel.id, null, reload);
  app.querySelectorAll("[data-edit-room]").forEach((btn) => btn.onclick = () =>
    roomModal(hotel.id, hotel.rooms.find((r) => r.id === +btn.dataset.editRoom), reload));
  app.querySelectorAll("[data-delete-room]").forEach((btn) => btn.onclick = async () => {
    if (!await confirmDialog("Удалить этот номер?", { okText: "Удалить", danger: true })) return;
    try {
      await api(`/rooms/${btn.dataset.deleteRoom}`, { method: "DELETE" });
      toast("Номер удалён");
      reload();
    } catch (err) { toast(err.message, "error"); }
  });

  // Настройки
  const settings = app.querySelector("#hotel-settings");
  settings.innerHTML = `<h2>Информация об отеле</h2>${hotelFormHTML(hotel)}`;
  bindHotelForm(settings.querySelector("form"), hotel, () => { toast("Сохранено"); reload(); });

  app.querySelector("#delete-hotel").onclick = async () => {
    if (!await confirmDialog(`Удалить «${hotel.name}» навсегда?`, { okText: "Удалить", danger: true })) return;
    try {
      await api(`/hotels/${hotel.id}`, { method: "DELETE" });
      toast("Отель удалён");
      location.hash = "#/owner";
    } catch (err) { toast(err.message, "error"); }
  };
}

function roomRow(r) {
  return `
  <div class="card room-row">
    ${img(r.photos[0], r.name, "rr-img")}
    <div class="rr-info">
      <b>${esc(r.name)}</b>
      <span class="muted small">${ROOM_TYPES[r.room_type]} · ${icon("users", 13)} ${guestsText(r.capacity)} · ${r.amenities.length} удобств</span>
    </div>
    <b class="price">${money(r.price_per_night)}<small class="muted"> / ночь</small></b>
    <div class="rr-actions">
      <button class="icon-btn" data-edit-room="${r.id}" title="Изменить">${icon("edit", 17)}</button>
      <button class="icon-btn danger" data-delete-room="${r.id}" title="Удалить">${icon("trash", 17)}</button>
    </div>
  </div>`;
}

function bookingsTable(list) {
  return `<div class="card table-wrap"><table class="table">
    <thead><tr><th>№</th><th>Гость</th><th>Номер</th><th>Даты</th><th>Гости</th><th>Сумма</th><th>Статус</th></tr></thead>
    <tbody>${list.map((b) => `<tr>
      <td class="muted">#${b.id}</td>
      <td><b>${esc(b.guest_name)}</b></td>
      <td>${esc(b.room.name)}</td>
      <td>${fmtDate(b.check_in)} — ${fmtDate(b.check_out)}</td>
      <td>${b.guests}</td>
      <td><b>${money(b.total_price)}</b></td>
      <td>${statusBadge(b.status)}</td></tr>`).join("")}
    </tbody></table></div>`;
}

// ---------- Формы отеля ----------
function hotelFormHTML(h = {}) {
  return `
  <form class="form">
    <div class="row-2">
      <div class="field"><label>Название</label><input class="input" name="name" required minlength="2" value="${esc(h.name || "")}"></div>
      <div class="field"><label>Звёзды</label><select class="input" name="stars">
        ${[1, 2, 3, 4, 5].map((s) => `<option value="${s}" ${(h.stars || 3) === s ? "selected" : ""}>${"★".repeat(s)}</option>`).join("")}
      </select></div>
    </div>
    <div class="row-2">
      <div class="field"><label>Город</label><input class="input" name="city" required minlength="2" value="${esc(h.city || "")}"></div>
      <div class="field"><label>Адрес</label><input class="input" name="address" required minlength="2" value="${esc(h.address || "")}"></div>
    </div>
    <div class="field"><label>Ссылка на фото</label><input class="input" name="image_url" type="url" placeholder="https://..." value="${esc(h.image_url || "")}"></div>
    <div class="field"><label>Описание</label><textarea class="input" name="description" rows="4">${esc(h.description || "")}</textarea></div>
    <button class="btn btn-primary" type="submit">${h.id ? "Сохранить изменения" : "Создать отель"}</button>
  </form>`;
}

function bindHotelForm(form, hotel, onSaved) {
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = formData(form);
    data.stars = +data.stars;
    data.image_url = data.image_url || null;

    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        const saved = hotel
          ? await api(`/hotels/${hotel.id}`, { method: "PATCH", body: data })
          : await api("/hotels", { method: "POST", body: data });
        onSaved(saved);
      } catch (err) { toast(err.message, "error"); }
    });
  });
}

function hotelModal(hotel, onSaved) {
  const { el, close } = openModal({ title: "Новый отель", body: hotelFormHTML(hotel || {}), size: "modal-lg" });
  bindHotelForm(el.querySelector("form"), hotel, (saved) => {
    close();
    toast("Отель создан! Теперь добавьте номера.");
    onSaved(saved);
  });
}

// ---------- Форма номера ----------
function roomModal(hotelId, room, onSaved) {
  const r = room || {};
  const { el, close } = openModal({
    title: room ? "Изменить номер" : "Новый номер",
    size: "modal-lg",
    body: `
    <form class="form">
      <div class="row-2">
        <div class="field"><label>Название</label><input class="input" name="name" required minlength="2" value="${esc(r.name || "")}" placeholder="Стандарт с видом на город"></div>
        <div class="field"><label>Тип номера</label><select class="input" name="room_type">
          ${Object.entries(ROOM_TYPES).map(([v, l]) => `<option value="${v}" ${r.room_type === v ? "selected" : ""}>${l}</option>`).join("")}
        </select></div>
      </div>
      <div class="row-2">
        <div class="field"><label>Цена за ночь, $</label><input class="input" type="number" min="1" step="0.01" name="price_per_night" required value="${r.price_per_night || ""}"></div>
        <div class="field"><label>Вместимость (гостей)</label><input class="input" type="number" min="1" max="20" name="capacity" required value="${r.capacity || 2}"></div>
      </div>
      <div class="field"><label>Описание</label><textarea class="input" name="description" rows="2">${esc(r.description || "")}</textarea></div>
      <div class="field"><label>Удобства <span class="muted">(через запятую)</span></label>
        <input class="input" name="amenities" value="${esc((r.amenities || []).join(", "))}" placeholder="Wi-Fi, Кондиционер, Мини-бар"></div>
      <div class="field"><label>Фотографии <span class="muted">(по одной ссылке в строке)</span></label>
        <textarea class="input" name="photos" rows="3" placeholder="https://...">${esc((r.photos || []).join("\n"))}</textarea></div>
      <button class="btn btn-primary" type="submit">${room ? "Сохранить" : "Добавить номер"}</button>
    </form>`,
  });

  const form = el.querySelector("form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = formData(form);
    const body = {
      ...d,
      price_per_night: +d.price_per_night,
      capacity: +d.capacity,
      amenities: d.amenities.split(",").map((s) => s.trim()).filter(Boolean),
      photos: d.photos.split("\n").map((s) => s.trim()).filter(Boolean),
    };
    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        if (room) await api(`/rooms/${room.id}`, { method: "PATCH", body });
        else await api(`/hotels/${hotelId}/rooms`, { method: "POST", body });
        toast(room ? "Номер обновлён" : "Номер добавлен");
        close();
        onSaved();
      } catch (err) { toast(err.message, "error"); }
    });
  });
}
