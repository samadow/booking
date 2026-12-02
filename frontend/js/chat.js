// ИИ-ассистент: зелёная кнопка в правом нижнем углу на всех страницах.
// Сообщения уходят на POST /api/ai/chat → Groq + MCP сервер.
import { api, state } from "./api.js";
import { esc, img, money } from "./ui.js";

const GREETING =
  "Салом! 👋 Ман ёрдамчии StayHub ҳастам. Метавонам меҳмонхона ва авиабилет ёбам, нархҳоро нишон диҳам ва брон кунам.\n" +
  "Привет! Я помогу найти отель или авиабилет и забронировать. Пишите на любом языке.";

const SUGGESTIONS = [
  "Дар Тошканд кадом меҳмонхонаҳо ҳастанд?",
  "Авиабилет аз Душанбе ба Маскав",
  "Броньҳои ман",
];

// История живёт только до перезагрузки страницы
const history = [];
let busy = false;

// Отели, которые ИИ уже находил: id → название. Нужны, чтобы названия в тексте стали ссылками
const knownHotels = new Map();
let linkQuery = {}; // последние даты/гости из разговора — подставляются в ссылки

const reEscape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function hotelHref(id) {
  const qs = new URLSearchParams(linkQuery).toString();
  return `#/hotel/${id}${qs ? "?" + qs : ""}`;
}

// Названия отелей в ответе → кликабельные ссылки на страницу отеля
function linkHotels(html) {
  // «(ID 5)» убираем у знакомых отелей, у незнакомых — превращаем в ссылку
  html = html.replace(/\s*\(ID\s*(\d+)\)/gi, (m, id) =>
    knownHotels.has(+id) ? "" : ` <a class="chat-link" href="${hotelHref(id)}">↗</a>`);

  if (!knownHotels.size) return html;
  const byName = new Map([...knownHotels].map(([id, name]) => [esc(name).toLowerCase(), id]));
  // Длинные названия первыми, чтобы «Tashkent City Lights» не разбился на части
  const names = [...byName.keys()].sort((a, b) => b.length - a.length).map(reEscape);
  const re = new RegExp(`(${names.join("|")})`, "gi");
  return html.replace(re, (m) =>
    `<a class="chat-link" href="${hotelHref(byName.get(m.toLowerCase()))}">${m}</a>`);
}

const ICON_CHAT = `<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.4-5A8 8 0 1 1 21 12z"/><path d="M8.5 11h.01M12 11h.01M15.5 11h.01"/></svg>`;
const ICON_CLOSE = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>`;
const ICON_SEND = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>`;

// Простое оформление ответа: **жирный**, списки, переносы строк (всё экранировано)
function format(text, withLinks = false) {
  let html = esc(text)
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/^\s*[-•*]\s+/gm, "• ");
  if (withLinks) html = linkHotels(html);
  return html.replace(/\n/g, "<br>");
}

function addMessage(role, text) {
  const list = document.getElementById("chat-messages");
  const el = document.createElement("div");
  el.className = `chat-msg chat-${role}`;
  el.innerHTML = format(text, role === "assistant");
  list.appendChild(el);
  list.scrollTop = list.scrollHeight;
  return el;
}

// Карточки отелей под ответом ИИ: фото, название, цена. Клик → страница отеля
function addHotelCards(hotels) {
  if (!hotels?.length) return;
  const list = document.getElementById("chat-messages");
  const wrap = document.createElement("div");
  wrap.className = "chat-cards";
  wrap.innerHTML = hotels.map((h) => `
    <a class="chat-card" href="${hotelHref(h.id)}">
      ${img(h.image_url, h.name, "chat-card-img")}
      <div class="chat-card-body">
        <b>${esc(h.name)}</b>
        <small><i class="chat-stars">${"★".repeat(h.stars)}</i> · ${esc(h.city)}${h.rating ? ` · ${h.rating.toFixed(1)}` : ""}</small>
        <span>${h.min_price != null ? `аз <b>${money(h.min_price)}</b> / шаб` : ""}</span>
      </div>
      <span class="chat-card-go" aria-hidden="true">›</span>
    </a>`).join("");
  list.appendChild(wrap);
  list.scrollTop = list.scrollHeight;
}

