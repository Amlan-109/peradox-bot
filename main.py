"""Peradox Telegram Bot entrypoint."""

from __future__ import annotations

import logging
from telegram import BotCommand, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from peradox.config import Settings
from peradox.db.database import Database
from peradox.db.repository import PeradoxRepository
from peradox.engine import batch as engine_batch
from peradox.handlers import account, admin, bulk, common, messaging
from peradox.handlers import settings as settings_handlers
from peradox.handlers.context import AppServices
from peradox.services.messaging import MessagingService, OtpService
from peradox.services.subscription import SubscriptionService

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("peradox")

USER_COMMANDS = [
    BotCommand("start", "Start or restart Peradox"),
    BotCommand("menu", "Show the main menu / restore buttons"),
    BotCommand("send", "Send a single authorized SMS"),
    BotCommand("bulksend", "Bulk recovery run"),
    BotCommand("bulkreset", "Drop paused batches and unblock new runs"),
    BotCommand("otp", "2FA OTP issuance & verification"),
    BotCommand("contacts", "Manage opt-in consent & STOP list"),
    BotCommand("files", "Download delivery & contact CSVs"),
    BotCommand("status", "View my stats & active plan"),
    BotCommand("proxy", "Proxy & recovery language settings"),
    BotCommand("log", "View delivery history"),
    BotCommand("setkey", "Manage / activate API key"),
    BotCommand("help", "Guide and help"),
    BotCommand("back", "Go back / cancel current input"),
    BotCommand("cancel", "Cancel input and return to menu"),
]


async def post_init(application: Application) -> None:
    """Initialize database, services, resume interrupted batches, set commands."""
    settings: Settings = application.bot_data["settings"]
    settings.ensure_directories()

    db = Database(settings.database_path, database_url=settings.database_url)
    conn = await db.connect()
    repo = PeradoxRepository(conn, fernet_key=settings.fernet_key)
    subscriptions = SubscriptionService(repo, settings)
    msg_service = MessagingService(repo, settings)
    otp_service = OtpService(repo, msg_service)

    application.bot_data["db"] = db
    application.bot_data["services"] = AppServices(
        settings=settings,
        repo=repo,
        subscriptions=subscriptions,
        messaging=msg_service,
        otp=otp_service,
    )
    await application.bot.set_my_commands(USER_COMMANDS)

    resumed = await engine_batch.resume_all(application.bot_data["services"], application.bot)
    logger.info(
        "%s initialized (db=%s, provider=%s, engine=%s, resumed=%s, admin=%s)",
        settings.bot_name,
        db.backend_name,
        settings.sms_provider,
        settings.bulk_engine,
        resumed,
        settings.admin_contact,
    )


