import { api } from "../api.js";
import {
  bindTabs, confirmDialog, emptyState, esc, fmtDate, guestsText, icon, img, money, nightsText,
  openModal, PAYMENT_METHODS, statusBadge, toast, todayISO, withLoading,
} from "../ui.js";
import { openPaymentModal } from "./payment.js";

export async function render({ app }) {
  app.innerHTML = `
  <div class="container section">
    <div class="page-title">
      <h1>Мои бронирования</h1>
      <p class="muted">Все ваши поездки и платежи в одном месте</p>
    </div>
    <div class="tabs" id="tabs">
      <button class="active" data-tab="upcoming">Предстоящие <span class="count" id="c-upcoming"></span></button>
      <button data-tab="past">Прошедшие <span class="count" id="c-past"></span></button>
      <button data-tab="cancelled">Отменённые <span class="count" id="c-cancelled"></span></button>
      <button data-tab="payments">${icon("card", 16)} Платежи</button>
    </div>
    <div data-panel="upcoming" class="bookings-list"></div>
    <div data-panel="past" class="bookings-list" hidden></div>
    <div data-panel="cancelled" class="bookings-list" hidden></div>
    <div data-panel="payments" hidden></div>
  </div>`;

  bindTabs(app);
  await load(app);
}

async function load(app) {
  const [bookings, payments] = await Promise.all([api("/bookings/my"), api("/payments/my")]);
  const today = todayISO();

  const groups = { upcoming: [], past: [], cancelled: [] };
  for (const b of bookings) {
    if (b.status === "cancelled") groups.cancelled.push(b);
    else if (b.status === "completed" || b.check_out <= today) groups.past.push(b);
    else groups.upcoming.push(b);
  }

  const emptyTexts = {
    upcoming: ["Нет предстоящих поездок", "Самое время выбрать отель!", `<a class="btn btn-primary" href="#/search">Найти отель</a>`],
    past: ["Здесь появятся прошедшие поездки", ""],
    cancelled: ["Нет отменённых бронирований", ""],
  };

  for (const [key, list] of Object.entries(groups)) {
    app.querySelector(`#c-${key}`).textContent = list.length || "";
    const panel = app.querySelector(`[data-panel=${key}]`);
    panel.innerHTML = list.length
      ? list.map((b) => bookingCard(b, today)).join("")
      : emptyState("calendar", ...emptyTexts[key]);
  }

  app.querySelector("[data-panel=payments]").innerHTML = payments.length
    ? `<div class="card table-wrap"><table class="table">
        <thead><tr><th>№</th><th>Дата</th><th>Бронь</th><th>Способ</th><th>Сумма</th><th>Статус</th></tr></thead>
        <tbody>${payments.map((p) => `<tr>
          <td class="muted">${esc(p.transaction_id || "#" + p.id)}</td>
          <td>${fmtDate(p.created_at)}</td>
          <td>${p.flight_booking_id ? `✈ билет #${p.flight_booking_id}` : `#${p.booking_id}`}</td>
          <td>${PAYMENT_METHODS[p.method]}</td>
          <td><b>${money(p.amount)}</b></td>
          <td>${statusBadge(p.status, "payment")}</td></tr>`).join("")}
        </tbody></table></div>`
    : emptyState("card", "Платежей пока нет");

  // Кнопки действий
  const find = (id) => bookings.find((b) => b.id === +id);

  app.querySelectorAll("[data-pay]").forEach((btn) =>
    btn.onclick = () => openPaymentModal(find(btn.dataset.pay), () => load(app)));

  app.querySelectorAll("[data-cancel]").forEach((btn) => btn.onclick = async () => {
    const ok = await confirmDialog("Отменить бронирование? Если оно оплачено — деньги вернутся.", { okText: "Отменить бронь", danger: true });
    if (!ok) return;
    try {
      await api(`/bookings/${btn.dataset.cancel}/cancel`, { method: "POST" });
      toast("Бронирование отменено");
      load(app);
    } catch (err) { toast(err.message, "error"); }
  });

  app.querySelectorAll("[data-review]").forEach((btn) =>
    btn.onclick = () => openReviewModal(find(btn.dataset.review), () => load(app)));
}

