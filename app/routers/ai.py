"""
ИИ-ассистент для чата на сайте.

Схема:  браузер → POST /api/ai/chat → Groq (LLM) ⇄ MCP сервер (mcp_server/) → база данных

1. Подключаемся к MCP серверу (внутри процесса) и берём список инструментов.
2. Отдаём инструменты в Groq. Модель решает, какой инструмент вызвать.
3. Вызываем инструмент через MCP, возвращаем результат модели — и так по кругу,
   пока модель не даст обычный текстовый ответ.
"""
import json
import re
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from groq import APIError, AsyncGroq, RateLimitError
from mcp import Client
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.security import ACCESS, decode_token
from app.database import SessionLocal
from app.models.hotel import Hotel
from mcp_server.server import AUTH_PARAM, mcp

router = APIRouter(prefix="/ai", tags=["AI Assistant"])

MAX_TOOL_ROUNDS = 8      # защита от бесконечного цикла вызовов
MAX_HISTORY = 20         # сколько последних сообщений отправляем модели
MAX_CARDS = 6            # сколько карточек отелей показываем под ответом

# Инструменты, после которых показываем карточки отелей в чате
HOTEL_TOOLS = {"search_hotels", "get_hotel_rooms", "check_availability"}

SYSTEM_PROMPT = """Ты — дружелюбный ассистент сайта StayHub: бронирование отелей и авиабилетов.
Сегодня {today}.

Правила:
- Отвечай на том же языке, на котором написано ПОСЛЕДНЕЕ сообщение пользователя.
  Таджикский (тоҷикӣ: «салом», «ҳаст», «меҳмонхона», «барои», буквы ҳ ӯ ӣ қ ҷ ғ) — это
  персидский язык, НЕ узбекский. На таджикском отвечай только на таджикском (кириллица).
  Таджикский часто пишут латиницей или смесью с русским: «mada», «man», «yob», «da», «kn»,
  «xamasha», «ha», «ne», «chi», «baroi» — это таджикский, отвечай на таджикском кириллицей.
  Если сомневаешься, узбекский это или таджикский — отвечай на таджикском (кириллица).
- Помогай только с темами сайта: отели, номера, авиабилеты, рейсы, цены, даты, бронирования.
  На другие темы вежливо отвечай, что можешь помочь только с бронированием.
- Для фактов ВСЕГДА используй инструменты. Не придумывай отели, цены и номера.
- Даты передавай в формате YYYY-MM-DD. Если пользователь не указал год — бери ближайшую будущую дату.
- Перед create_booking или cancel_booking ОБЯЗАТЕЛЬНО покажи детали (отель, номер, даты,
  гостей, итоговую цену) и спроси подтверждение. Вызывай инструмент только после явного «да».
- Авиабилеты: ищи через search_flights. Перед book_flight спроси ФИО пассажиров (как в паспорте),
  покажи рейс, время вылета/прилёта, пассажиров и итоговую цену и получи явное «да».
  После брони скажи, что оплатить можно в разделе «Авиабилеты → Мои билеты».
  Для cancel_flight_ticket тоже нужно подтверждение.
- Если инструмент вернул error — объясни ошибку пользователю простыми словами.
- Если в городе ничего не найдено — сразу вызови list_cities и предложи города, где отели есть.
  Названия городов в базе на русском (Ташкент, Самарканд…): Тошканд/Tashkent → «Ташкент» и т.п.
- Пользователь {auth_state}.
- Отвечай кратко. Используй простой текст и списки, без таблиц.
- В ответах со списком отелей указывай в скобках их номер (ID), например «Silk Road Palace (ID 1)» —
  это поможет тебе потом не искать отель заново.
"""


LANGUAGE_REMINDER = (
    "Напоминание о языке ответа: определи язык последнего сообщения пользователя. "
    "Слова вроде «mada», «man», «yob/ёб», «da», «baroi/барои», «kn», «ҳаст», «меҳмонхона», «xamasha» — "
    "это ТАДЖИКСКИЙ язык. Таджикский ≠ узбекский: не используй узбекские слова "
    "(«кунлари», «мавжуд», «кайси», «танлаш», «ёлдик», «кеча», «бўш»). "
    "На таджикском пиши кириллицей: «рӯз», «ҳаст», «кадом», «интихоб», «ситора», «шаб», «холӣ»."
)


