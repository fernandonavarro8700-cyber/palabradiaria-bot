import logging
import random
import asyncio
from datetime import datetime
import pytz
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
import os
import json

# ── Configuración ──────────────────────────────────────────────────────────────
TOKEN = os.environ["TELEGRAM_TOKEN"]
SHEET_ID = os.environ["SHEET_ID"]
CREDENTIALS_JSON = os.environ["GOOGLE_CREDENTIALS"]
ZONA_HORARIA = "America/Argentina/Buenos_Aires"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Conexión a Google Sheets ───────────────────────────────────────────────────
def get_versiculos():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_dict = json.loads(CREDENTIALS_JSON)
    creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(SHEET_ID).get_worksheet(0)
    records = sheet.get_all_records()
    return records

def versiculo_aleatorio(idioma="es"):
    col_texto = {
        "es": "versiculo_es",
        "en": "versiculo_en",
        "pt": "versiculo_pt",
        "fr": "versiculo_fr",
    }
    col_promesa = {
        "es": "promesa_es",
        "en": "promesa_en",
        "pt": "promesa_pt",
        "fr": "promesa_fr",
    }
    registros = get_versiculos()
    registro = random.choice(registros)
    texto = registro.get(col_texto[idioma], "")
    referencia = registro.get("referencia", "")
    promesa = registro.get(col_promesa[idioma], "")
    
    mensaje = f'📖 *{referencia}*\n\n_{texto}_'
    if str(promesa).strip().lower() in ("true", "sí", "si", "yes", "1"):
        mensaje += "\n\n✨ _Este versículo es una promesa de Dios_"
    return mensaje

# ── Comandos ───────────────────────────────────────────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    nombre = update.effective_user.first_name
    texto = (
        f"¡Hola {nombre}! 🙏 Bienvenido a *Palabra Diaria*.\n\n"
        "Soy tu bot de versículos bíblicos. Esto es lo que puedo hacer:\n\n"
        "📖 /versiculo — Recibí un versículo al azar\n"
        "🌍 /idioma — Elegí el idioma\n"
        "⏰ /programar — Recibí tu versículo diario a una hora fija\n"
        "❌ /cancelar — Cancelar el envío diario\n"
        "ℹ️ /ayuda — Ver todos los comandos"
    )
    await update.message.reply_text(texto, parse_mode="Markdown")

async def ayuda(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = (
        "*Comandos disponibles:*\n\n"
        "📖 /versiculo — Versículo al azar (español)\n"
        "🌍 /idioma — Cambiar idioma (es/en/pt/fr)\n"
        "⏰ /programar HH\\:MM — Programar envío diario\n"
        "   Ejemplo: /programar 08:00\n"
        "❌ /cancelar — Cancelar envío diario\n"
        "ℹ️ /ayuda — Esta ayuda"
    )
    await update.message.reply_text(texto, parse_mode="Markdown")

async def versiculo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    idioma = context.user_data.get("idioma", "es")
    try:
        msg = versiculo_aleatorio(idioma)
        await update.message.reply_text(msg, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error obteniendo versículo: {e}")
        await update.message.reply_text("❌ Hubo un error al obtener el versículo. Intentá de nuevo.")

async def idioma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [
            InlineKeyboardButton("🇦🇷 Español", callback_data="idioma_es"),
            InlineKeyboardButton("🇺🇸 English", callback_data="idioma_en"),
        ],
        [
            InlineKeyboardButton("🇧🇷 Português", callback_data="idioma_pt"),
            InlineKeyboardButton("🇫🇷 Français", callback_data="idioma_fr"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🌍 Elegí tu idioma:", reply_markup=reply_markup)

async def seleccionar_idioma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    idioma_elegido = query.data.replace("idioma_", "")
    context.user_data["idioma"] = idioma_elegido
    nombres = {"es": "Español 🇦🇷", "en": "English 🇺🇸", "pt": "Português 🇧🇷", "fr": "Français 🇫🇷"}
    await query.edit_message_text(f"✅ Idioma cambiado a *{nombres[idioma_elegido]}*", parse_mode="Markdown")

async def programar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text(
            "⏰ Indicá la hora en formato HH:MM\nEjemplo: /programar 08:00"
        )
        return
    hora_str = context.args[0]
    try:
        hora, minuto = map(int, hora_str.split(":"))
        assert 0 <= hora <= 23 and 0 <= minuto <= 59
    except Exception:
        await update.message.reply_text("❌ Formato inválido. Usá HH:MM, por ejemplo: /programar 08:00")
        return

    chat_id = update.effective_chat.id
    idioma = context.user_data.get("idioma", "es")

    # Cancelar job anterior si existe
    jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    for job in jobs:
        job.schedule_removal()

    tz = pytz.timezone(ZONA_HORARIA)
    context.job_queue.run_daily(
        enviar_versiculo_diario,
        time=datetime.now(tz).replace(hour=hora, minute=minuto, second=0, microsecond=0).timetz(),
        chat_id=chat_id,
        name=str(chat_id),
        data={"idioma": idioma},
    )
    await update.message.reply_text(
        f"✅ ¡Listo! Vas a recibir tu versículo diario a las *{hora_str}* hs 🙏",
        parse_mode="Markdown"
    )

async def enviar_versiculo_diario(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    idioma = job.data.get("idioma", "es") if job.data else "es"
    try:
        msg = versiculo_aleatorio(idioma)
        await context.bot.send_message(chat_id=job.chat_id, text=msg, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error en envío diario: {e}")

async def cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    if jobs:
        for job in jobs:
            job.schedule_removal()
        await update.message.reply_text("❌ Envío diario cancelado.")
    else:
        await update.message.reply_text("No tenías ningún envío programado.")

# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("ayuda", ayuda))
    app.add_handler(CommandHandler("versiculo", versiculo))
    app.add_handler(CommandHandler("idioma", idioma))
    app.add_handler(CommandHandler("programar", programar))
    app.add_handler(CommandHandler("cancelar", cancelar))
    app.add_handler(CallbackQueryHandler(seleccionar_idioma, pattern="^idioma_"))
    logger.info("Bot iniciado ✅")
    app.run_polling()

if __name__ == "__main__":
    main()