function bookingCard(b, today) {
  const canPay = b.status === "pending";
  const canCancel = ["pending", "confirmed"].includes(b.status) && b.check_in > today;
  const canReview = ["confirmed", "completed"].includes(b.status) && b.check_out <= today && !b.has_review;

  return `
  <article class="booking-card card">
    <a class="bc-img" href="#/hotel/${b.hotel.id}">${img(b.room.photos[0] || b.hotel.image_url, b.hotel.name)}</a>
    <div class="bc-body">
      <div class="bc-top">
        <div>
          <h3><a href="#/hotel/${b.hotel.id}">${esc(b.hotel.name)}</a></h3>
          <p class="muted small">${icon("pin", 14)} ${esc(b.hotel.city)} · ${esc(b.room.name)}</p>
        </div>
        ${statusBadge(b.status)}
      </div>
      <div class="bc-dates">
        <div><small class="muted">Заезд</small><b>${fmtDate(b.check_in, { day: "numeric", month: "short", weekday: "short" })}</b></div>
        <span class="bc-arrow">${icon("arrow", 18)}</span>
        <div><small class="muted">Выезд</small><b>${fmtDate(b.check_out, { day: "numeric", month: "short", weekday: "short" })}</b></div>
        <div class="bc-meta"><small class="muted">${nightsText(b.nights)} · ${guestsText(b.guests)}</small><b class="price">${money(b.total_price)}</b></div>
      </div>
      <div class="bc-actions">
        ${canPay ? `<button class="btn btn-primary btn-sm" data-pay="${b.id}">${icon("card", 15)} Оплатить</button>` : ""}
        ${canReview ? `<button class="btn btn-dark btn-sm" data-review="${b.id}">${icon("star", 15)} Оставить отзыв</button>` : ""}
        ${b.has_review ? `<span class="chip chip-success">${icon("check", 14)} Отзыв оставлен</span>` : ""}
        ${canCancel ? `<button class="btn btn-ghost btn-sm" data-cancel="${b.id}">Отменить</button>` : ""}
      </div>
    </div>
  </article>`;
}

function openReviewModal(booking, onDone) {
  const { el, close } = openModal({
    title: "Ваш отзыв",
    body: `
    <form id="review-form" class="form">
      <p class="muted">Как вам <b>${esc(booking.hotel.name)}</b>?</p>
      <div class="star-input" id="star-input">
        ${[1, 2, 3, 4, 5].map((n) => `<button type="button" data-star="${n}" aria-label="${n}">${icon("star", 34)}</button>`).join("")}
      </div>
      <div class="field"><label>Комментарий</label>
        <textarea class="input" name="comment" rows="4" maxlength="2000" placeholder="Расскажите о вашем проживании…"></textarea></div>
      <button class="btn btn-primary btn-block" type="submit">Отправить отзыв</button>
    </form>`,
  });

  let rating = 5;
  const stars = el.querySelectorAll("[data-star]");
  const paint = (value) => stars.forEach((s) => s.classList.toggle("on", +s.dataset.star <= value));
  paint(rating);
  stars.forEach((s) => {
    s.onmouseenter = () => paint(+s.dataset.star);
    s.onmouseleave = () => paint(rating);
    s.onclick = () => { rating = +s.dataset.star; paint(rating); };
  });

  const form = el.querySelector("#review-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        await api("/reviews", { method: "POST", body: { booking_id: booking.id, rating, comment: form.elements.comment.value } });
        toast("Спасибо за отзыв!");
        close();
        onDone();
      } catch (err) { toast(err.message, "error"); }
    });
  });
}
