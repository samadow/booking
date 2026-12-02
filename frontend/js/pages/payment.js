// Модальное окно оплаты (используется после бронирования и в "Мои бронирования").
import { api } from "../api.js";
import { esc, fmtDate, icon, money, nightsText, openModal, toast, withLoading } from "../ui.js";

// kind: "hotel" — бронь отеля, "flight" — авиабилет
export function openPaymentModal(booking, onPaid, kind = "hotel") {
  const isFlight = kind === "flight";
  const f = booking.flight;
  const summary = isFlight
    ? `<b>${icon("plane", 16)} ${esc(f.from_city)} → ${esc(f.to_city)}</b>
       <p class="muted small">${esc(f.airline)} ${esc(f.flight_number)} · ${fmtDate(f.departure_at)} ${f.departure_at.slice(11, 16)} · ${booking.passengers} пасс.</p>`
    : `<b>${esc(booking.hotel.name)}</b>
       <p class="muted small">${esc(booking.room.name)} · ${fmtDate(booking.check_in)} — ${fmtDate(booking.check_out)} · ${nightsText(booking.nights)}</p>`;

  const { el, close } = openModal({
    title: isFlight ? "Оплата авиабилета" : "Оплата бронирования",
    body: `
    <div class="pay-summary">
      <div>${summary}</div>
      <b class="price-lg">${money(booking.total_price)}</b>
    </div>

    <form id="pay-form">
      <span class="filter-title">Способ оплаты</span>
      <div class="pay-methods">
        ${method("card", "card", "Карта", "Visa, Mastercard, Humo", true)}
        ${method("paypal", "wallet", "PayPal", "Быстрая оплата")}
        ${isFlight
          ? method("cash", "cash", "В аэропорту", "Оплата на стойке")
          : method("cash", "cash", "При заселении", "Оплата в отеле")}
      </div>

      <div id="card-fields" class="card-fields">
        <div class="field"><label>Номер карты</label>
          <input class="input" name="number" inputmode="numeric" placeholder="4242 4242 4242 4242" maxlength="19"></div>
        <div class="row-2">
          <div class="field"><label>Срок</label><input class="input" name="exp" placeholder="12/28" maxlength="5"></div>
          <div class="field"><label>CVC</label><input class="input" name="cvc" placeholder="123" maxlength="3"></div>
        </div>
      </div>

      <p class="note">${icon("lock", 14)} Демо-режим: реальные деньги не списываются.</p>
      <button class="btn btn-primary btn-lg btn-block" type="submit">${icon("shield", 18)} Оплатить ${money(booking.total_price)}</button>
    </form>`,
  });

  const form = el.querySelector("#pay-form");
  const cardFields = el.querySelector("#card-fields");

  form.querySelectorAll("input[name=method]").forEach((r) =>
    r.addEventListener("change", () => { cardFields.hidden = form.elements.method.value !== "card"; }));

  // Формат номера карты: 4242 4242 ...
  form.elements.number.addEventListener("input", (e) => {
    e.target.value = e.target.value.replace(/\D/g, "").slice(0, 16).replace(/(.{4})/g, "$1 ").trim();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const methodValue = form.elements.method.value;
    if (methodValue === "card" && form.elements.number.value.replace(/\s/g, "").length < 16) {
      toast("Введите номер карты (16 цифр)", "error");
      return;
    }
    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        const target = isFlight ? { flight_booking_id: booking.id } : { booking_id: booking.id };
        const payment = await api("/payments", { method: "POST", body: { ...target, method: methodValue } });
        el.querySelector(".modal-body").innerHTML = `
          <div class="success-view">
            <div class="success-icon">${icon("check", 36)}</div>
            <h3>${isFlight ? "Билет подтверждён!" : "Бронирование подтверждено!"}</h3>
            <p class="muted">${payment.status === "succeeded"
              ? `Оплата прошла успешно. Номер транзакции: <b>${esc(payment.transaction_id)}</b>`
              : isFlight ? "Оплатите билет на стойке авиакомпании в аэропорту." : "Оплатите проживание при заселении в отеле."}</p>
            <a class="btn btn-primary" href="${isFlight ? "#/flights?tab=my" : "#/bookings"}" data-done>${isFlight ? "Мои билеты" : "Мои бронирования"}</a>
          </div>`;
        el.querySelector("[data-done]").onclick = close;
        onPaid?.();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

function method(value, iconName, title, sub, checked = false) {
  return `<label class="pay-method">
    <input type="radio" name="method" value="${value}" ${checked ? "checked" : ""}>
    <span class="pm-box">${icon(iconName, 22)}<b>${title}</b><small>${sub}</small></span>
  </label>`;
}
