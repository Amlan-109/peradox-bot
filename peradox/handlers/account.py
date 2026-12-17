"""Account, API key redemption, payment request, stats, history, and CSV export handlers."""

from __future__ import annotations

from datetime import datetime
from html import escape
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.db.repository import utcnow
from peradox.handlers.context import (
    check_channel_gate,
    clear_pending_state,
    ensure_user,
    get_services,
    reply_target,
)
from peradox.i18n import t
from peradox.keyboards import (
    build_account_keyboard,
    build_files_keyboard,
    build_main_reply_keyboard,
    build_plan_keyboard,
)
from peradox.services.exporter import write_contacts_csv, write_logs_csv


async def account_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/status or My Account / My Stats handler."""
    user = await ensure_user(update, context)
    if user is None:
        return
    # Advisory gate: only a ban stops here.
    if not await check_channel_gate(update, context, user):
        return

    svc = get_services(context)
    active_key = await svc.subscriptions.get_active_subscription(user)
    gift = await svc.repo.has_gift(user["user_id"])
    is_admin = svc.settings.is_admin_id(user["user_id"])
    trial_left = svc.subscriptions.trial_remaining(user)

    if is_admin:
        plan_block = "• Plan: <b>Admin</b>\n• Quota: <b>Unlimited</b>"
    elif gift:
        plan_block = (
            f"• Plan: <b>Gift</b>\n"
            f"• Key: <code>{escape(svc.settings.gift_key_code)}</code>\n"
            f"• Quota: <b>Unlimited</b>"
        )
    elif active_key:
        limit_str = "Unlimited" if active_key["quota_limit"] is None else str(active_key["quota_limit"])
        expires_raw = str(active_key["expires_at"] or "")
        try:
            days_left = max(0, (datetime.fromisoformat(expires_raw) - utcnow()).days)
        except ValueError:
            days_left = 0
        plan_block = (
            f"• Plan: <b>{escape(active_key['plan_name'])}</b>\n"
            f"• API Key: <code>{escape(active_key['key_code'])}</code>\n"
            f"• Key Usage: <b>{active_key['quota_used']} / {limit_str}</b>\n"
            f"• Days Left: <b>{days_left}</b>\n"
            f"• Expires: <code>{escape(expires_raw[:19])} UTC</code>"
        )
    else:
        plan_block = (
            f"• Plan: <b>Free Trial</b>\n"
            f"• Trial Remaining: <b>{trial_left} / {svc.settings.free_trial_limit}</b>\n"
            f"• Bonus Credits: <b>{user['bonus_credits']}</b>"
        )

    text = (
        f"🔑 <b>{escape(svc.settings.bot_name)} Account &amp; Stats</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• User ID: <code>{user['user_id']}</code>\n"
        f"• Username: @{escape(user['username'] or 'none')}\n"
        f"• Language: <code>{user['language']}</code> | TZ: <code>{escape(user['timezone'])}</code>\n"
        f"• Channel: <code>{escape(user['preferred_channel'])}</code>\n\n"
        f"{plan_block}\n\n"
        f"📊 <b>Lifetime Delivery</b>\n"
        f"• Sent: <b>{user['total_sent']}</b> | Failed/Blocked: <b>{user['total_failed']}</b>"
    )
    await reply_target(update, text, reply_markup=build_account_keyboard())


async def history_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/log or History handler."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return

    svc = get_services(context)
    rows = await svc.repo.list_user_logs(user["user_id"], limit=15)
    if not rows:
        await reply_target(
            update,
            "📜 <b>Delivery History</b>\n\nNo message deliveries recorded yet.",
            reply_markup=build_main_reply_keyboard(),
        )
        return

    lines = ["📜 <b>Recent Delivery History (Last 15)</b>\n"]
    for row in rows:
        icon = "✅" if row["status"] == "sent" else "🚫" if row["status"] == "blocked_consent" else "❌"
        stamp = str(row["created_at"])[:19].replace("T", " ")
        lines.append(
            f"{icon} <code>{escape(row['recipient'])}</code> [{escape(row['mode'])}/{escape(row['status'])}] — {stamp}"
        )
    await reply_target(update, "\n".join(lines), reply_markup=build_main_reply_keyboard())


async def setkey_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/setkey [KEY] handler — reachable for brand-new users."""
    user = await ensure_user(update, context)
    if user is None:
        return
    # Advisory only: never blocks, or new users cannot redeem.
    if not await check_channel_gate(update, context, user):
        return

    if context.args:
        await process_key_redemption(update, context, user, context.args[0])
        return

    context.user_data["awaiting"] = "setkey"
    await reply_target(update, t(user["language"], "ask_setkey"))