async def post_shutdown(application: Application) -> None:
    """Stop running batches, close the browser, close the database."""
    for batch_id, task in list(engine_batch.RUNNING.items()):
        task.cancel()
    services = application.bot_data.get("services")
    if isinstance(services, AppServices):
        closer = getattr(services.messaging.provider, "shutdown", None)
        if closer:
            await closer()
    db = application.bot_data.get("db")
    if isinstance(db, Database):
        await db.close()


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log unhandled handler exceptions and tell the user instead of going silent."""
    logger.exception("Unhandled exception", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something broke while handling that. Try /menu."
            )
        except Exception:  # noqa: BLE001
            pass


def build_application(settings: Settings) -> Application:
    """Wire all commands, callbacks, and message handlers."""
    if not settings.bot_token or "replace-with-your" in settings.bot_token:
        raise ValueError("BOT_TOKEN is missing or still set to placeholder in .env.")

    app = (
        Application.builder()
        .token(settings.bot_token)
        .concurrent_updates(True)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.bot_data["settings"] = settings

    app.add_handler(CommandHandler("proxy", messaging.proxy_cmd))
    app.add_handler(CommandHandler("start", common.start_cmd))
    app.add_handler(CommandHandler("menu", messaging.menu_cmd))
    app.add_handler(CommandHandler(["back", "cancel"], common.back_or_cancel_cmd))
    app.add_handler(CommandHandler("help", common.help_cmd))
    app.add_handler(CommandHandler("status", account.account_cmd))
    app.add_handler(CommandHandler("log", account.history_cmd))
    app.add_handler(CommandHandler("setkey", account.setkey_cmd))
    app.add_handler(CommandHandler("files", account.files_cmd))
    app.add_handler(CommandHandler("send", messaging.single_sms_cmd))
    app.add_handler(CommandHandler("bulksend", messaging.bulk_sms_cmd))
    app.add_handler(CommandHandler("bulkreset", bulk.reset_batches_cmd))
    app.add_handler(CommandHandler("otp", messaging.otp_cmd))
    app.add_handler(CommandHandler("contacts", messaging.contacts_cmd))

    app.add_handler(CommandHandler("admin", admin.admin_cmd))
    app.add_handler(CommandHandler("genkey", admin.genkey_cmd))
    app.add_handler(CommandHandler("giftkey", admin.giftkey_cmd))
    app.add_handler(CommandHandler("revokegift", admin.revokegift_cmd))
    app.add_handler(CommandHandler("revokekey", admin.revokekey_cmd))
    app.add_handler(CommandHandler("payments", admin.payments_cmd))
    app.add_handler(CommandHandler("approve", admin.approve_payment_cmd))
    app.add_handler(CommandHandler("reject", admin.reject_payment_cmd))
    app.add_handler(CommandHandler("grant", admin.grant_cmd))
    app.add_handler(CommandHandler("ban", admin.ban_cmd))
    app.add_handler(CommandHandler("unban", admin.unban_cmd))
    app.add_handler(CommandHandler("user", admin.user_info_cmd))
    app.add_handler(CommandHandler("proxies", admin.proxies_cmd))
    app.add_handler(CommandHandler("stats", admin.global_stats_cmd))
    app.add_handler(CommandHandler("exportusers", admin.export_users_cmd))

    app.add_handler(CallbackQueryHandler(common.gate_verify_callback, pattern=r"^gate:verify$"))
    app.add_handler(CallbackQueryHandler(common.pref_callback, pattern=r"^pref:"))
    app.add_handler(CallbackQueryHandler(common.help_callback, pattern=r"^help:"))
    app.add_handler(CallbackQueryHandler(account.sub_callback, pattern=r"^sub:"))
    app.add_handler(CallbackQueryHandler(account.files_callback, pattern=r"^files:"))
    app.add_handler(CallbackQueryHandler(messaging.contacts_callback, pattern=r"^contacts:"))
    app.add_handler(CallbackQueryHandler(messaging.otp_callback, pattern=r"^otp:"))
    app.add_handler(CallbackQueryHandler(messaging.nav_callback, pattern=r"^nav:"))
    app.add_handler(CallbackQueryHandler(settings_handlers.proxy_callback, pattern=r"^proxy:"))
    app.add_handler(CallbackQueryHandler(settings_handlers.language_callback, pattern=r"^lang:"))
    app.add_handler(CallbackQueryHandler(bulk.bulk_callback, pattern=r"^bulk:"))

    app.add_handler(MessageHandler(filters.Document.ALL, messaging.handle_bulk_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, messaging.route_text_input))
    app.add_error_handler(on_error)
    return app


def main() -> None:
    """CLI entrypoint (webhooks on Render/cloud when WEBHOOK_URL is set, else polling)."""
    settings = Settings.from_env()
    app = build_application(settings)

    if settings.webhook_url:
        url_path = "telegram"
        full_webhook_url = f"{settings.webhook_url}/{url_path}"
        logger.info("Starting webhook server on 0.0.0.0:%s -> %s", settings.port, full_webhook_url)
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path=url_path,
            webhook_url=full_webhook_url,
            secret_token=settings.webhook_secret or None,
            drop_pending_updates=True,
        )
    else:
        logger.info("Starting long-polling mode...")
        app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()