// Карточки рейсов: клик → страница «Авиабилеты» с этим направлением и датой
function addFlightCards(flights) {
  if (!flights?.length) return;
  const list = document.getElementById("chat-messages");
  const wrap = document.createElement("div");
  wrap.className = "chat-cards";
  wrap.innerHTML = flights.map((f) => {
    const qs = new URLSearchParams({ from: f.from_city, to: f.to_city, date: f.departure.slice(0, 10) });
    return `
    <a class="chat-card chat-flight" href="#/flights?${qs}">
      <span class="chat-flight-icon" aria-hidden="true">✈</span>
      <div class="chat-card-body">
        <b>${esc(f.departure.slice(11))} → ${esc(f.arrival.slice(11))} · ${esc(f.flight_number)}</b>
        <small>${esc(f.route)}</small>
        <span>${esc(f.departure.slice(0, 10))} · <b>${money(f.price)}</b> · ${f.seats_left} ҷой</span>
      </div>
      <span class="chat-card-go" aria-hidden="true">›</span>
    </a>`;
  }).join("");
  list.appendChild(wrap);
  list.scrollTop = list.scrollHeight;
}

function setOpen(open) {
  const panel = document.getElementById("chat-panel");
  const fab = document.getElementById("chat-fab");
  panel.hidden = !open;
  fab.innerHTML = open ? ICON_CLOSE : ICON_CHAT;
  fab.setAttribute("aria-label", open ? "Закрыть чат" : "Открыть ИИ-ассистента");
  fab.setAttribute("aria-expanded", String(open));
  if (open) document.getElementById("chat-input").focus();
}

async function send(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true;

  document.getElementById("chat-suggestions").hidden = true;
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("chat-send");
  input.value = "";
  sendBtn.disabled = true;

  addMessage("user", text);
  history.push({ role: "user", content: text });
  const typing = addMessage("assistant", "");
  typing.classList.add("chat-typing");
  typing.innerHTML = "<span></span><span></span><span></span>";

  try {
    const res = await api("/ai/chat", { method: "POST", body: { messages: history } });
    typing.remove();
    res.hotels.forEach((h) => knownHotels.set(h.id, h.name));
    linkQuery = { ...linkQuery, ...res.link_query };
    addMessage("assistant", res.reply);
    addHotelCards(res.hotels);
    addFlightCards(res.flights);
    history.push({ role: "assistant", content: res.reply });

    // ИИ создал/отменил бронь или билет — обновим открытую страницу «Мои бронирования» / «Авиабилеты»
    const changed = res.tools_used.some((t) =>
      ["create_booking", "cancel_booking", "book_flight", "cancel_flight_ticket"].includes(t));
    if (changed && (location.hash.startsWith("#/bookings") || location.hash.startsWith("#/flights"))) {
      window.dispatchEvent(new HashChangeEvent("hashchange"));
    }
  } catch (err) {
    typing.remove();
    history.pop(); // неудачный вопрос не сохраняем — можно отправить снова
    addMessage("error", "⚠️ " + err.message);
  } finally {
    busy = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

export function initChat() {
  const root = document.createElement("div");
  root.className = "chat-root";
  root.innerHTML = `
    <section class="chat-panel" id="chat-panel" hidden aria-label="ИИ-ассистент">
      <header class="chat-head">
        <span class="chat-avatar">AI</span>
        <div>
          <b>Ёрдамчии StayHub</b>
          <small>Groq + MCP · онлайн</small>
        </div>
      </header>
      <div class="chat-messages" id="chat-messages"></div>
      <div class="chat-suggestions" id="chat-suggestions">
        ${SUGGESTIONS.map((s) => `<button type="button">${esc(s)}</button>`).join("")}
      </div>
      <form class="chat-form" id="chat-form">
        <input id="chat-input" type="text" maxlength="1000" autocomplete="off"
               placeholder="Саволи худро нависед… / Напишите вопрос…">
        <button id="chat-send" type="submit" aria-label="Отправить">${ICON_SEND}</button>
      </form>
    </section>
    <button class="chat-fab" id="chat-fab" type="button" aria-expanded="false"></button>`;
  document.body.appendChild(root);

  addMessage("assistant", GREETING);
  if (!state.user) addMessage("assistant", "ℹ️ Барои брон кардан аввал ворид шавед (Войти).");
  setOpen(false);

  // На телефоне чат закрывает весь экран — после клика по отелю закрываем его
  document.getElementById("chat-messages").addEventListener("click", (e) => {
    if (e.target.closest(".chat-card, .chat-link") && window.matchMedia("(max-width: 560px)").matches) {
      setOpen(false);
    }
  });

  document.getElementById("chat-fab").onclick = () =>
    setOpen(document.getElementById("chat-panel").hidden);

  document.getElementById("chat-form").onsubmit = (e) => {
    e.preventDefault();
    send(document.getElementById("chat-input").value);
  };

  document.querySelectorAll("#chat-suggestions button").forEach((btn) => {
    btn.onclick = () => send(btn.textContent);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !document.getElementById("chat-panel").hidden) setOpen(false);
  });
}
