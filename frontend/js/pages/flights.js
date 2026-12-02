// Авиабилеты: поиск рейсов, бронирование с именами пассажиров, оплата, «Мои билеты».
import { api, state } from "../api.js";
import {
  bindTabs, confirmDialog, emptyState, esc, fmtDate, icon, money, openModal, statusBadge,
  toast, todayISO, withLoading,
} from "../ui.js";
import { openPaymentModal } from "./payment.js";

const time = (iso) => iso.slice(11, 16);
const duration = (m) => `${Math.floor(m / 60)} ч ${String(m % 60).padStart(2, "0")} мин`;

export async function render({ app, query }) {
  const q = {
    from_city: query.get("from") || "",
    to_city: query.get("to") || "",
    date: query.get("date") || "",
    passengers: query.get("passengers") || "1",
  };
  const tab = query.get("tab") === "my" && state.user ? "my" : "search";

  app.innerHTML = `
  <section class="flight-hero">
    <div class="container">
      <h1>${icon("plane", 30)} Авиабилеты</h1>
      <p>Душанбе, Москва, Стамбул, Дубай, Ташкент и другие направления — без комиссий.</p>
      <form class="flight-form" id="flight-form" autocomplete="off">
        <label class="ff-field"><span>Откуда</span>
          <input name="from" list="flight-cities" placeholder="Город вылета" value="${esc(q.from_city)}"></label>
        <button type="button" class="ff-swap" id="swap" title="Поменять местами" aria-label="Поменять местами">${icon("swap", 18)}</button>
        <label class="ff-field"><span>Куда</span>
          <input name="to" list="flight-cities" placeholder="Город прилёта" value="${esc(q.to_city)}"></label>
        <label class="ff-field"><span>Дата вылета</span>
          <input type="date" name="date" min="${todayISO()}" value="${esc(q.date)}"></label>
        <label class="ff-field ff-small"><span>Пассажиры</span>
          <input type="number" name="passengers" min="1" max="9" value="${esc(q.passengers)}"></label>
        <button class="btn btn-primary btn-lg" type="submit">${icon("search", 18)} Найти</button>
        <datalist id="flight-cities"></datalist>
      </form>
    </div>
  </section>

  <div class="container section">
    ${state.user ? `<div class="tabs">
      <button data-tab="search" class="${tab === "search" ? "active" : ""}">${icon("search", 16)} Рейсы</button>
      <button data-tab="my" class="${tab === "my" ? "active" : ""}">${icon("plane", 16)} Мои билеты <span class="count" id="c-my"></span></button>
    </div>` : ""}
    <div data-panel="search" ${tab === "search" ? "" : "hidden"}><div id="results" class="flight-list"></div></div>
    <div data-panel="my" ${tab === "my" ? "" : "hidden"}><div id="my-tickets" class="flight-list"></div></div>
  </div>`;

  const form = app.querySelector("#flight-form");
  api("/flights/cities").then((cities) => {
    app.querySelector("#flight-cities").innerHTML = cities.map((c) => `<option value="${esc(c)}">`).join("");
  }).catch(() => {});

  app.querySelector("#swap").onclick = () => {
    const { from, to } = form.elements;
    [from.value, to.value] = [to.value, from.value];
  };

  form.onsubmit = (e) => {
    e.preventDefault();
    const params = new URLSearchParams();
    for (const key of ["from", "to", "date", "passengers"]) {
      const v = form.elements[key].value.trim();
      if (v && !(key === "passengers" && v === "1")) params.set(key, v);
    }
    location.hash = "#/flights" + (params.toString() ? "?" + params : "");
  };

  if (state.user) bindTabs(app);

  await loadResults(app, q);
  if (state.user) await loadMyTickets(app);
}

