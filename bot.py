import logging
import asyncio
from datetime import datetime, time, date, timedelta
import pytz
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters
)
from database import Database

# ─── Настройки ───────────────────────────────────────────────
BOT_TOKEN = "8788921079:AAF75OywpyGyfSuFjm33vw39a0aH6q8T44w"
ADMIN_ID = 160953854
TIMEZONE = "Asia/Tashkent"

# ─── Логирование ─────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

db = Database()
tz = pytz.timezone(TIMEZONE)

# ─── Состояния диалога ───────────────────────────────────────
user_states = {}

# ─── Вспомогательные функции ─────────────────────────────────

def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID

def get_wife_id() -> int | None:
    return db.get_setting("wife_id")

def now_local() -> datetime:
    return datetime.now(tz)

def today_str() -> str:
    return now_local().strftime("%Y-%m-%d")

# ─── /start ──────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if is_admin(user_id):
        await update.message.reply_text(
            "👋 Привет, Админ!\n\n"
            "Доступные команды:\n"
            "➕ /addmed — добавить лекарство\n"
            "📋 /listmeds — список всех лекарств\n"
            "🗑 /deletemed — удалить лекарство\n"
            "👩 /setwife — задать ID жены\n"
            "📊 /report — сводка за сегодня\n"
            "📅 /reportdate — сводка за дату\n"
            "⏰ /sendmorning — отправить утренний список жене\n"
        )
    else:
        wife_id = get_wife_id()
        if wife_id and user_id == int(wife_id):
            await update.message.reply_text(
                "👋 Привет!\n\n"
                "Я буду напоминать тебе о приёме лекарств 💊\n"
                "Просто нажимай кнопку «Выпила» когда получишь напоминание.\n\n"
                "📋 /today — список лекарств на сегодня"
            )
        else:
            await update.message.reply_text("❌ У вас нет доступа к этому боту.")

# ─── /setwife ────────────────────────────────────────────────

