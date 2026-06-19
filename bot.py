import datetime
import gspread
from google.oauth2.service_account import Credentials

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove
)

from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler
)

# =====================
# GOOGLE SHEETS
# =====================

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

creds = Credentials.from_service_account_file(
    "credentials.json",
    scopes=SCOPES
)

gc = gspread.authorize(creds)

TABLE_NAME = "Личний баланс 2026"

# =====================
# STATES
# =====================

CURRENCY, DESCRIPTION, AMOUNT, PERSON, CONFIRM = range(5)

# =====================
# KEYBOARDS
# =====================

MAIN_KB = ReplyKeyboardMarkup(
    [["➕ Добавить запись", "💰 Баланс EUR", "💰 Баланс UAH"]],
    resize_keyboard=True
)

CURRENCY_KB = ReplyKeyboardMarkup(
    [["EUR", "UAH"], ["❌ Отменить"]],
    resize_keyboard=True
)

PERSON_KB = ReplyKeyboardMarkup(
    [["Я", "Мама", "Папа"], ["❌ Отменить"]],
    resize_keyboard=True
)

CONFIRM_KB = ReplyKeyboardMarkup(
    [["✅ Подтвердить", "❌ Отменить"]],
    resize_keyboard=True
)

# =====================
# CANCEL
# =====================

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Отменено ❌",
        reply_markup=MAIN_KB
    )

    return ConversationHandler.END

# =====================
# START
# =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Готово 👇",
        reply_markup=MAIN_KB
    )

# =====================
# MAIN MENU
# =====================

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    if text == "➕ Добавить запись":
        await update.message.reply_text("Выбери валюту:", reply_markup=CURRENCY_KB)
        return CURRENCY

    if text == "💰 Баланс EUR":
        sheet = gc.open(TABLE_NAME).worksheet("EUR")

        msg = f"""
💰 BALANCE EUR

Баланс: {sheet.acell("D2").value}

Должно быть: {sheet.acell("E2").value} ---- {sheet.acell("E3").value}

--------------------------------------
Мама: {sheet.acell("G2").value}
Папа: {sheet.acell("H2").value}
Всего: {sheet.acell("I2").value}
"""
        await update.message.reply_text(msg, reply_markup=MAIN_KB)
        return ConversationHandler.END

    if text == "💰 Баланс UAH":
        sheet = gc.open(TABLE_NAME).worksheet("UAH")

        msg = f"""
💰 BALANCE UAH

Баланс: {sheet.acell("D2").value}
"""
        await update.message.reply_text(msg, reply_markup=MAIN_KB)
        return ConversationHandler.END

# =====================
# CURRENCY
# =====================

async def currency_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отменить":
        return await cancel(update, context)

    context.user_data["currency"] = update.message.text

    await update.message.reply_text(
        "Описание:",
        reply_markup=ReplyKeyboardRemove()
    )

    return DESCRIPTION

# =====================
# DESCRIPTION
# =====================

async def description_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отменить":
        return await cancel(update, context)

    context.user_data["description"] = update.message.text

    await update.message.reply_text("Введите сумму:")

    return AMOUNT

# =====================
# AMOUNT
# =====================

async def amount_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отменить":
        return await cancel(update, context)

    try:
        amount = float(update.message.text.replace(",", "."))
    except:
        await update.message.reply_text("Введите число")
        return AMOUNT

    context.user_data["amount"] = amount

    await update.message.reply_text(
        "Кому относится?",
        reply_markup=PERSON_KB
    )

    return PERSON

# =====================
# COLOR FUNCTION
# =====================

def paint_row(sheet, row, amount):
    if amount > 0:
        color = {
            "backgroundColor": {"red": 147/255, "green": 196/255, "blue": 125/255}
        }
    else:
        color = {
            "backgroundColor": {"red": 224/255, "green": 102/255, "blue": 102/255}
        }

    sheet.format(f"A{row}:C{row}", color)

# =====================
# PERSON
# =====================

async def person_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отменить":
        return await cancel(update, context)

    text = update.message.text
    data = context.user_data

    sheet = gc.open(TABLE_NAME).worksheet(data["currency"])

    amount = data["amount"]

    if text == "Я":
        old = str(sheet.acell("E2").value or "=0")
        old = "=" + old.lstrip("=")
        formula = old + f"+{amount}"
        target = "E2"

    elif text == "Мама":
        old = str(sheet.acell("G2").value or "=0")
        old = "=" + old.lstrip("=")
        formula = old + f"-{amount}"
        target = "G2"

    elif text == "Папа":
        old = str(sheet.acell("H2").value or "=0")
        old = "=" + old.lstrip("=")
        formula = old + f"-{amount}"
        target = "H2"

    else:
        return PERSON

    context.user_data["formula"] = formula
    context.user_data["target"] = target

    await update.message.reply_text(
        f"Сумма: {amount}\nКому: {text}",
        reply_markup=CONFIRM_KB
    )

    return CONFIRM

# =====================
# CONFIRM
# =====================

async def confirm_step(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Отменить":
        return await cancel(update, context)

    if update.message.text != "✅ Подтвердить":
        return CONFIRM

    data = context.user_data
    sheet = gc.open(TABLE_NAME).worksheet(data["currency"])

    date = datetime.datetime.now().strftime("%Y-%m-%d")

    sheet.append_row([
        date,
        data["description"],
        data["amount"]
    ])

    last_row = len(sheet.get_all_values())

    paint_row(sheet, last_row, data["amount"])

    sheet.update_acell(data["target"], data["formula"])

    context.user_data.clear()

    await update.message.reply_text(
        "Записано ✅",
        reply_markup=MAIN_KB
    )

    return ConversationHandler.END

# =====================
# APP
# =====================

app = ApplicationBuilder().token("8792678777:AAHpGldLl7m1Z4cYa5CwX_x8WS-mzLM5PuQ").build()

conv_handler = ConversationHandler(
    entry_points=[MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)],
    states={
        CURRENCY: [MessageHandler(filters.TEXT & ~filters.COMMAND, currency_step)],
        DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, description_step)],
        AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, amount_step)],
        PERSON: [MessageHandler(filters.TEXT & ~filters.COMMAND, person_step)],
        CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_step)],
    },
    fallbacks=[]
)

app.add_handler(CommandHandler("start", start))
app.add_handler(conv_handler)

print("Bot started")
app.run_polling()