# Признаки таджикского языка (пишут и кириллицей, и латиницей)
TAJIK_LETTERS = set("ҳӯӣқҷғҲӮӢҚҶҒ")
TAJIK_WORDS = {
    "mada", "madam", "man", "mana", "yob", "yoft", "baroi", "kn", "kun", "kuni", "xamasha", "hamasha",
    "xamin", "hamin", "chi", "chiba", "hast", "nest", "mexoham", "mekunam", "mekna", "nishon", "deh",
    "bta", "dodan", "salom", "rahmat", "ташаккур", "барои", "ман", "мана", "ёб", "кун", "ҳаст", "нест",
    "мехоҳам", "меҳмонхона", "mehmonxona", "mehmonkhona", "kujo", "куҷо", "chand", "чанд", "dar",
}


def _is_tajik(text: str) -> bool:
    if TAJIK_LETTERS & set(text):
        return True
    words = set(re.findall(r"[\w']+", text.lower()))
    return len(words & TAJIK_WORDS) >= 2


TAJIK_REMINDER = (
    "Пользователь пишет на ТАДЖИКСКОМ языке (возможно латиницей). Ответь ТОЛЬКО на таджикском "
    "литературном языке кириллицей. Не используй узбекские слова («кунлари», «мавжуд», «кайси», "
    "«танлаш», «кеча», «бўш», «учун», «керак»). Таджикские слова: «рӯз», «ҳаст», «кадом», «интихоб», "
    "«шаб», «холӣ», «барои», «лозим», «ситора», «нарх», «меҳмонхона», «ҳуҷра». "
    "Словарь: звёзды = «ситора» (НЕ «сипоҳ»), номер/комната = «ҳуҷра» (НЕ «хона», «хондагон»), "
    "ночь = «шаб» (НЕ «шом»), адрес = «суроға», цена = «нарх», войти = «ворид шавед», "
    "бронирование = «брон», свободный = «холӣ», гость = «меҳмон». Пиши коротко и просто."
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)


class HotelCard(BaseModel):
    id: int
    name: str
    city: str
    stars: int
    rating: float
    image_url: str | None
    min_price: float | None


class FlightCard(BaseModel):
    id: int
    flight_number: str
    airline: str
    route: str          # "Душанбе (DYU) → Москва (VKO)"
    from_city: str
    to_city: str
    departure: str      # "2026-11-25 06:30"
    arrival: str
    price: float
    seats_left: int


class ChatResponse(BaseModel):
    reply: str
    tools_used: list[str] = []
    hotels: list[HotelCard] = []          # карточки со ссылками на страницы отелей
    link_query: dict[str, str] = {}       # даты/гости для ссылки: ?check_in=...&check_out=...
    flights: list[FlightCard] = []        # карточки рейсов со ссылкой на страницу «Авиабилеты»


class CardCollector:
    """Запоминает, какие отели ИИ нашёл в инструментах, чтобы показать их карточками."""

    def __init__(self):
        self.hotel_ids: list[int] = []
        self.link_query: dict[str, str] = {}
        self.flights: list[FlightCard] = []

    def _add(self, hotel_id):
        if isinstance(hotel_id, int) and hotel_id not in self.hotel_ids:
            self.hotel_ids.append(hotel_id)

    def collect(self, tool: str, args: dict, result_text: str):
        if tool not in HOTEL_TOOLS and tool != "search_flights":
            return
        try:
            result = json.loads(result_text)
        except json.JSONDecodeError:
            return
        if not isinstance(result, dict) or "error" in result:
            return

        if tool == "search_flights":
            # Показываем рейсы только из последнего поиска
            self.flights = [
                FlightCard(
                    id=f["flight_id"], flight_number=f["flight_number"], airline=f["airline"],
                    route=f"{f['from']} → {f['to']}",
                    from_city=f["from"].split(" (")[0], to_city=f["to"].split(" (")[0],
                    departure=f["departure"], arrival=f["arrival"],
                    price=f["price_per_passenger"], seats_left=f["seats_left"],
                )
                for f in result.get("flights", [])[:MAX_CARDS]
            ]
            return

        if tool == "search_hotels":
            for h in result.get("hotels", []):
                self._add(h.get("hotel_id"))
        else:
            self._add(args.get("hotel_id"))

        for key in ("check_in", "check_out", "guests"):
            if args.get(key):
                self.link_query[key] = str(args[key])

    def cards(self) -> list[HotelCard]:
        ids = self.hotel_ids[:MAX_CARDS]
        if not ids:
            return []
        db = SessionLocal()
        try:
            hotels = {h.id: h for h in db.query(Hotel).filter(Hotel.id.in_(ids)).all()}
            return [
                HotelCard(
                    id=h.id, name=h.name, city=h.city, stars=h.stars,
                    rating=round(h.rating or 0, 1), image_url=h.image_url,
                    min_price=float(h.min_price) if h.min_price is not None else None,
                )
                for h in (hotels.get(i) for i in ids) if h is not None
            ]
        finally:
            db.close()