async def cmd_setwife(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if context.args:
        wife_id = context.args[0]
        db.set_setting("wife_id", wife_id)
        await update.message.reply_text(f"✅ ID жены сохранён: {wife_id}")
    else:
        await update.message.reply_text(
            "Напиши команду с ID жены:\n/setwife 123456789\n\n"
            "Чтобы узнать ID — жена должна написать @userinfobot команду /start"
        )

# ─── /addmed — добавить лекарство ───────────────────────────

async def cmd_addmed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    user_states[update.effective_user.id] = {"step": "name"}
    await update.message.reply_text(
        "💊 Добавление лекарства\n\n"
        "Шаг 1/4: Напиши название лекарства или витамина:"
    )

async def handle_addmed_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        return
    state = user_states.get(user_id)
    if not state:
        return

    text = update.message.text.strip()
    step = state.get("step")

    if step == "name":
        state["name"] = text
        state["step"] = "times"
        await update.message.reply_text(
            f"✅ Название: {text}\n\n"
            "Шаг 2/4: Укажи время(я) приёма через запятую\n"
            "Пример: 08:00, 13:00, 20:00"
        )

    elif step == "times":
        times = [t.strip() for t in text.split(",")]
        valid = []
        for t in times:
            try:
                datetime.strptime(t, "%H:%M")
                valid.append(t)
            except ValueError:
                await update.message.reply_text(
                    f"❌ Неверный формат времени: {t}\nИспользуй формат ЧЧ:ММ (например 08:00)"
                )
                return
        state["times"] = valid
        state["step"] = "date_start"
        await update.message.reply_text(
            f"✅ Время приёма: {', '.join(valid)}\n\n"
            "Шаг 3/4: Дата начала курса (ДД.ММ.ГГГГ)\n"
            "Пример: 01.01.2025\n\n"
            "Или напиши «сегодня»"
        )

    elif step == "date_start":
        if text.lower() == "сегодня":
            date_start = now_local().strftime("%Y-%m-%d")
        else:
            try:
                date_start = datetime.strptime(text, "%d.%m.%Y").strftime("%Y-%m-%d")
            except ValueError:
                await update.message.reply_text("❌ Неверный формат. Введи дату как ДД.ММ.ГГГГ или «сегодня»")
                return
        state["date_start"] = date_start
        state["step"] = "date_end"
        await update.message.reply_text(
            f"✅ Дата начала: {text}\n\n"
            "Шаг 4/4: Дата окончания курса (ДД.ММ.ГГГГ)\n"
            "Пример: 30.01.2025\n\n"
            "Или напиши «бессрочно»"
        )

    elif step == "date_end":
        if text.lower() == "бессрочно":
            date_end = "2099-12-31"
        else:
            try:
                date_end = datetime.strptime(text, "%d.%m.%Y").strftime("%Y-%m-%d")
            except ValueError:
                await update.message.reply_text("❌ Неверный формат. Введи дату как ДД.ММ.ГГГГ или «бессрочно»")
                return
        state["date_end"] = date_end

        # Сохраняем в БД
        med_id = db.add_medication(
            name=state["name"],
            times=",".join(state["times"]),
            date_start=state["date_start"],
            date_end=date_end
        )
        del user_states[user_id]

        await update.message.reply_text(
            f"✅ Лекарство добавлено!\n\n"
            f"💊 {state['name']}\n"
            f"⏰ Время: {', '.join(state['times'])}\n"
            f"📅 С {state['date_start']} по {date_end if text.lower() != 'бессрочно' else 'бессрочно'}\n\n"
            f"ID лекарства: {med_id}"
        )

# ─── /listmeds ───────────────────────────────────────────────

async def cmd_listmeds(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    meds = db.get_all_medications()
    if not meds:
        await update.message.reply_text("📋 Список лекарств пуст.")
        return
    text = "📋 Все лекарства:\n\n"
    for m in meds:
        text += f"#{m['id']} 💊 {m['name']}\n"
        text += f"   ⏰ {m['times']}\n"
        text += f"   📅 {m['date_start']} → {m['date_end']}\n\n"
    await update.message.reply_text(text)

# ─── /deletemed ──────────────────────────────────────────────

async def cmd_deletemed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    meds = db.get_all_medications()
    if not meds:
        await update.message.reply_text("📋 Список лекарств пуст.")
        return
    keyboard = []
    for m in meds:
        keyboard.append([InlineKeyboardButton(
            f"🗑 #{m['id']} {m['name']}", callback_data=f"del_{m['id']}"
        )])
    await update.message.reply_text(
        "Выбери лекарство для удаления:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def callback_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        return
    med_id = int(query.data.split("_")[1])
    med = db.get_medication(med_id)
    db.delete_medication(med_id)
    await query.edit_message_text(f"✅ Лекарство «{med['name']}» удалено.")

# ─── /today — список на сегодня (для жены) ───────────────────

async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    wife_id = get_wife_id()
    if not (is_admin(user_id) or (wife_id and user_id == int(wife_id))):
        return
    await send_morning_summary(context, target_user=user_id)

# ─── Утренняя сводка ─────────────────────────────────────────

async def send_morning_summary(context: ContextTypes.DEFAULT_TYPE, target_user=None):
    wife_id = get_wife_id()
    send_to = target_user or (int(wife_id) if wife_id else None)
    if not send_to:
        return

    today = today_str()
    meds = db.get_medications_for_date(today)
    if not meds:
        await context.bot.send_message(
            chat_id=send_to,
            text="🌅 Доброе утро! На сегодня лекарств не назначено 🎉"
        )
        return

    text = "🌅 Доброе утро! План приёма лекарств на сегодня:\n\n"
    for m in meds:
        times = m['times'].split(",")
        text += f"💊 {m['name']}\n"
        for t in times:
            text += f"   ⏰ {t.strip()}\n"
        text += "\n"
    text += "Я буду напоминать тебе в каждое назначенное время 🔔"
    await context.bot.send_message(chat_id=send_to, text=text)

# ─── /sendmorning (вручную) ──────────────────────────────────

async def cmd_sendmorning(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    wife_id = get_wife_id()
    if not wife_id:
        await update.message.reply_text("❌ ID жены не задан. Используй /setwife")
        return
    await send_morning_summary(context, target_user=int(wife_id))
    await update.message.reply_text("✅ Утренний список отправлен жене.")

# ─── Напоминание о лекарстве ─────────────────────────────────

async def send_medication_reminder(context: ContextTypes.DEFAULT_TYPE, med: dict, remind_time: str):
    wife_id = get_wife_id()
    if not wife_id:
        return

    today = today_str()
    # Проверяем, не отмечено ли уже
    if db.is_taken(med['id'], today, remind_time):
        return

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton(
            "✅ Выпила",
            callback_data=f"taken_{med['id']}_{today}_{remind_time}"
        )
    ]])

    await context.bot.send_message(
        chat_id=int(wife_id),
        text=f"💊 Время принять лекарство!\n\n"
             f"*{med['name']}*\n"
             f"⏰ {remind_time}",
        parse_mode="Markdown",
        reply_markup=keyboard
    )

# ─── Callback «Выпила» ───────────────────────────────────────

async def callback_taken(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("✅ Отмечено! Молодец 💪")
    
    parts = query.data.split("_", 3)
    _, med_id, date_str, remind_time = parts
    med_id = int(med_id)

    med = db.get_medication(med_id)
    db.mark_taken(med_id, date_str, remind_time)

    await query.edit_message_text(
        f"✅ Отмечено — *{med['name']}* выпита!\n"
        f"⏰ {remind_time} · 📅 {date_str}",
        parse_mode="Markdown"
    )

# ─── /report — сводка за сегодня ─────────────────────────────

async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    await send_daily_report(context, target_user=update.effective_user.id, report_date=today_str())

# ─── /reportdate — сводка за конкретную дату ─────────────────

async def cmd_reportdate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if context.args:
        try:
            report_date = datetime.strptime(context.args[0], "%d.%m.%Y").strftime("%Y-%m-%d")
            await send_daily_report(context, target_user=update.effective_user.id, report_date=report_date)
        except ValueError:
            await update.message.reply_text("❌ Формат: /reportdate ДД.ММ.ГГГГ\nПример: /reportdate 15.01.2025")
    else:
        await update.message.reply_text("Использование: /reportdate ДД.ММ.ГГГГ\nПример: /reportdate 15.01.2025")

# ─── Формирование и отправка сводки ─────────────────────────

async def send_daily_report(context: ContextTypes.DEFAULT_TYPE, target_user: int, report_date: str):
    meds = db.get_medications_for_date(report_date)
    if not meds:
        await context.bot.send_message(
            chat_id=target_user,
            text=f"📊 Сводка за {report_date}\n\nЛекарств на этот день не было назначено."
        )
        return

    taken_list = []
    missed_list = []

    for m in meds:
        times = [t.strip() for t in m['times'].split(",")]
        for t in times:
            if db.is_taken(m['id'], report_date, t):
                taken_list.append(f"✅ {m['name']} — {t}")
            else:
                missed_list.append(f"❌ {m['name']} — {t}")

    text = f"📊 Сводка за {report_date}\n\n"
    if taken_list:
        text += "✅ *Принято:*\n" + "\n".join(taken_list) + "\n\n"
    if missed_list:
        text += "❌ *Пропущено / не отмечено:*\n" + "\n".join(missed_list)

    total = len(taken_list) + len(missed_list)
    pct = int(len(taken_list) / total * 100) if total > 0 else 0
    text += f"\n\n📈 Выполнено: {len(taken_list)}/{total} ({pct}%)"

    await context.bot.send_message(chat_id=target_user, text=text, parse_mode="Markdown")

# ─── Планировщик задач ───────────────────────────────────────

async def scheduler(context: ContextTypes.DEFAULT_TYPE):
    now = now_local()
    current_time = now.strftime("%H:%M")
    today = today_str()

    # Утренняя сводка в 08:00
    if current_time == "08:00":
        await send_morning_summary(context)

    # Вечерняя сводка в 21:00
    if current_time == "21:00":
        wife_id = get_wife_id()
        if wife_id:
            await send_daily_report(context, target_user=ADMIN_ID, report_date=today)

    # Напоминания о лекарствах
    meds = db.get_medications_for_date(today)
    for m in meds:
        times = [t.strip() for t in m['times'].split(",")]
        if current_time in times:
            await send_medication_reminder(context, m, current_time)

# ─── Обработчик текстовых сообщений ─────────────────────────

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in user_states:
        await handle_addmed_dialog(update, context)

# ─── Запуск ──────────────────────────────────────────────────

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Команды
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("setwife", cmd_setwife))
    app.add_handler(CommandHandler("addmed", cmd_addmed))
    app.add_handler(CommandHandler("listmeds", cmd_listmeds))
    app.add_handler(CommandHandler("deletemed", cmd_deletemed))
    app.add_handler(CommandHandler("today", cmd_today))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("reportdate", cmd_reportdate))
    app.add_handler(CommandHandler("sendmorning", cmd_sendmorning))

    # Callbacks
    app.add_handler(CallbackQueryHandler(callback_taken, pattern=r"^taken_"))
    app.add_handler(CallbackQueryHandler(callback_delete, pattern=r"^del_"))

    # Текстовые сообщения
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # Планировщик — каждую минуту
    app.job_queue.run_repeating(scheduler, interval=60, first=10)

    logger.info("Бот запущен!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
