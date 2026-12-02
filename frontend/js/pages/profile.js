import { api, logout, state } from "../api.js";
import { confirmDialog, esc, fmtDate, formData, icon, initials, ROLES, toast, withLoading } from "../ui.js";

export async function render({ app }) {
  const user = state.user;

  app.innerHTML = `
  <div class="container section narrow">
    <div class="profile-head card">
      <span class="avatar avatar-xl">${esc(initials(user.full_name))}</span>
      <div>
        <h1>${esc(user.full_name)}</h1>
        <p class="muted">${esc(user.email)} · <span class="badge badge-info">${ROLES[user.role]}</span></p>
        <p class="muted small">С нами с ${fmtDate(user.created_at, { month: "long", year: "numeric" })}</p>
      </div>
    </div>

    <div class="grid-2">
      <form class="card form" id="profile-form">
        <h2>${icon("user", 20)} Личные данные</h2>
        <div class="field"><label>Имя и фамилия</label><input class="input" name="full_name" value="${esc(user.full_name)}" required minlength="2"></div>
        <div class="field"><label>Email</label><input class="input" type="email" name="email" value="${esc(user.email)}" required></div>
        <div class="field"><label>Телефон</label><input class="input" name="phone" value="${esc(user.phone || "")}"></div>
        <button class="btn btn-primary" type="submit">Сохранить</button>
      </form>

      <form class="card form" id="password-form">
        <h2>${icon("lock", 20)} Смена пароля</h2>
        <div class="field"><label>Текущий пароль</label><input class="input" type="password" name="old_password" required></div>
        <div class="field"><label>Новый пароль</label><input class="input" type="password" name="new_password" required minlength="8"></div>
        <div class="field"><label>Повторите пароль</label><input class="input" type="password" name="repeat" required minlength="8"></div>
        <button class="btn btn-dark" type="submit">Изменить пароль</button>
      </form>
    </div>

    <div class="card danger-zone">
      <div>
        <h3>Деактивация аккаунта</h3>
        <p class="muted small">Вы не сможете войти. История бронирований сохранится.</p>
      </div>
      <button class="btn btn-danger-outline" id="deactivate">Деактивировать</button>
    </div>
  </div>`;

  const profileForm = app.querySelector("#profile-form");
  profileForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    await withLoading(profileForm.querySelector("button"), async () => {
      try {
        const data = formData(profileForm);
        state.user = await api("/users/me", { method: "PATCH", body: { ...data, phone: data.phone || null } });
        window.dispatchEvent(new Event("user-changed"));
        toast("Профиль обновлён");
      } catch (err) { toast(err.message, "error"); }
    });
  });

  const passwordForm = app.querySelector("#password-form");
  passwordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const data = formData(passwordForm);
    if (data.new_password !== data.repeat) return toast("Пароли не совпадают", "error");

    await withLoading(passwordForm.querySelector("button"), async () => {
      try {
        await api("/users/me/change-password", {
          method: "POST", body: { old_password: data.old_password, new_password: data.new_password },
        });
        passwordForm.reset();
        toast("Пароль изменён");
      } catch (err) { toast(err.message, "error"); }
    });
  });

  app.querySelector("#deactivate").onclick = async () => {
    const ok = await confirmDialog("Точно деактивировать аккаунт? Войти снова будет нельзя.", { okText: "Деактивировать", danger: true });
    if (!ok) return;
    try {
      await api("/users/me", { method: "DELETE" });
      await logout();
      window.dispatchEvent(new Event("user-changed"));
      toast("Аккаунт деактивирован");
      location.hash = "#/";
    } catch (err) { toast(err.message, "error"); }
  };
}
