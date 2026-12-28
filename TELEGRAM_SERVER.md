# Server-side Telegram notifications

The static page saves notes to Supabase as before. Telegram delivery now runs from a server-side database webhook after a successful INSERT. Browser code must never contain a bot token.

Configure the server environment with TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, WEBHOOK_SECRET (at least 32 random characters), and optionally NOTIFICATION_DB and PORT. Keep these values outside Git and browser assets. Run python telegram_webhook.py behind an HTTPS reverse proxy.

Configure a Supabase Database Webhook for INSERT on public.notes. Send POST to the HTTPS /notify endpoint with Authorization set to Bearer followed by WEBHOOK_SECRET. This header belongs only in the server-side webhook configuration. Keep existing Supabase row-level policies in place.

Until configured, notes and QR links continue to work, but Telegram notifications are disabled. The webhook records each note ID before sending. Failed or uncertain sends stay pending and require manual reconciliation before any retry. The server does not automatically retry those records.

Previously published tokens must be rotated through BotFather. Removing a token from the current file does not remove it from Git history. Configure the replacement only on the server.
