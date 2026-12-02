import { api, state } from "../api.js";
import {
  addDays, bindDates, emptyState, esc, fmtDate, formData, guestsText, icon, img, initials, money,
  nightsBetween, nightsText, openModal, plural, ratingBox, ROOM_TYPES, starsHTML, toast, todayISO, withLoading,
} from "../ui.js";
import { openPaymentModal } from "./payment.js";

export async function render({ app, params: [id], query }) {
  const [hotel, reviews] = await Promise.all([api(`/hotels/${id}`), api(`/reviews/hotel/${id}`)]);

  const search = {
    check_in: query.get("check_in") || todayISO(1),
    check_out: query.get("check_out") || addDays(query.get("check_in") || todayISO(1), 2),
    guests: query.get("guests") || 2,
  };

  const amenities = [...new Set(hotel.rooms.flatMap((r) => r.amenities))];

  app.innerHTML = `
  <section class="hotel-hero">
    ${img(hotel.image_url, hotel.name, "hotel-hero-img")}
    <div class="hotel-hero-overlay"></div>
    <div class="container hotel-hero-inner">
      <a href="javascript:history.back()" class="back-link">← Назад</a>
      ${starsHTML(hotel.stars, 16)}
      <h1>${esc(hotel.name)}</h1>
      <p>${icon("pin", 16)} ${esc(hotel.city)}, ${esc(hotel.address)}</p>
    </div>
  </section>

  <div class="container hotel-layout">
    <div class="hotel-main">
      <div class="card">
        <h2>Об отеле</h2>
        <p class="lead">${esc(hotel.description) || "Описание пока не добавлено."}</p>
        ${amenities.length ? `<div class="chips">${amenities.map((a) => `<span class="chip">${icon("check", 14)} ${esc(a)}</span>`).join("")}</div>` : ""}
      </div>

      <div class="card" id="rooms">
        <div class="rooms-head">
          <h2>Номера и цены</h2>
          <form class="avail-form" id="avail-form">
            <label><span>Заезд</span><input class="input" type="date" name="check_in" min="${todayISO()}" value="${search.check_in}"></label>
            <label><span>Выезд</span><input class="input" type="date" name="check_out" min="${addDays(search.check_in, 1)}" value="${search.check_out}"></label>
            <label><span>Гости</span><input class="input" type="number" name="guests" min="1" max="20" value="${esc(search.guests)}"></label>
            <button class="btn btn-dark" type="submit">${icon("search", 16)} Проверить</button>
          </form>
        </div>
        <div id="rooms-list" class="rooms-list"></div>
      </div>

      <div class="card" id="reviews">
        <h2>Отзывы гостей</h2>
        ${reviewsBlock(hotel, reviews)}
      </div>
    </div>

    <aside class="hotel-side">
      <div class="card sticky">
        ${ratingBox(hotel.rating, hotel.reviews_count)}
        <hr>
        <span class="muted small">Цена за ночь от</span>
        <div class="price-xl">${hotel.min_price != null ? money(hotel.min_price) : "—"}</div>
        <a href="#rooms" class="btn btn-primary btn-lg btn-block" id="scroll-rooms">Выбрать номер</a>
        <ul class="side-list">
          <li>${icon("check", 16)} Бесплатная отмена до заезда</li>
          <li>${icon("check", 16)} Оплата картой или в отеле</li>
          <li>${icon("check", 16)} Мгновенное подтверждение</li>
        </ul>
      </div>
    </aside>
  </div>`;

  app.querySelector("#scroll-rooms").onclick = (e) => {
    e.preventDefault();
    app.querySelector("#rooms").scrollIntoView({ behavior: "smooth" });
  };

  const form = app.querySelector("#avail-form");
  bindDates(form);
  form.addEventListener("submit", (e) => { e.preventDefault(); loadRooms(); });

  async function loadRooms() {
    const q = formData(form);
    const list = app.querySelector("#rooms-list");
    list.innerHTML = `<div class="page-loader small"><span class="spinner"></span></div>`;

    let freeIds;
    try {
      const free = await api(`/search/hotels/${hotel.id}/rooms`, { query: q });
      freeIds = new Set(free.map((r) => r.id));
    } catch (err) {
      list.innerHTML = emptyState("calendar", "Проверьте даты", err.message);
      return;
    }

    const nights = nightsBetween(q.check_in, q.check_out);
    list.innerHTML = hotel.rooms.length
      ? hotel.rooms.map((room) => roomCard(room, freeIds.has(room.id), +q.guests, nights)).join("")
      : emptyState("bed", "Номеров пока нет");

    list.querySelectorAll("[data-book]").forEach((btn) => {
      btn.onclick = () => openBookingModal(hotel, hotel.rooms.find((r) => r.id === +btn.dataset.book), q, loadRooms);
    });
  }

  loadRooms();
}

