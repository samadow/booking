import { api } from "../api.js";
import {
  bindSearchForm, emptyState, esc, icon, img, money, nightsBetween, nightsText, plural,
  ratingLabel, searchForm, skeletonCards, starsHTML,
} from "../ui.js";

export async function render({ app, query }) {
  const f = Object.fromEntries(query);
  const nights = nightsBetween(f.check_in, f.check_out);

  app.innerHTML = `
  <div class="search-top"><div class="container">${searchForm(f, true)}</div></div>

  <div class="container search-layout">
    <aside class="card filters">
      <form id="filters">
        <h3>Фильтры</h3>
        <div class="filter-group">
          <span class="filter-title">Цена за ночь, $</span>
          <div class="row-2">
            <input class="input" type="number" min="0" name="min_price" placeholder="от" value="${esc(f.min_price || "")}">
            <input class="input" type="number" min="0" name="max_price" placeholder="до" value="${esc(f.max_price || "")}">
          </div>
        </div>
        <div class="filter-group">
          <span class="filter-title">Оценка гостей</span>
          <div class="pills">
            ${pill("min_rating", "", "Любая", f.min_rating)}
            ${pill("min_rating", "3", "3+", f.min_rating)}
            ${pill("min_rating", "4", "4+", f.min_rating)}
            ${pill("min_rating", "4.5", "4.5+", f.min_rating)}
          </div>
        </div>
        <div class="filter-group">
          <span class="filter-title">Звёзды отеля</span>
          <div class="pills">
            ${pill("stars", "", "Все", f.stars)}
            ${[3, 4, 5].map((s) => pill("stars", String(s), `${s}${icon("star", 12)}+`, f.stars)).join("")}
          </div>
        </div>
        <button class="btn btn-primary btn-block" type="submit">Применить</button>
        <a class="btn btn-ghost btn-block" href="#/search?${new URLSearchParams({ city: f.city || "", check_in: f.check_in || "", check_out: f.check_out || "", guests: f.guests || "" })}">Сбросить</a>
      </form>
    </aside>

    <section>
      <div class="results-head">
        <div>
          <h2 id="results-title">Ищем отели…</h2>
          <p class="muted small">${f.check_in ? `${nightsText(nights)} · ${f.guests || 1} ${plural(+f.guests || 1, "гость", "гостя", "гостей")}` : "Укажите даты, чтобы увидеть свободные номера"}</p>
        </div>
        <select class="input select-sm" id="sort">
          <option value="rating">Сначала с высоким рейтингом</option>
          <option value="price_asc">Сначала дешёвые</option>
          <option value="price_desc">Сначала дорогие</option>
        </select>
      </div>
      <div id="results" class="results-list">${skeletonCards(3)}</div>
    </section>
  </div>`;

  // Параметры, которые нужно сохранить при смене фильтров
  const current = () => ({ ...f, ...Object.fromEntries(new FormData(app.querySelector("#filters"))) });
  const go = (params) => {
    const qs = new URLSearchParams(params);
    [...qs.keys()].forEach((k) => { if (!qs.get(k)) qs.delete(k); });
    location.hash = "#/search?" + qs;
  };

  bindSearchForm(app.querySelector(".search-form"), {
    min_price: f.min_price || "", max_price: f.max_price || "",
    min_rating: f.min_rating || "", stars: f.stars || "", sort: f.sort || "",
  });

  app.querySelector("#filters").addEventListener("submit", (e) => { e.preventDefault(); go(current()); });
  app.querySelectorAll("#filters input[type=radio]").forEach((r) => r.addEventListener("change", () => go(current())));

  const sort = app.querySelector("#sort");
  sort.value = f.sort || "rating";
  sort.onchange = () => go({ ...current(), sort: sort.value });

  // Загружаем результаты
  const results = app.querySelector("#results");
  let hotels;
  try {
    hotels = await api("/search/hotels", { query: { ...f } });
  } catch (err) {
    results.innerHTML = emptyState("x", "Ошибка поиска", err.message);
    app.querySelector("#results-title").textContent = "Ничего не найдено";
    return;
  }

  app.querySelector("#results-title").textContent =
    `${f.city ? esc(f.city) + ": " : ""}${hotels.length} ${plural(hotels.length, "отель", "отеля", "отелей")}`;

  const qs = f.check_in ? "?" + new URLSearchParams({ check_in: f.check_in, check_out: f.check_out, guests: f.guests || 1 }) : "";

  results.innerHTML = hotels.length
    ? hotels.map((h) => resultCard(h, nights, qs)).join("")
    : emptyState("search", "Ничего не нашлось", "Попробуйте изменить даты, город или фильтры.");
}

function pill(name, value, label, current = "") {
  return `<label class="pill"><input type="radio" name="${name}" value="${value}" ${String(current || "") === value ? "checked" : ""}><span>${label}</span></label>`;
}

function resultCard(h, nights, qs) {
  return `
  <article class="result-card card">
    <a class="rc-img" href="#/hotel/${h.id}${qs}">${img(h.image_url, h.name)}</a>
    <div class="rc-body">
      <div class="rc-top">
        <div>
          ${starsHTML(h.stars, 13)}
          <h3><a href="#/hotel/${h.id}${qs}">${esc(h.name)}</a></h3>
          <p class="muted small">${icon("pin", 14)} ${esc(h.city)}, ${esc(h.address)}</p>
        </div>
        <div class="rc-rating">
          <span class="small"><b>${ratingLabel(h.rating)}</b><br><span class="muted">${h.reviews_count} ${plural(h.reviews_count, "отзыв", "отзыва", "отзывов")}</span></span>
          <span class="rating-num">${h.rating ? h.rating.toFixed(1) : "—"}</span>
        </div>
      </div>
      <p class="rc-desc muted">${esc(h.description)}</p>
      <div class="rc-bottom">
        <span class="chip chip-success">${icon("bed", 14)} Свободно ${h.available_rooms} ${plural(h.available_rooms, "номер", "номера", "номеров")}</span>
        <div class="rc-price">
          ${nights > 0 ? `<span class="muted small">${nightsText(nights)} от</span><b class="price-lg">${money(h.min_price * nights)}</b>`
                       : `<span class="muted small">за ночь от</span><b class="price-lg">${money(h.min_price)}</b>`}
          <a class="btn btn-primary" href="#/hotel/${h.id}${qs}">Выбрать номер ${icon("arrow", 16)}</a>
        </div>
      </div>
    </div>
  </article>`;
}