def _groq_tools(mcp_tools) -> list[dict]:
    """MCP инструменты → формат function calling для Groq. auth_token скрываем от модели."""
    result = []
    for tool in mcp_tools:
        schema = json.loads(json.dumps(tool.input_schema))  # копия
        schema.get("properties", {}).pop(AUTH_PARAM, None)
        if AUTH_PARAM in schema.get("required", []):
            schema["required"].remove(AUTH_PARAM)
        schema.pop("title", None)
        result.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": schema,
            },
        })
    return result


async def _ask_groq(groq: AsyncGroq, messages: list[dict], tools: list[dict], allow_tools: bool):
    try:
        completion = await groq.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto" if allow_tools else "none",
            temperature=0.3,
            max_completion_tokens=1024,
        )
    except RateLimitError:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "ИИ сейчас перегружен (лимит Groq). Подождите минуту и попробуйте снова.",
        )
    except APIError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Ошибка ИИ-сервиса: {e.message}")
    return completion.choices[0].message


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    return header[7:].strip() or None


@router.post("/chat", response_model=ChatResponse)
async def chat(data: ChatRequest, request: Request):
    if not settings.GROQ_API_KEY:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "ИИ-ассистент не настроен: добавьте GROQ_API_KEY в .env",
        )

    token = _bearer_token(request)
    if token:
        # Истёкший токен → 401, фронтенд сам обновит его и повторит запрос
        decode_token(token, ACCESS)

    messages: list[dict] = [{
        "role": "system",
        "content": SYSTEM_PROMPT.format(
            today=date.today().isoformat(),
            auth_state="вошёл в аккаунт" if token else
            "НЕ вошёл в аккаунт — для бронирования попроси нажать «Войти»",
        ),
    }]
    messages += [m.model_dump() for m in data.messages[-MAX_HISTORY:]]
    # Напоминание о языке в конце — модель лучше его соблюдает, чем правило в начале
    if _is_tajik(data.messages[-1].content):
        messages.append({"role": "system", "content": TAJIK_REMINDER})
    else:
        messages.append({"role": "system", "content": LANGUAGE_REMINDER})

    tools_used: list[str] = []
    cards = CardCollector()

    def answer(reply: str) -> ChatResponse:
        return ChatResponse(
            reply=reply or "Извините, запрос получился слишком сложным. Попробуйте спросить проще.",
            tools_used=tools_used,
            hotels=cards.cards(),
            link_query=cards.link_query,
            flights=cards.flights,
        )

    async with AsyncGroq(api_key=settings.GROQ_API_KEY, max_retries=2) as groq, Client(mcp) as mcp_client:
        mcp_tools = (await mcp_client.list_tools()).tools
        tools = _groq_tools(mcp_tools)
        needs_auth = {t.name for t in mcp_tools if AUTH_PARAM in t.input_schema.get("properties", {})}

        for _ in range(MAX_TOOL_ROUNDS):
            msg = await _ask_groq(groq, messages, tools, allow_tools=True)

            if not msg.tool_calls:
                return answer((msg.content or "").strip())

            # Модель хочет вызвать инструменты — сохраняем её запрос в историю
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in msg.tool_calls
                ],
            })

            for call in msg.tool_calls:
                name = call.function.name
                tools_used.append(name)
                try:
                    args = json.loads(call.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                args.pop(AUTH_PARAM, None)          # модель не может подставить чужой токен
                if name in needs_auth and token:
                    args[AUTH_PARAM] = token

                result = await mcp_client.call_tool(name, args)
                text = "\n".join(getattr(c, "text", "") for c in result.content) or "{}"
                messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
                cards.collect(name, args, text)

        # Лимит вызовов исчерпан — просим модель ответить тем, что уже узнала
        msg = await _ask_groq(groq, messages, tools, allow_tools=False)
        reply = (msg.content or "").strip()

    return answer(reply)