function roomCard(room, isFree, guests, nights) {
  const fits = room.capacity >= guests;
  const available = isFree && fits;
  return `
  <article class="room-card ${available ? "" : "unavailable"}">
    <div class="room-img">${img(room.photos[0], room.name)}</div>
    <div class="room-info">
      <span class="chip chip-soft">${ROOM_TYPES[room.room_type] || room.room_type}</span>
      <h3>${esc(room.name)}</h3>
      <p class="muted small">${icon("users", 14)} до ${guestsText(room.capacity)} · ${esc(room.description)}</p>
      <div class="chips small">${room.amenities.slice(0, 5).map((a) => `<span class="chip chip-line">${esc(a)}</span>`).join("")}</div>
    </div>
    <div class="room-price">
      <span class="muted small">${money(room.price_per_night)} × ${nightsText(nights)}</span>
      <b class="price-lg">${money(room.price_per_night * nights)}</b>
      ${available
        ? `<button class="btn btn-primary" data-book="${room.id}">Забронировать</button>`
        : `<span class="badge badge-danger">${fits ? "Занято на эти даты" : "Не вмещает гостей"}</span>`}
    </div>
  </article>`;
}

function openBookingModal(hotel, room, q, onBooked) {
  if (!state.user) {
    toast("Войдите, чтобы забронировать номер", "error");
    location.hash = "#/login?next=" + encodeURIComponent(`/hotel/${hotel.id}?` + new URLSearchParams(q));
    return;
  }
  const nights = nightsBetween(q.check_in, q.check_out);

  const { el, close } = openModal({
    title: "Подтверждение бронирования",
    body: `
      <div class="booking-preview">
        ${img(room.photos[0] || hotel.image_url, room.name)}
        <div><b>${esc(hotel.name)}</b><p class="muted small">${esc(room.name)} · ${ROOM_TYPES[room.room_type]}</p></div>
      </div>
      <div class="summary">
        <div><span>${icon("calendar", 16)} Заезд</span><b>${fmtDate(q.check_in)}</b></div>
        <div><span>${icon("calendar", 16)} Выезд</span><b>${fmtDate(q.check_out)}</b></div>
        <div><span>${icon("users", 16)} Гости</span><b>${guestsText(+q.guests)}</b></div>
        <div><span>${money(room.price_per_night)} × ${nightsText(nights)}</span><b>${money(room.price_per_night * nights)}</b></div>
        <div class="summary-total"><span>Итого</span><b>${money(room.price_per_night * nights)}</b></div>
      </div>
      <div class="modal-actions">
        <button class="btn btn-ghost" data-cancel>Отмена</button>
        <button class="btn btn-primary" data-confirm>Перейти к оплате ${icon("arrow", 16)}</button>
      </div>`,
  });

  el.querySelector("[data-cancel]").onclick = close;
  el.querySelector("[data-confirm]").onclick = (e) => withLoading(e.currentTarget, async () => {
    try {
      const booking = await api("/bookings", {
        method: "POST",
        body: { room_id: room.id, check_in: q.check_in, check_out: q.check_out, guests: +q.guests },
      });
      close();
      onBooked();
      openPaymentModal(booking);
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

function reviewsBlock(hotel, reviews) {
  if (!reviews.length) {
    return emptyState("message", "Отзывов пока нет", "Отзыв может оставить гость после проживания.");
  }

  const counts = [5, 4, 3, 2, 1].map((n) => reviews.filter((r) => r.rating === n).length);
  const bars = [5, 4, 3, 2, 1].map((n, i) => `
    <div class="bar-row"><span>${n} ${icon("star", 12)}</span>
      <div class="bar"><div style="width:${(counts[i] / reviews.length) * 100}%"></div></div>
      <span class="muted">${counts[i]}</span></div>`).join("");

  return `
  <div class="reviews-summary">
    <div class="big-rating"><b>${hotel.rating.toFixed(1)}</b>${starsHTML(Math.round(hotel.rating), 16)}
      <span class="muted small">${hotel.reviews_count} ${plural(hotel.reviews_count, "отзыв", "отзыва", "отзывов")}</span></div>
    <div class="bars">${bars}</div>
  </div>
  <div class="reviews-list">
    ${reviews.map((r) => `
      <div class="review">
        <div class="review-head">
          <span class="avatar">${esc(initials(r.user_name))}</span>
          <div><b>${esc(r.user_name)}</b><small class="muted">${fmtDate(r.created_at)}</small></div>
          ${starsHTML(r.rating, 14)}
        </div>
        ${r.comment ? `<p>${esc(r.comment)}</p>` : ""}
      </div>`).join("")}
  </div>`;
}