async def process_key_redemption(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user: dict,
    raw_key: str,
) -> None:
    """Redeem a submitted API key or the gift code, and reply with the outcome."""
    svc = get_services(context)
    ok, status, key_row = await svc.subscriptions.redeem_key(user["user_id"], raw_key)
    clear_pending_state(context)
    lang = user["language"]

    if ok and key_row:
        if status == "gift":
            await reply_target(
                update,
                t(lang, "gift_redeemed", key=escape(key_row["key_code"])),
                reply_markup=build_main_reply_keyboard(),
            )
            return
        quota_label = "Unlimited" if key_row["quota_limit"] is None else str(key_row["quota_limit"])
        await reply_target(
            update,
            t(
                lang,
                "key_activated",
                key=escape(key_row["key_code"]),
                plan=escape(key_row["plan_name"]),
                quota=quota_label,
                expires=escape(str(key_row["expires_at"])[:19] + " UTC"),
            ),
            reply_markup=build_main_reply_keyboard(),
        )
        return

    key_map = {
        "invalid": "key_invalid",
        "revoked": "key_revoked",
        "already_used": "key_used",
        "expired": "key_expired",
        "gift_already": "gift_already",
    }
    await reply_target(
        update,
        t(lang, key_map.get(status, "key_invalid")),
        reply_markup=build_main_reply_keyboard(),
    )


async def start_buy_key_flow(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Open the tier picker."""
    user = await ensure_user(update, context)
    if user is None:
        return
    context.user_data.pop("draft_plan", None)
    await reply_target(
        update,
        t(user["language"], "choose_plan"),
        reply_markup=build_plan_keyboard(),
    )


async def start_plan_payment(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    plan_code: str,
) -> None:
    """Lock in the chosen tier and ask for the transaction reference."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    plan = svc.settings.plan(plan_code)
    context.user_data["draft_plan"] = plan.code
    context.user_data["awaiting"] = "payment_tx"
    await reply_target(
        update,
        t(
            user["language"],
            "ask_payment_tx",
            plan=f"{plan.days} days",
            price=plan.price_label,
            admin=svc.settings.admin_contact,
        ),
    )


async def handle_payment_tx_input(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict, tx_ref: str
) -> None:
    """Persist the user's payment reference and notify admins."""
    svc = get_services(context)
    plan = svc.settings.plan(context.user_data.get("draft_plan"))
    req = await svc.repo.create_payment_request(
        user_id=user["user_id"],
        plan_name=plan.code,
        amount_label=plan.price_label,
        tx_reference=tx_ref,
    )
    clear_pending_state(context)
    context.user_data.pop("draft_plan", None)
    await reply_target(
        update,
        t(
            user["language"],
            "payment_submitted",
            req_id=req["id"],
            plan=f"{plan.days} days",
            admin=svc.settings.admin_contact,
        ),
        reply_markup=build_main_reply_keyboard(),
    )

    for admin_id in svc.settings.admin_ids:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"💳 <b>New Payment Request #{req['id']}</b>\n"
                    f"• User: <code>{user['user_id']}</code> (@{escape(user['username'] or 'none')})\n"
                    f"• Plan: {plan.days} days — {escape(req['amount_label'])}\n"
                    f"• TX Ref: <code>{escape(req['tx_reference'])}</code>\n\n"
                    f"Approve with: <code>/approve {req['id']}</code> or reject: <code>/reject {req['id']}</code>"
                ),
                parse_mode=ParseMode.HTML,
            )
        except Exception:  # noqa: BLE001
            continue


async def files_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/files or Delivery Reports menu."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    await reply_target(
        update,
        "📁 <b>Delivery &amp; Consent Reports</b>\nChoose a CSV export to download:",
        reply_markup=build_files_keyboard(),
    )


async def files_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Generate and send CSV reports for sent logs, failed logs, or contacts."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None or not query.message:
        return
    svc = get_services(context)
    svc.settings.ensure_directories()

    kind = query.data.split(":", 1)[1]
    uid = user["user_id"]
    if kind == "sent":
        rows = await svc.repo.list_user_logs(uid, limit=1000, status="sent")
        out_path = write_logs_csv(svc.settings.reports_dir / f"delivered_{uid}.csv", rows)
        caption = f"📥 Delivered message logs ({len(rows)} rows)"
    elif kind == "failed":
        all_rows = await svc.repo.list_user_logs(uid, limit=1000)
        rows = [r for r in all_rows if r["status"] != "sent"]
        out_path = write_logs_csv(svc.settings.reports_dir / f"failed_blocked_{uid}.csv", rows)
        caption = f"📥 Failed / consent-blocked logs ({len(rows)} rows)"
    else:
        rows = await svc.repo.list_contacts(uid, limit=1000)
        out_path = write_contacts_csv(svc.settings.reports_dir / f"contacts_{uid}.csv", rows)
        caption = f"📥 Opt-in / opt-out contacts ({len(rows)} rows)"

    with out_path.open("rb") as fp:
        await query.message.reply_document(document=fp, filename=out_path.name, caption=caption)


async def sub_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `sub:buy`, `sub:plan:<code>`, and `sub:setkey` inline callbacks."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    if action == "buy":
        await start_buy_key_flow(update, context)
    elif action == "plan" and len(parts) > 2:
        await start_plan_payment(update, context, parts[2])
    elif action == "setkey":
        user = await ensure_user(update, context)
        if user:
            context.user_data["awaiting"] = "setkey"
            await reply_target(update, t(user["language"], "ask_setkey"))