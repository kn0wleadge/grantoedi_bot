from __future__ import annotations

from datetime import datetime
from app.utils.dt import to_local


WELCOME_TEXT = (
    "Привет! 👋 Добро пожаловать в Unicorn – студию, где твоя стартап-идея обретает крылья! 🚀\n"
    "<b>Мы – команда экспертов, которая помогает основателям с нуля создавать успешные стартапы. "
    "Мы продюсируем, развиваем и масштабируем инновационные проекты.</b>\n"
    "Готов обсудить свою идею или получить экспертную консультацию? Я здесь, чтобы помочь тебе сделать первый шаг!"
)

# Тексты сценария записи (с эмодзи)

BOOKING_INTRO = "Давайте оформим заявку на консультацию 📝"
ASK_NAME = "Как к вам можно обращаться? 🙂"
ASK_IDEA = "Кратко опишите свою идею 💡"
ASK_CONTACT = "Данные для связи 📞📧 (номер телефона или электронная почта)"
CONTACT_INVALID = "Не похоже на телефон или email ⚠️ Введите номер телефона или электронную почту ещё раз."

PICK_DATE_TITLE = "Выберите удобное время для консультации 🗓 (шаг 1/2 — дата):"
PICK_DATE = "<b>Выберите дату консультации 📅:</b>"
PICK_TIME = "<b>Выберите время ⏰ (шаг 2/2):</b>"

FINAL_OK = "Всё верно? ✅"
EDIT_WHAT = "Что хотите изменить? ✏️"
ENTER_NEW_NAME = "Введите новое имя 🙂:"
ENTER_NEW_IDEA = "Введите новое описание идеи 💡:"
ENTER_NEW_CONTACT = "Введите новый контакт 📞📧 (телефон или email):"
CONTACT_INVALID_EDIT = "Формат контакта неверный ⚠️ Введите телефон или email ещё раз."

SLOT_CONFLICT = "Этот слот уже заняли 😕 Пожалуйста, выберите другое время."
BOOKING_DONE = "Готово ✅ Вы записаны на консультацию. Мы скоро свяжемся с вами 🤝"
BOOKING_CANCELED = "Запись отменена ❌ Чтобы начать заново, отправьте /start."

ADMIN_HINT = "Администраторская панель по кнопке ниже 👇"
ADMIN_PANEL_TITLE = "<b>Админ-панель 🛠️</b>\nВыберите действие:"
ADMIN_PANEL_BROADCAST = "Рассылка пользователям 📣"
ADMIN_PANEL_VIEW = "Просмотр рассылок 📊"

BROADCAST_CHOOSE_CATEGORY = "Выберите категорию пользователей 👥:"
BROADCAST_CATEGORY_ALL = "Все пользователи 👥"

BROADCAST_COMPOSE_INSTRUCTION = (
    "Отправьте сообщения для рассылки ✉️\n"
    "Можно отправить несколько сообщений.\n"
    "Поддерживаются: текст, фото, видео, документ.\n\n"
    "Когда закончите — нажмите <b>Готово ✅</b>."
)

BROADCAST_ADDED = "Добавлено в рассылку ✅"
BROADCAST_EMPTY = "Вы ещё не добавили ни одного сообщения 😕"
BROADCAST_CANCELED = "Рассылка отменена ❌"

BROADCAST_PREVIEW_TITLE = "Предпросмотр 👀"
BROADCAST_INFO_TEMPLATE = (
    "<b>Информация о рассылке ℹ️</b>\n"
    "Категория: <b>{category}</b>\n"
    "Сообщений: <b>{items}</b>\n"
    "Дата отправки: <b>{when}</b>\n"
)

BROADCAST_PICK_DATE = "<b>Выберите дату отправки 🗓️:</b>"
BROADCAST_ASK_TIME = (
    "Отправьте время в формате:\n"
    "<b>чч:мм</b>, <b>чч мм</b> или <b>чч-мм</b> ⏰"
)

BROADCAST_SCHEDULE_SET = "Время отправки установлено ✅"

BROADCAST_ENQUEUED = "Готово ✅ Рассылка поставлена в очередь ⏳"
BROADCAST_ENQUEUED_NOW = "Готово ✅ Рассылка отправится максимально скоро 🚀"

BROADCASTS_STATS = (
    "<b>Статистика рассылок 📊</b>\n"
    "Всего: <b>{total}</b>\n"
    "В очереди: <b>{queued}</b>\n"
    "Отправлено: <b>{sent}</b>\n"
)

BROADCAST_VIEW_EMPTY = "Пока нет рассылок по этому фильтру 🗂️"


def finalize_text(*, name: str, idea: str, contact: str, slot_start_utc: datetime) -> str:
    slot_local = to_local(slot_start_utc)
    return (
        "<b>Проверьте данные перед записью:</b>\n\n"
        f"<b>Имя:</b> {name}\n"
        f"<b>Идея:</b> {idea}\n"
        f"<b>Контакт:</b> {contact}\n"
        f"<b>Время консультации:</b> {slot_local:%Y-%m-%d %H:%M}\n"
    )


def yougile_description(*, name: str, idea: str, contact: str, slot_local: datetime, tg_user_id: int, tg_username: str | None) -> str:
    uname = f"@{tg_username}" if tg_username else "(нет username)"
    return (
        f"<b>Заявка на консультацию</b>\n"
        f"<b>Имя:</b> {name}\n"
        f"<b>Идея:</b> {idea}\n"
        f"<b>Контакт:</b> {contact}\n"
        f"<b>Слот:</b> {slot_local:%Y-%m-%d %H:%M}\n"
        f"<b>Telegram:</b> {uname} (id={tg_user_id})\n"
    )
