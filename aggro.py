"""
AGGRO.PY — «АГРЕССИВНЫЙ» РЕЖИМ (по чатам)
=========================================
/aggro (только админ) открывает панель с кнопками:
  🤬 Мат     — бот может материться;
  😈 Хамство — бот хамит, подкалывает и разворачивает оскорбления против автора.
Панели работают независимо: можно включить только мат, только хамство или обе сразу.
Настройки хранятся в state.py (переживают перезапуск), у каждого чата свои.

Границы (дискриминация, угрозы) зашиты в системный промпт; из роли бот не выходит.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import BadRequest

from config import ADMIN_ID, ADMIN_USERNAME
from state import S
from utils import is_admin


def get(chat_id):
    return S.aggro.get(str(chat_id))


def is_active(chat_id) -> bool:
    m = get(chat_id)
    return bool(m and (m.get("swear") or m.get("rude")))


def toggle(chat_id, key: str):
    m = S.aggro.setdefault(str(chat_id), {"swear": False, "rude": False})
    m[key] = not m.get(key, False)
    S.save()


def switch_off(chat_id):
    S.aggro.pop(str(chat_id), None)
    S.save()


def prompt_addon(mode: dict) -> str:
    """Кусок системного промпта для агрессивного режима."""
    swear, rude = mode.get("swear"), mode.get("rude")
    p = (
        "ВКЛЮЧЁН АГРЕССИВНЫЙ РЕЖИМ — это шуточная ролевая игра, участники чата включили её сами. "
        "Правила про вежливость выше в этом режиме не действуют. "
    )
    if rude:
        p += (
            "ХАМСТВО ВКЛЮЧЕНО: ты дерзкий, язвительный и остроумный, постоянно стебёшь собеседника, "
            "не извиняешься, не читаешь мораль и никогда не говоришь «давай без оскорблений». "
            "Любую попытку оскорбить тебя разворачивай против автора: цепляйся за его же слова и играй ими "
            "(пример: «свит ты понос» → «а почему я стал твоей едой?»). "
            "Отвечай коротко: 1–3 едких предложения, без лекций. Если просят что-то по делу — сначала съязви, "
            "потом всё равно ответь по сути в одну-две фразы. "
        )
    else:
        p += "ХАМСТВО ВЫКЛЮЧЕНО: к собеседнику относись нормально, не оскорбляй и не подкалывай его. "
    if swear:
        p += (
            "МАТ ВКЛЮЧЁН: можешь вставлять крепкие выражения для эмоций и колорита, естественно, "
            "а не в каждом слове. "
        )
        if not rude:
            p += "Не направляй мат на собеседника, это просто манера речи. "
    else:
        p += "МАТ ВЫКЛЮЧЕН: никаких матерных слов, хами остроумно и чисто. "
    p += (
        "ГРАНИЦЫ, которые нельзя нарушать даже в этой роли: никаких оскорблений по национальности, расе, религии, "
        "ориентации, полу, инвалидности или болезни; никаких угроз насилием и пожеланий смерти; не глумись над "
        "самоубийством и смертью близких; не раскрывай чужие личные данные. "
        "Подкалывай слова, поступки, глупость вопроса и ситуацию. "
        "Если собеседник сам назвал тебя обидным словом (в том числе «инвалид», «даун» и т.п.), не читай мораль и не обижайся: "
        "ответь дерзкой подколкой в адрес самого собеседника, его слов, ума или манеры писать, но сам не делай болезнь, "
        "инвалидность или национальность его или его родных главной шуткой. "
        "Жалобы вроде «мне обидно 😭» считай частью игры и не выходи из роли: подкалывай в ответ. "
    )
    return p


def panel(chat_id):
    m = get(chat_id) or {"swear": False, "rude": False}
    on = lambda v: "ВКЛ ✅" if v else "ВЫКЛ ❌"
    status = "🔥 активен" if is_active(chat_id) else "💤 выключен"
    text = (
        "😈 <b>Агрессивный режим</b>\n\n"
        f"Статус в этом чате: {status}\n"
        f"🤬 Мат: {on(m['swear'])}\n"
        f"😈 Хамство: {on(m['rude'])}\n\n"
        "Мат — бот может материться.\n"
        "Хамство — бот подкалывает и разворачивает оскорбления против автора."
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🤬 Мат: {on(m['swear'])}", callback_data="aggro:swear")],
        [InlineKeyboardButton(f"😈 Хамство: {on(m['rude'])}", callback_data="aggro:rude")],
        [InlineKeyboardButton("⛔ Выключить режим", callback_data="aggro:off")],
    ])
    return text, kb


async def aggro_callback(update, context):
    q = update.callback_query
    if not q or not q.message:
        return
    user = q.from_user
    if not is_admin(user.id, user.username, ADMIN_ID, ADMIN_USERNAME):
        await q.answer("Эти кнопки крутит только админ.", show_alert=True)
        return
    chat_id = q.message.chat.id
    action = (q.data or "").split(":", 1)[-1]
    if action in ("swear", "rude"):
        toggle(chat_id, action)
    elif action == "off":
        switch_off(chat_id)
    text, kb = panel(chat_id)
    try:
        await q.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
    except BadRequest:
        pass  # «message is not modified» — ничего не поменялось
    await q.answer()
