# Palabra Diaria Bot 🙏

Bot de Telegram que envía versículos bíblicos desde Google Sheets.

## Variables de entorno necesarias en Railway

| Variable | Valor |
|----------|-------|
| TELEGRAM_TOKEN | Token de @BotFather |
| SHEET_ID | ID de tu Google Sheet |
| GOOGLE_CREDENTIALS | JSON de credenciales de Google (todo en una línea) |

## Comandos del bot

- /start — Bienvenida
- /versiculo — Versículo al azar
- /idioma — Cambiar idioma (es/en/pt/fr)
- /programar HH:MM — Programar versículo diario
- /cancelar — Cancelar envío diario
- /ayuda — Lista de comandos
