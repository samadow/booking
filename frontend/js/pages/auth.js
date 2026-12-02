import { api, login } from "../api.js";
import { formData, icon, toast, withLoading } from "../ui.js";

const SIDE_IMAGE = "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=1200&q=80";

function layout(title, subtitle, formHTML) {
  return `
  <div class="auth-page">
    <div class="auth-side">
      <img src="${SIDE_IMAGE}" alt="">
      <div class="auth-side-text">
        <h2>«Лучший отпуск начинается с правильного отеля»</h2>
        <p>Более 1000 гостей уже бронируют с StayHub</p>
      </div>
    </div>
    <div class="auth-form-wrap">
      <div class="auth-card">
        <h1>${title}</h1>
        <p class="muted">${subtitle}</p>
        ${formHTML}
      </div>
    </div>
  </div>`;
}

function goNext(query) {
  const next = query.get("next");
  location.hash = "#" + (next && next.startsWith("/") ? next : "/");
}

export async function renderLogin({ app, query }) {
  app.innerHTML = layout("С возвращением!", "Войдите, чтобы управлять бронированиями", `
    <form id="login-form" class="form">
      <div class="field"><label>Email</label><input class="input" type="email" name="email" required placeholder="you@example.com"></div>
      <div class="field"><label>Пароль</label><input class="input" type="password" name="password" required placeholder="••••••••"></div>
      <button class="btn btn-primary btn-lg btn-block" type="submit">Войти</button>
    </form>
    <p class="auth-switch">Нет аккаунта? <a href="#/register">Зарегистрируйтесь</a></p>

    <div class="demo-box">
      <span class="filter-title">Демо-аккаунты</span>
      <div class="demo-list">
        ${demo("guest@stayhub.dev", "guest12345", "Гость")}
        ${demo("owner@stayhub.dev", "owner12345", "Владелец")}
        ${demo("admin@stayhub.dev", "admin12345", "Админ")}
      </div>
    </div>`);

  const form = app.querySelector("#login-form");

  app.querySelectorAll("[data-demo]").forEach((btn) => btn.onclick = () => {
    form.elements.email.value = btn.dataset.email;
    form.elements.password.value = btn.dataset.password;
    form.requestSubmit();
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { email, password } = formData(form);
    await withLoading(form.querySelector("button"), async () => {
      try {
        const user = await login(email, password);
        window.dispatchEvent(new Event("user-changed"));
        toast(`Добро пожаловать, ${user.full_name.split(" ")[0]}!`);
        goNext(query);
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

function demo(email, password, label) {
  return `<button type="button" class="demo-btn" data-demo data-email="${email}" data-password="${password}">
    ${icon("user", 14)} ${label}</button>`;
}

export async function renderRegister({ app, query }) {
  const role = query.get("role") === "hotel_owner" ? "hotel_owner" : "customer";

  app.innerHTML = layout("Создайте аккаунт", "Это займёт меньше минуты", `
    <form id="register-form" class="form">
      <div class="role-select">
        <label class="role-option"><input type="radio" name="role" value="customer" ${role === "customer" ? "checked" : ""}>
          <span>${icon("user", 20)}<b>Путешественник</b><small>Бронирую отели</small></span></label>
        <label class="role-option"><input type="radio" name="role" value="hotel_owner" ${role === "hotel_owner" ? "checked" : ""}>
          <span>${icon("building", 20)}<b>Владелец отеля</b><small>Сдаю номера</small></span></label>
      </div>
      <div class="field"><label>Имя и фамилия</label><input class="input" name="full_name" required minlength="2" placeholder="Иван Иванов"></div>
      <div class="field"><label>Email</label><input class="input" type="email" name="email" required placeholder="you@example.com"></div>
      <div class="field"><label>Телефон <span class="muted">(необязательно)</span></label><input class="input" name="phone" placeholder="+998 90 123 45 67"></div>
      <div class="field"><label>Пароль</label><input class="input" type="password" name="password" required minlength="8" placeholder="Минимум 8 символов"></div>
      <button class="btn btn-primary btn-lg btn-block" type="submit">Зарегистрироваться</button>
    </form>
    <p class="auth-switch">Уже есть аккаунт? <a href="#/login">Войти</a></p>`);

  const form = app.querySelector("#register-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = formData(form);
    if (!data.phone) delete data.phone;

    await withLoading(form.querySelector("button[type=submit]"), async () => {
      try {
        await api("/auth/register", { method: "POST", body: data });
        await login(data.email, data.password);
        window.dispatchEvent(new Event("user-changed"));
        toast("Аккаунт создан!");
        location.hash = data.role === "hotel_owner" ? "#/owner" : "#/";
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}