// ---------- Результаты поиска ----------
async function loadResults(app, q) {
  const box = app.querySelector("#results");
  const flights = await api("/flights/search", {
    query: { from_city: q.from_city, to_city: q.to_city, date: q.date, passengers: q.passengers },
  });
  const searched = q.from_city || q.to_city || q.date;

  box.innerHTML = `
    <h2 class="flight-list-title">${searched ? `Найдено рейсов: ${flights.length}` : "Ближайшие рейсы"}</h2>
    ${flights.length
      ? flights.map((f) => flightCard(f, +q.passengers)).join("")
      : emptyState("plane", "Рейсов не найдено", "Попробуйте другую дату или уберите дату, чтобы увидеть ближайшие рейсы.")}`;

  box.querySelectorAll("[data-book]").forEach((btn) => btn.onclick = () => {
    const flight = flights.find((f) => f.id === +btn.dataset.book);
    openBookingModal(flight, +q.passengers || 1, app);
  });
}

function flightCard(f, passengers = 1) {
  return `
  <article class="flight-card card">
    <div class="fc-airline">
      <span class="fc-logo">${esc(f.airline.split(" ").map((w) => w[0]).join("").slice(0, 2))}</span>
      <div><b>${esc(f.airline)}</b><small class="muted">${esc(f.flight_number)}</small></div>
    </div>
    <div class="fc-route">
      <div class="fc-point"><b>${time(f.departure_at)}</b><span>${esc(f.from_city)}</span><small class="muted">${esc(f.from_airport)} · ${fmtDate(f.departure_at)}</small></div>
      <div class="fc-line"><small class="muted">${duration(f.duration_minutes)}</small><span class="fc-track">${icon("plane", 16)}</span><small class="muted">прямой</small></div>
      <div class="fc-point right"><b>${time(f.arrival_at)}</b><span>${esc(f.to_city)}</span><small class="muted">${esc(f.to_airport)} · ${fmtDate(f.arrival_at)}</small></div>
    </div>
    <div class="fc-buy">
      <b class="price-lg">${money(f.price)}</b>
      <small class="muted">за пассажира · багаж ${f.baggage_kg} кг</small>
      <small class="${f.seats_left <= 10 ? "fc-few" : "muted"}">${f.seats_left <= 10 ? `Осталось ${f.seats_left} мест` : `${f.seats_left} мест`}</small>
      <button class="btn btn-primary" data-book="${f.id}" ${f.seats_left < passengers ? "disabled" : ""}>Выбрать</button>
    </div>
  </article>`;
}

// ---------- Бронирование ----------
function openBookingModal(flight, passengers, app) {
  if (!state.user) {
    toast("Войдите, чтобы купить билет", "error");
    location.hash = "#/login?next=" + encodeURIComponent("/flights");
    return;
  }

  const nameInputs = (n) => Array.from({ length: n }, (_, i) => `
    <div class="field"><label>Пассажир ${i + 1} — ФИО как в паспорте</label>
      <input class="input" name="name${i}" maxlength="100" required
        value="${i === 0 ? esc(state.user.full_name) : ""}" placeholder="Фамилия Имя"></div>`).join("");

  const { el, close } = openModal({
    title: "Оформление билета",
    body: `
    <div class="pay-summary">
      <div>
        <b>${icon("plane", 16)} ${esc(flight.from_city)} → ${esc(flight.to_city)}</b>
        <p class="muted small">${esc(flight.airline)} ${esc(flight.flight_number)} · ${fmtDate(flight.departure_at)},
          ${time(flight.departure_at)} — ${time(flight.arrival_at)}</p>
      </div>
      <b class="price-lg" id="total">${money(flight.price * passengers)}</b>
    </div>
    <form id="book-form">
      <div class="field"><label>Количество пассажиров</label>
        <input class="input" type="number" name="passengers" min="1" max="${Math.min(9, flight.seats_left)}" value="${passengers}"></div>
      <div id="names">${nameInputs(passengers)}</div>
      <p class="note">${icon("shield", 14)} Билет будет ждать оплаты — оплатить можно сразу или позже в «Мои билеты».</p>
      <button class="btn btn-primary btn-lg btn-block" type="submit">Забронировать</button>
    </form>`,
  });

  const form = el.querySelector("#book-form");
  form.elements.passengers.addEventListener("input", (e) => {
    const n = Math.max(1, Math.min(9, flight.seats_left, +e.target.value || 1));
    const old = [...form.querySelectorAll("[name^=name]")].map((i) => i.value);
    el.querySelector("#names").innerHTML = nameInputs(n);
    form.querySelectorAll("[name^=name]").forEach((input, i) => { if (old[i] !== undefined) input.value = old[i]; });
    el.querySelector("#total").textContent = money(flight.price * n);
  });

  form.onsubmit = async (e) => {
    e.preventDefault();
    const n = +form.elements.passengers.value || 1;
    const names = [...form.querySelectorAll("[name^=name]")].map((i) => i.value.trim());
    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        const booking = await api("/flights/bookings", {
          method: "POST", body: { flight_id: flight.id, passengers: n, passenger_names: names },
        });
        close();
        toast("Билет забронирован");
        openPaymentModal(booking, () => loadMyTickets(app), "flight");
        loadMyTickets(app);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  };
}

