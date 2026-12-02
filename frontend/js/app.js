// Точка входа: роутер на hash (#/путь) и шапка сайта.
import { hasRole, loadUser, logout, state } from "./api.js";
import { esc, icon, initials, loader, ROLES, toast } from "./ui.js";
import { initChat } from "./chat.js";

import * as home from "./pages/home.js";
import * as search from "./pages/search.js";
import * as hotel from "./pages/hotel.js";
import * as auth from "./pages/auth.js";
import * as profile from "./pages/profile.js";
import * as bookings from "./pages/bookings.js";
import * as owner from "./pages/owner.js";
import * as admin from "./pages/admin.js";
import * as flights from "./pages/flights.js";

const OWNER = ["hotel_owner", "admin"];

// [регулярка пути, функция страницы, кто имеет доступ]
const routes = [
  [/^\/$/, home.render],
  [/^\/search$/, search.render],
  [/^\/flights$/, flights.render],
  [/^\/hotel\/(\d+)$/, hotel.render],
  [/^\/login$/, auth.renderLogin],
  [/^\/register$/, auth.renderRegister],
  [/^\/profile$/, profile.render, "auth"],
  [/^\/bookings$/, bookings.render, "auth"],
  [/^\/owner$/, owner.renderDashboard, OWNER],
  [/^\/owner\/hotel\/(\d+)$/, owner.renderHotel, OWNER],
  [/^\/admin$/, admin.render, ["admin"]],
];

const app = document.getElementById("app");

function parseHash() {
  const raw = location.hash.slice(1) || "/";
  const [path, qs = ""] = raw.split("?");
  return { path, query: new URLSearchParams(qs) };
}

async function router() {
  const { path, query } = parseHash();
  let match = null, handler = home.render, access = null;

  for (const [regex, fn, rule] of routes) {
    match = path.match(regex);
    if (match) { handler = fn; access = rule; break; }
  }

  // Защита страниц
  if (access && !state.user) {
    location.hash = "#/login?next=" + encodeURIComponent(path);
    return;
  }
  if (Array.isArray(access) && !hasRole(...access)) {
    toast("Недостаточно прав для этой страницы", "error");
    location.hash = "#/";
    return;
  }

  renderHeader(path);
  app.innerHTML = loader();
  window.scrollTo({ top: 0 });

  try {
    await handler({ app, params: match ? match.slice(1) : [], query });
  } catch (err) {
    console.error(err);
    app.innerHTML = `<div class="container section"><div class="empty">
      <div class="empty-icon">${icon("x", 30)}</div>
      <h3>Что-то пошло не так</h3><p class="muted">${esc(err.message)}</p>
      <a class="btn btn-primary" href="#/">На главную</a></div></div>`;
  }
}

function renderHeader(path = parseHash().path) {
  const user = state.user;
  const link = (href, label) =>
    `<a href="#${href}" class="${path === href || (href !== "/" && path.startsWith(href)) ? "active" : ""}">${label}</a>`;

  const nav = [
    link("/search", "Найти отель"),
    link("/flights", "Авиабилеты"),
    user ? link("/bookings", "Мои бронирования") : "",
    hasRole(...OWNER) ? link("/owner", "Мой бизнес") : "",
    hasRole("admin") ? link("/admin", "Админ-панель") : "",
  ].join("");

  const right = user
    ? `<div class="user-menu">
        <button class="user-btn" id="user-btn">
          <span class="avatar">${esc(initials(user.full_name))}</span>
          <span class="user-name">${esc(user.full_name.split(" ")[0])}</span>
        </button>
        <div class="dropdown" id="user-dropdown" hidden>
          <div class="dropdown-head"><b>${esc(user.full_name)}</b><small>${esc(ROLES[user.role])}</small></div>
          <a href="#/profile">${icon("user", 16)} Профиль</a>
          <a href="#/bookings">${icon("calendar", 16)} Бронирования</a>
          <button id="logout-btn">${icon("logout", 16)} Выйти</button>
        </div>
      </div>`
    : `<a href="#/login" class="btn btn-ghost">Войти</a>
       <a href="#/register" class="btn btn-primary">Регистрация</a>`;

  document.getElementById("header").innerHTML = `
    <div class="container header-inner">
      <a href="#/" class="logo">
        <span class="logo-mark"><svg viewBox="0 0 24 24"><path d="M5 19V9.5l7-5 7 5V19h-4.5v-5h-5v5z"/></svg></span>
        <span>Stay<b>Hub</b></span>
      </a>
      <nav class="nav" id="nav">${nav}</nav>
      <div class="header-right">${right}
        <button class="icon-btn burger" id="burger" aria-label="Меню">${icon("menu", 20)}</button>
      </div>
    </div>`;

  document.getElementById("burger").onclick = () => document.getElementById("nav").classList.toggle("open");

  const userBtn = document.getElementById("user-btn");
  if (userBtn) {
    const dropdown = document.getElementById("user-dropdown");
    userBtn.onclick = (e) => { e.stopPropagation(); dropdown.hidden = !dropdown.hidden; };
    document.addEventListener("click", () => { dropdown.hidden = true; }, { once: true });
    document.getElementById("logout-btn").onclick = async () => {
      await logout();
      toast("Вы вышли из аккаунта");
      location.hash = "#/";
      renderHeader();
    };
  }
}

// Если картинка не загрузилась — показываем красивую заглушку
const FALLBACK_IMG = "data:image/svg+xml;utf8," + encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c7d2fe"/><stop offset="1" stop-color="#e9d5ff"/></linearGradient></defs><rect width="400" height="260" fill="url(#g)"/><path d="M170 170v-45l30-22 30 22v45h-20v-22h-20v22z" fill="#fff" opacity=".9"/></svg>`
);
document.addEventListener("error", (e) => {
  const el = e.target;
  if (el.tagName === "IMG" && !el.dataset.fallback) {
    el.dataset.fallback = "1";
    el.src = FALLBACK_IMG;
  }
}, true);

window.addEventListener("hashchange", router);
// Перерисовать шапку после входа / изменения профиля
window.addEventListener("user-changed", () => renderHeader());

loadUser().finally(() => {
  router();
  initChat(); // зелёная кнопка ИИ-ассистента на всех страницах
});
