import { api } from "../api.js";
import { bindSearchForm, esc, hotelCard, icon, plural, searchForm, skeletonCards } from "../ui.js";

export async function render({ app }) {
  app.innerHTML = `
  <section class="hero">
    <div class="hero-bg"></div>
    <div class="container hero-inner">
      <span class="hero-badge">${icon("sparkle", 14)} Бесплатная отмена до даты заезда</span>
      <h1>Найдите место, где<br>хочется <span class="grad-text">остаться</span></h1>
      <p class="hero-sub">Отели в любимых городах, честные цены и бронирование за минуту.</p>
      ${searchForm()}
    </div>
  </section>

  <section class="container section">
    <div class="section-head">
      <div><h2>Популярные направления</h2><p class="muted">Куда чаще всего едут наши гости</p></div>
    </div>
    <div class="cities-grid" id="cities">${skeletonCards(4)}</div>
  </section>

  <section class="container section">
    <div class="section-head">
      <div><h2>Лучшие отели</h2><p class="muted">Самые высокие оценки гостей</p></div>
      <a href="#/search" class="link-arrow">Все отели ${icon("arrow", 16)}</a>
    </div>
    <div class="hotel-grid" id="top-hotels">${skeletonCards(3)}</div>
  </section>

  <section class="container section">
    <div class="features">
      ${feature("shield", "Безопасная оплата", "Платежи защищены, а при отмене деньги возвращаются автоматически.")}
      ${feature("star", "Честные отзывы", "Оставить отзыв может только гость, который действительно жил в отеле.")}
      ${feature("clock", "Мгновенное подтверждение", "Свободные номера показываются в реальном времени — без звонков.")}
    </div>
  </section>

  <section class="container section">
    <div class="cta-banner">
      <div>
        <h2>У вас есть отель?</h2>
        <p>Разместите его на StayHub бесплатно и получайте бронирования уже сегодня.</p>
      </div>
      <a href="#/register?role=hotel_owner" class="btn btn-white btn-lg">Разместить отель ${icon("arrow", 18)}</a>
    </div>
  </section>`;

  bindSearchForm(app.querySelector(".search-form"));

  const [cities, hotels] = await Promise.all([
    api("/search/cities"),
    api("/hotels", { query: { limit: 100 } }),
  ]);

  // Подсказки городов в поле поиска
  app.querySelector("#city-list").innerHTML = cities.map((c) => `<option value="${esc(c.city)}">`).join("");

  // Картинка города = фото первого отеля в этом городе
  const cityImage = {};
  hotels.forEach((h) => { if (!cityImage[h.city] && h.image_url) cityImage[h.city] = h.image_url; });

  app.querySelector("#cities").innerHTML = cities.length
    ? cities.slice(0, 4).map((c) => `
      <a class="city-card" href="#/search?city=${encodeURIComponent(c.city)}">
        <img src="${esc(cityImage[c.city] || "")}" alt="${esc(c.city)}" loading="lazy">
        <div class="city-info"><h3>${esc(c.city)}</h3><span>${c.hotels} ${plural(c.hotels, "отель", "отеля", "отелей")}</span></div>
      </a>`).join("")
    : `<p class="muted">Пока нет городов</p>`;

  app.querySelector("#top-hotels").innerHTML = hotels.length
    ? hotels.slice(0, 6).map((h) => hotelCard(h)).join("")
    : `<p class="muted">Пока нет отелей</p>`;
}

function feature(iconName, title, text) {
  return `<div class="feature">
    <div class="feature-icon">${icon(iconName, 22)}</div>
    <h3>${title}</h3><p class="muted">${text}</p>
  </div>`;
}