// ---------- Мои билеты ----------
async function loadMyTickets(app) {
  const box = app.querySelector("#my-tickets");
  if (!box) return;
  const tickets = await api("/flights/bookings/my");
  // Время рейсов — местное, поэтому сравниваем с местным временем, а не UTC
  const d = new Date();
  const now = new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const active = tickets.filter((t) => t.status !== "cancelled" && t.flight.departure_at.slice(0, 16) > now);
  const counter = app.querySelector("#c-my");
  if (counter) counter.textContent = active.length || "";

  box.innerHTML = tickets.length ? tickets.map((t) => {
    const f = t.flight;
    const upcoming = f.departure_at.slice(0, 16) > now;
    const canCancel = upcoming && (t.status === "pending" || t.status === "confirmed");
    return `
    <article class="ticket card">
      <div class="ticket-main">
        <div class="ticket-head">
          <b>${esc(f.from_city)} ${icon("arrow", 16)} ${esc(f.to_city)}</b>
          ${statusBadge(t.status)}
        </div>
        <p class="muted small">${esc(f.airline)} ${esc(f.flight_number)} · ${fmtDate(f.departure_at)},
          ${time(f.departure_at)} (${esc(f.from_airport)}) — ${time(f.arrival_at)} (${esc(f.to_airport)})</p>
        <p class="small">${icon("users", 14)} ${t.passenger_names.map(esc).join(", ")}</p>
      </div>
      <div class="ticket-side">
        <small class="muted">Билет №${t.id}</small>
        <b class="price-lg">${money(t.total_price)}</b>
        <div class="ticket-actions">
          ${t.status === "pending" && upcoming ? `<button class="btn btn-primary btn-sm" data-pay="${t.id}">Оплатить</button>` : ""}
          ${canCancel ? `<button class="btn btn-sm btn-danger-outline" data-cancel="${t.id}">Отменить</button>` : ""}
        </div>
      </div>
    </article>`;
  }).join("") : emptyState("plane", "Билетов пока нет", "Найдите рейс и забронируйте билет.");

  box.querySelectorAll("[data-pay]").forEach((btn) => btn.onclick = () =>
    openPaymentModal(tickets.find((t) => t.id === +btn.dataset.pay), () => loadMyTickets(app), "flight"));

  box.querySelectorAll("[data-cancel]").forEach((btn) => btn.onclick = async () => {
    if (!await confirmDialog("Отменить билет? Если он оплачен — деньги вернутся.", { okText: "Отменить билет", danger: true })) return;
    try {
      await api(`/flights/bookings/${btn.dataset.cancel}/cancel`, { method: "POST" });
      toast("Билет отменён");
      loadMyTickets(app);
    } catch (err) {
      toast(err.message, "error");
    }
  });
}
