// Общие помощники интерфейса: иконки, форматирование, тосты, модальные окна.

// ---------- Безопасность: экранируем всё, что пришло от пользователя ----------
export function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

// ---------- Иконки (inline SVG) ----------
const ICONS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  pin: '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
  calendar: '<rect x="3" y="4.5" width="18" height="16" rx="2"/><path d="M16 2.5v4M8 2.5v4M3 10h18"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5a6 6 0 0 1 3.5 5.5"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  star: '<path d="M12 2.8l2.8 5.8 6.3.9-4.6 4.4 1.1 6.3L12 17.2l-5.6 3 1.1-6.3L2.9 9.5l6.3-.9z"/>',
  bed: '<path d="M3 18V6M3 13h18v5M21 13a3 3 0 0 0-3-3h-8v3"/><circle cx="6.5" cy="10.5" r="1.8"/>',
  building: '<rect x="4" y="3" width="16" height="18" rx="1.5"/><path d="M9 7h1M14 7h1M9 11h1M14 11h1M9 15h1M14 15h1M10 21v-3h4v3"/>',
  logout: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>',
  chart: '<path d="M4 20V11M10 20V4M16 20v-6M2 20h20"/>',
  card: '<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M2.5 10h19M6 15h4"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4"/>',
  wifi: '<path d="M2 8.5a15 15 0 0 1 20 0M5 12a10 10 0 0 1 14 0M8.5 15.5a5 5 0 0 1 7 0"/><circle cx="12" cy="19" r="1"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  plane: '<path d="M10.5 21l2-1.5V14l8 3v-2l-8-5V4.5a1.5 1.5 0 0 0-3 0V10l-8 5v2l8-3v5.5l2 1.5"/>',
  swap: '<path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
  shield: '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  wallet: '<path d="M3 7a2 2 0 0 1 2-2h13v4"/><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M16 13.5h2"/>',
  cash: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 9.5v5M18 9.5v5"/>',
  sparkle: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  message: '<path d="M4 5h16v11H8l-4 4z"/>',
};

