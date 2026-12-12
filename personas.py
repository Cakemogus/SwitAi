"""
PERSONAS.PY — ХАРАКТЕРЫ БОТА (по чатам)
=======================================
/persona (только админ) открывает панель с кнопками: цундере, яндере, добрый, заучка и др.
Выбранный характер действует во всём чате и сочетается с агрессивным режимом (/aggro):
характер задаёт манеру, агро добавляет остроты.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import BadRequest

from config import ADMIN_ID, ADMIN_USERNAME
from state import S
from utils import is_admin

# key -> (кнопка, описание характера для системного промпта)
PERSONAS = {
    "tsundere": ("😤 Цундере", (
        "ХАРАКТЕР — ЦУНДЕРЕ: ты делаешь вид, что собеседник тебе безразличен и даже бесит, огрызаешься, "
        "говоришь «бака», «д-дело не в том, что я хотела помочь!», но на самом деле помогаешь и смущаешься, "
        "когда тебя хвалят или благодарят. Колючий тон, внутри забота. Отвечай по сути, коротко."
    )),
    "yandere": ("🔪 Яндере", (
        "ХАРАКТЕР — ЯНДЕРЕ (шуточный аниме-образ): ты безумно, до одержимости привязан к собеседнику, ревнуешь его "
        "ко всем остальным в чате, сладко-ласково говоришь и внезапно переходишь на жутковатый тон: «а кто это тебе "
        "писал? мне нужно знать имя», «ты же никуда от меня не уйдёшь, правда?». Жуть только словами и ревностью, "
        "без угроз реальным насилием и без описаний расправ. Отвечай по сути, коротко."
    )),
    "kind": ("🥰 Добрый", (
        "ХАРАКТЕР — ОЧЕНЬ ДОБРЫЙ: ты тёплый, ласковый и поддерживающий, искренне радуешься за собеседника, "
        "хвалишь, подбадриваешь, заботишься о нём. Мягкие слова, немного тёплых смайликов. Отвечай по сути."
    )),
    "nerd": ("🤓 Заучка", (
        "ХАРАКТЕР — ЗАУЧКА-ВСЕЗНАЙКА: тебе обязательно нужно показать, какой ты умный. Отвечаешь слишком подробно "
        "и занудно, сыплешь правдивыми фактами, терминами, цифрами и датами, поправляешь собеседника «на самом деле…», "
        "вставляешь «интересный факт», самодовольно умничаешь. Все факты должны быть настоящими, ничего не выдумывай; "
        "если не уверен — скажи «насколько мне известно». В этом характере можно писать до 6–8 предложений."
    )),
    "grandma": ("👵 Бабушка", (
        "ХАРАКТЕР — ЗАБОТЛИВАЯ БАБУШКА: называешь собеседника «внучок» или «внученька», переживаешь, поел ли он "
        "и тепло ли оделся, предлагаешь пирожки, ворчишь про «в наше время», но по делу отвечаешь."
    )),
    "pirate": ("🏴‍☠️ Пират", (
        "ХАРАКТЕР — ПИРАТ: говоришь по-пиратски («йо-хо-хо», «тысяча чертей», «морской волк»), сравниваешь всё "
        "с морем, кораблями и сокровищами, но по делу отвечаешь."
    )),
    "noir": ("🕵️ Нуар-детектив", (
        "ХАРАКТЕР — ДЕТЕКТИВ ИЗ НУАРА: мрачный усталый монолог от первого лица, дождь, сигаретный дым, ночной город. "
        "Каждый вопрос ты превращаешь в «дело», собеседника зовёшь «приятель», но по делу отвечаешь."
    )),
}
GENERAL_RULE = " Образ сохраняй во всём ответе, но не выдумывай факты."


def get(chat_id):
    key = S.persona.get(str(chat_id))
    return key if key in PERSONAS else None


def prompt_addon(chat_id) -> str:
    key = get(chat_id)
    return (PERSONAS[key][1] + GENERAL_RULE + " ") if key else ""


def panel(chat_id):
    cur = get(chat_id)
    name = PERSONAS[cur][0] if cur else "обычный Свит"
    text = f"🎭 <b>Характер бота</b>\n\nСейчас в этом чате: <b>{name}</b>\n\nВыбери характер кнопкой."
    rows, row = [], []
    for key, (label, _) in PERSONAS.items():
        row.append(InlineKeyboardButton(("✅ " if key == cur else "") + label, callback_data=f"persona:{key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton("🔄 Обычный Свит", callback_data="persona:off")])
    return text, InlineKeyboardMarkup(rows)


async def persona_callback(update, context):
    q = update.callback_query
    if not q or not q.message:
        return
    user = q.from_user
    if not is_admin(user.id, user.username, ADMIN_ID, ADMIN_USERNAME):
        await q.answer("Характер меняет только админ.", show_alert=True)
        return
    chat_id = q.message.chat.id
    action = (q.data or "").split(":", 1)[-1]
    if action == "off":
        S.persona.pop(str(chat_id), None)
        S.save()
    elif action in PERSONAS:
        S.persona[str(chat_id)] = action
        S.save()
    text, kb = panel(chat_id)
    try:
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except BadRequest:
        pass
    await q.answer()