export function icon(name, size = 18, cls = "") {
  const filled = name === "star";
  return `<svg class="icon ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="${filled ? 0 : 1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;
}

// ---------- Форматирование ----------
const moneyFmt = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
export const money = (v) => moneyFmt.format(Number(v || 0));

export function fmtDate(iso, opts = { day: "numeric", month: "short", year: "numeric" }) {
  if (!iso) return "";
  const d = new Date(String(iso).length === 10 ? iso + "T00:00:00" : iso);
  return d.toLocaleDateString("ru-RU", opts);
}

export function todayISO(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

export function addDays(iso, days) {
  const d = new Date(iso + "T00:00:00");
  d.setDate(d.getDate() + days);
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

export function nightsBetween(a, b) {
  if (!a || !b) return 0;
  return Math.round((new Date(b) - new Date(a)) / 86400000);
}

export function plural(n, one, few, many) {
  const n10 = n % 10, n100 = n % 100;
  if (n10 === 1 && n100 !== 11) return one;
  if (n10 >= 2 && n10 <= 4 && (n100 < 10 || n100 >= 20)) return few;
  return many;
}
export const nightsText = (n) => `${n} ${plural(n, "ночь", "ночи", "ночей")}`;
export const guestsText = (n) => `${n} ${plural(n, "гость", "гостя", "гостей")}`;

export function initials(name) {
  return String(name || "?").split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

// ---------- Справочники ----------
export const ROOM_TYPES = {
  single: "Одноместный", double: "Двухместный", twin: "Две кровати",
  suite: "Люкс", family: "Семейный", deluxe: "Делюкс",
};

export const ROLES = { customer: "Гость", hotel_owner: "Владелец отеля", admin: "Администратор" };

const BOOKING_STATUS = {
  pending: ["Ожидает оплаты", "warning"],
  confirmed: ["Подтверждено", "success"],
  completed: ["Завершено", "info"],
  cancelled: ["Отменено", "danger"],
};
const PAYMENT_STATUS = {
  pending: ["Ожидает", "warning"],
  succeeded: ["Оплачено", "success"],
  failed: ["Отклонён", "danger"],
  refunded: ["Возвращён", "info"],
};
export const PAYMENT_METHODS = { card: "Банковская карта", paypal: "PayPal", cash: "При заселении" };

export function statusBadge(status, kind = "booking") {
  const map = kind === "payment" ? PAYMENT_STATUS : BOOKING_STATUS;
  const [label, tone] = map[status] || [status, "muted"];
  return `<span class="badge badge-${tone}">${esc(label)}</span>`;
}

// ---------- Рейтинг и звёзды ----------
export function ratingLabel(r) {
  if (!r) return "Нет отзывов";
  if (r >= 4.5) return "Превосходно";
  if (r >= 4) return "Очень хорошо";
  if (r >= 3) return "Хорошо";
  return "Неплохо";
}

export function starsHTML(count, size = 14) {
  return `<span class="stars">${Array.from({ length: 5 }, (_, i) =>
    icon("star", size, i < count ? "on" : "off")).join("")}</span>`;
}

export function ratingBox(rating, count) {
  return `<div class="rating-box">
    <span class="rating-num">${rating ? Number(rating).toFixed(1) : "—"}</span>
    <span class="rating-text"><b>${ratingLabel(rating)}</b><small>${count} ${plural(count, "отзыв", "отзыва", "отзывов")}</small></span>
  </div>`;
}

// ---------- Картинки ----------
export function img(src, alt = "", cls = "") {
  return `<img class="${cls}" src="${esc(src || "")}" alt="${esc(alt)}" loading="lazy">`;
}

// ---------- Карточка отеля ----------
export function hotelCard(h, qs = "") {
  return `
  <a class="hotel-card" href="#/hotel/${h.id}${qs}">
    <div class="hc-img">
      ${img(h.image_url, h.name)}
      ${h.rating ? `<span class="hc-rating">${icon("star", 13)} ${Number(h.rating).toFixed(1)}</span>` : ""}
    </div>
    <div class="hc-body">
      ${starsHTML(h.stars, 12)}
      <h3>${esc(h.name)}</h3>
      <p class="muted small">${icon("pin", 14)} ${esc(h.city)}</p>
      <div class="hc-foot">
        <span class="small muted">${h.min_price != null ? `от <b class="price">${money(h.min_price)}</b> / ночь` : "Нет номеров"}</span>
        <span class="chip chip-soft">${ratingLabel(h.rating)}</span>
      </div>
    </div>
  </a>`;
}

// ---------- Форма поиска (главная + страница поиска) ----------
export function searchForm(values = {}, compact = false) {
  const checkIn = values.check_in || todayISO(1);
  const checkOut = values.check_out || addDays(checkIn, 2);
  return `
  <form class="search-form ${compact ? "compact" : ""}" autocomplete="off">
    <label class="sf-field sf-city">${icon("pin", 20)}
      <span class="sf-text"><span class="sf-label">Куда едем?</span>
      <input name="city" placeholder="Город или курорт" value="${esc(values.city || "")}" list="city-list"></span>
    </label>
    <label class="sf-field">${icon("calendar", 20)}
      <span class="sf-text"><span class="sf-label">Заезд</span>
      <input type="date" name="check_in" min="${todayISO()}" value="${checkIn}" required></span>
    </label>
    <label class="sf-field">${icon("calendar", 20)}
      <span class="sf-text"><span class="sf-label">Выезд</span>
      <input type="date" name="check_out" min="${addDays(checkIn, 1)}" value="${checkOut}" required></span>
    </label>
    <label class="sf-field sf-guests">${icon("users", 20)}
      <span class="sf-text"><span class="sf-label">Гости</span>
      <input type="number" name="guests" min="1" max="20" value="${esc(values.guests || 2)}"></span>
    </label>
    <button class="btn btn-primary btn-lg sf-btn" type="submit">${icon("search", 18)} <span>Найти</span></button>
    <datalist id="city-list"></datalist>
  </form>`;
}

/** Связывает даты (выезд всегда позже заезда). Работает для любой формы с check_in/check_out. */
export function bindDates(form) {
  const ci = form.elements.check_in, co = form.elements.check_out;
  ci.addEventListener("change", () => {
    co.min = addDays(ci.value, 1);
    if (!co.value || co.value <= ci.value) co.value = addDays(ci.value, 1);
  });
}

export function bindSearchForm(form, extra = {}) {
  bindDates(form);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const params = new URLSearchParams({ ...extra, ...formData(form) });
    [...params.keys()].forEach((k) => { if (!params.get(k)) params.delete(k); });
    location.hash = "#/search?" + params;
  });
}

// ---------- Формы ----------
export function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

export async function withLoading(button, fn) {
  const html = button.innerHTML;
  button.disabled = true;
  button.innerHTML = `<span class="spinner"></span>`;
  try { return await fn(); }
  finally { button.disabled = false; button.innerHTML = html; }
}

// ---------- Заглушки ----------
export const loader = () => `<div class="page-loader"><span class="spinner big"></span></div>`;

export function emptyState(iconName, title, text = "", action = "") {
  return `<div class="empty">
    <div class="empty-icon">${icon(iconName, 30)}</div>
    <h3>${esc(title)}</h3>
    ${text ? `<p class="muted">${esc(text)}</p>` : ""}
    ${action}
  </div>`;
}

export function skeletonCards(n = 3) {
  return Array.from({ length: n }, () => `<div class="skeleton-card"><div class="sk sk-img"></div><div class="sk sk-line"></div><div class="sk sk-line short"></div></div>`).join("");
}

// ---------- Тосты ----------
export function toast(message, type = "success") {
  const box = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;
  el.innerHTML = `${icon(type === "error" ? "x" : "check", 16)}<span>${esc(message)}</span>`;
  box.appendChild(el);
  setTimeout(() => el.classList.add("hide"), 3200);
  setTimeout(() => el.remove(), 3600);
}

// ---------- Модальные окна ----------
export function openModal({ title = "", body = "", size = "" }) {
  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.innerHTML = `
    <div class="modal ${size}" role="dialog" aria-modal="true">
      <div class="modal-head">
        <h3>${esc(title)}</h3>
        <button class="icon-btn" data-close aria-label="Закрыть">${icon("x", 18)}</button>
      </div>
      <div class="modal-body">${body}</div>
    </div>`;

  const close = () => {
    overlay.classList.add("closing");
    document.removeEventListener("keydown", onKey);
    setTimeout(() => overlay.remove(), 180);
  };
  const onKey = (e) => { if (e.key === "Escape") close(); };

  overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
  overlay.querySelector("[data-close]").addEventListener("click", close);
  document.addEventListener("keydown", onKey);
  document.body.appendChild(overlay);
  return { el: overlay.querySelector(".modal"), close };
}

export function confirmDialog(text, { okText = "Подтвердить", danger = false } = {}) {
  return new Promise((resolve) => {
    const { el, close } = openModal({
      title: "Подтверждение",
      size: "modal-sm",
      body: `<p>${esc(text)}</p>
        <div class="modal-actions">
          <button class="btn btn-ghost" data-no>Отмена</button>
          <button class="btn ${danger ? "btn-danger" : "btn-primary"}" data-yes>${esc(okText)}</button>
        </div>`,
    });
    el.querySelector("[data-no]").onclick = () => { close(); resolve(false); };
    el.querySelector("[data-yes]").onclick = () => { close(); resolve(true); };
  });
}

// Вкладки: <div class="tabs"><button data-tab="a">..</button></div> + <div data-panel="a">
export function bindTabs(root, onChange) {
  const buttons = root.querySelectorAll("[data-tab]");
  buttons.forEach((btn) => btn.addEventListener("click", () => {
    buttons.forEach((b) => b.classList.toggle("active", b === btn));
    root.querySelectorAll("[data-panel]").forEach((p) => { p.hidden = p.dataset.panel !== btn.dataset.tab; });
    onChange?.(btn.dataset.tab);
  }));
}
