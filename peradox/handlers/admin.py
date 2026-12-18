"""Admin-only commands restricted to configured ADMIN_IDS and ADMIN_USERNAMES."""

from __future__ import annotations

from functools import wraps
from html import escape
from typing import Callable, Coroutine, Any
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.handlers.context import ensure_user, get_services, reply_target
from peradox.services.exporter import write_users_csv


def admin_only(
    func: Callable[[Update, ContextTypes.DEFAULT_TYPE], Coroutine[Any, Any, None]],
) -> Callable[[Update, ContextTypes.DEFAULT_TYPE], Coroutine[Any, Any, None]]:
    """Decorator enforcing that the caller's numeric ID is in ADMIN_IDS."""

    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        tg_user = update.effective_user
        svc = get_services(context)
        if tg_user is None or not svc.settings.is_admin_id(tg_user.id):
            await reply_target(update, "⛔ Admin access required.")
            return
        await ensure_user(update, context)
        await func(update, context)

    return wrapper


@admin_only
async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/admin — Show admin command reference and quick metrics."""
    svc = get_services(context)
    stats = await svc.repo.get_global_stats()
    tg_user = update.effective_user
    uid_hint = f"\n<i>Your Telegram ID: <code>{tg_user.id}</code> (add to ADMIN_IDS in .env)</i>" if tg_user else ""
    await reply_target(
        update,
        (
            f"🛡 <b>{escape(svc.settings.bot_name)} Admin Panel</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"• Users: <b>{stats['total_users']}</b> | Active Keys: <b>{stats['active_keys']}</b>\n"
            f"• Unsold Keys: <b>{stats['unused_keys']}</b>\n"
            f"• Pending Payments: <b>{stats['pending_payments']}</b>\n"
            f"• Opt-In Contacts: <b>{stats['total_contacts']}</b>\n"
            f"• Gift Users: <b>{stats['gift_users']}</b>\n"
            f"• Sent: <b>{stats['total_sent']}</b> | Failed/Blocked: <b>{stats['total_failed']}</b>\n\n"
            f"<b>Commands:</b>\n"
            f"• <code>/genkey &lt;plan&gt; &lt;days&gt; [quota|unlimited] [count]</code>\n"
            f"• <code>/stock</code> — unsold keys per tier\n"
            f"• <code>/giftkey</code> — show the gift code, or grant it to a user\n"
            f"• <code>/revokegift &lt;user_id&gt;</code>\n"
            f"• <code>/revokekey &lt;key&gt; [unbind]</code>\n"
            f"• <code>/payments</code> — View pending payment requests\n"
            f"• <code>/approve &lt;req_id&gt; [plan] [days]</code>\n"
            f"• <code>/reject &lt;req_id&gt;</code>\n"
            f"• <code>/grant &lt;user_id&gt; &lt;credits&gt;</code>\n"
            f"• <code>/ban &lt;user_id&gt;</code> | <code>/unban &lt;user_id&gt;</code>\n"
            f"• <code>/user &lt;user_id&gt;</code>\n"
            f"• <code>/proxies [limit]</code> — users with a saved proxy\n"
            f"• <code>/stats</code> | <code>/exportusers</code>"
            f"{uid_hint}"
        ),
    )


@admin_only
async def genkey_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/genkey <plan> <days> [quota|unlimited] [count]"""
    args = context.args or []
    plan = args[0] if len(args) >= 1 else "weekly"
    try:
        days = int(args[1]) if len(args) >= 2 else 7
        quota = None if len(args) < 3 or args[2].lower() == "unlimited" else int(args[2])
        count = min(500, max(1, int(args[3]))) if len(args) >= 4 else 1
    except ValueError:
        await reply_target(update, "❌ Usage: <code>/genkey &lt;plan&gt; &lt;days&gt; [quota|unlimited] [count]</code>")
        return

    svc = get_services(context)
    admin_id = update.effective_user.id if update.effective_user else None
    keys = []
    for _ in range(count):
        k = await svc.subscriptions.create_key(
            plan_name=plan,
            duration_days=max(1, days),
            quota_limit=quota,
            created_by=admin_id,
        )
        keys.append(k["key_code"])

    quota_label = "Unlimited" if quota is None else str(quota)
    formatted = "\n".join(f"• <code>{escape(code)}</code>" for code in keys)
    await reply_target(
        update,
        f"🗝 <b>Generated {len(keys)} API Key(s)</b>\n• Plan: <b>{escape(plan)}</b> ({days}d, quota: {quota_label})\n\n{formatted}",
    )


@admin_only
async def stock_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/stock — Unsold key counts and the next few per tier."""
    svc = get_services(context)
    counts = await svc.repo.count_unsold_keys()
    if not counts:
        await reply_target(update, "📦 Stock is empty. Run <code>/genkey</code>.")
        return

    lines = ["📦 <b>Unsold Key Stock</b>\n"]
    total = 0
    for plan_name in sorted(counts):
        n = counts[plan_name]
        total += n
        lines.append(f"• <b>{escape(plan_name)}</b>: {n}")
        for row in await svc.repo.list_unsold_keys(plan_name, limit=3):
            lines.append(f"   <code>{escape(row['key_code'])}</code>")
    lines.append(f"\n<b>Total unsold: {total}</b>")
    await reply_target(update, "\n".join(lines))


@admin_only
async def giftkey_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/giftkey [user_id] — show the gift code, or grant it straight to a user."""
    svc = get_services(context)
    code = svc.settings.gift_key_code
    if not code:
        await reply_target(update, "⚠️ <code>GIFT_KEY_CODE</code> is not configured in environment.")
        return

    if not context.args:
        count = await svc.repo.count_gifts()
        await reply_target(
            update,
            (
                f"🎁 <b>Gift Code</b>\n\n"
                f"<code>{escape(code)}</code>\n\n"
                f"• Redeemed by: <b>{count}</b> user(s)\n"
                f"• Effect: unlimited use, no expiry, no channel prompt\n"
                f"• Anyone holding it can claim it once with /setkey\n\n"
                f"Grant directly: <code>/giftkey &lt;user_id&gt;</code>\n"
                f"Revoke: <code>/revokegift &lt;user_id&gt;</code>"
            ),
        )
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid user_id.")
        return
    target = await svc.repo.get_user(target_id)
    if target is None:
        await reply_target(update, "⚠️ User not found in database.")
        return
    if await svc.repo.redeem_gift(target_id, code):
        await reply_target(update, f"🎁 Gift granted to <code>{target_id}</code>.")
        try:
            await context.bot.send_message(
                chat_id=target_id,
                text="🎁 <b>Gift access activated.</b> Unlimited use, no expiry.",
                parse_mode=ParseMode.HTML,
            )
        except Exception:  # noqa: BLE001
            pass
    else:
        await reply_target(update, f"⚠️ <code>{target_id}</code> already has gift access.")


@admin_only
async def revokegift_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/revokegift <user_id>"""
    if not context.args:
        await reply_target(update, "❌ Usage: <code>/revokegift &lt;user_id&gt;</code>")
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid user_id.")
        return
    svc = get_services(context)
    if await svc.repo.revoke_gift(target_id):
        await reply_target(update, f"🚫 Gift access removed from <code>{target_id}</code>.")
        try:
            await context.bot.send_message(
                chat_id=target_id, text="🚫 Gift access removed. Back to normal quota."
            )
        except Exception:  # noqa: BLE001
            pass
    else:
        await reply_target(update, f"⚠️ <code>{target_id}</code> has no gift access.")


@admin_only
async def revokekey_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/revokekey <key> [unbind]"""
    if not context.args:
        await reply_target(update, "❌ Usage: <code>/revokekey &lt;key&gt; [unbind]</code>")
        return
    svc = get_services(context)
    key_code = context.args[0].strip().upper()
    unbind = len(context.args) > 1 and context.args[1].lower() == "unbind"
    await svc.repo.revoke_api_key(key_code, unbind=unbind)
    if unbind:
        await reply_target(
            update,
            f"♻️ Key <code>{escape(key_code)}</code> unbound and reset. It can be sold again.",
        )
    else:
        await reply_target(update, f"🚫 Revoked key <code>{escape(key_code)}</code>.")


@admin_only
async def payments_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/payments — List pending payment requests."""
    svc = get_services(context)
    pending = await svc.repo.list_pending_payments(limit=20)
    if not pending:
        await reply_target(update, "✅ No pending payment requests.")
        return
    lines = ["💳 <b>Pending Payment Requests</b>\n"]
    for req in pending:
        lines.append(
            f"• <b>#{req['id']}</b> | User <code>{req['user_id']}</code> | {escape(req['amount_label'])} | TX: <code>{escape(req['tx_reference'])}</code>"
        )
    lines.append("\nApprove: <code>/approve &lt;id&gt;</code> | Reject: <code>/reject &lt;id&gt;</code>")
    await reply_target(update, "\n".join(lines))


@admin_only
async def approve_payment_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/approve <req_id> [plan] [days]"""
    if not context.args:
        await reply_target(update, "❌ Usage: <code>/approve &lt;req_id&gt; [plan] [days]</code>")
        return
    try:
        req_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid arguments.")
        return

    svc = get_services(context)
    req = await svc.repo.get_payment_request(req_id)
    if req is None or req["status"] != "pending":
        await reply_target(update, "⚠️ Payment request not found or already resolved.")
        return

    plan = svc.settings.plan(context.args[1] if len(context.args) >= 2 else req["plan_name"])
    days = int(context.args[2]) if len(context.args) >= 3 else plan.days
    admin_id = update.effective_user.id if update.effective_user else 0

    key_row = await svc.subscriptions.create_key(
        plan_name=plan.code, duration_days=max(1, days), quota_limit=None, created_by=admin_id
    )
    await svc.repo.resolve_payment_request(req_id, "approved", admin_id, issued_key=key_row["key_code"])
    await reply_target(
        update,
        f"✅ Approved request <b>#{req_id}</b> ({plan.code}, {days}d). Issued key: <code>{escape(key_row['key_code'])}</code>",
    )
    try:
        await context.bot.send_message(
            chat_id=req["user_id"],
            text=(
                f"🎉 <b>Payment Approved (#{req_id})!</b>\n"
                f"Your API Key: <code>{escape(key_row['key_code'])}</code>\n"
                f"Activate it with: <code>/setkey {escape(key_row['key_code'])}</code>"
            ),
            parse_mode=ParseMode.HTML,
        )
    except Exception:  # noqa: BLE001
        pass


@admin_only
async def reject_payment_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/reject <req_id>"""
    if not context.args:
        await reply_target(update, "❌ Usage: <code>/reject &lt;req_id&gt;</code>")
        return
    try:
        req_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid request ID.")
        return

    svc = get_services(context)
    req = await svc.repo.get_payment_request(req_id)
    if req is None or req["status"] != "pending":
        await reply_target(update, "⚠️ Payment request not found or already resolved.")
        return
    admin_id = update.effective_user.id if update.effective_user else 0
    await svc.repo.resolve_payment_request(req_id, "rejected", admin_id)
    await reply_target(update, f"🚫 Rejected payment request <b>#{req_id}</b>.")
    try:
        await context.bot.send_message(
            chat_id=req["user_id"],
            text=f"❌ Payment request <b>#{req_id}</b> was rejected. Contact {svc.settings.admin_contact}.",
            parse_mode=ParseMode.HTML,
        )
    except Exception:  # noqa: BLE001
        pass


@admin_only
async def grant_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/grant <user_id> <credits>"""
    if len(context.args or []) < 2:
        await reply_target(update, "❌ Usage: <code>/grant &lt;user_id&gt; &lt;credits&gt;</code>")
        return
    try:
        target_id = int(context.args[0])
        credits = int(context.args[1])
    except ValueError:
        await reply_target(update, "❌ Invalid numeric arguments.")
        return
    svc = get_services(context)
    target = await svc.repo.get_user(target_id)
    if target is None:
        await reply_target(update, "⚠️ User not found in database.")
        return
    await svc.repo.add_bonus_credits(target_id, credits)
    await reply_target(update, f"✅ Granted <b>{credits}</b> bonus credits to <code>{target_id}</code>.")


@admin_only
async def ban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/ban <user_id>"""
    await _toggle_ban(update, context, banned=True)


@admin_only
async def unban_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/unban <user_id>"""
    await _toggle_ban(update, context, banned=False)


async def _toggle_ban(update: Update, context: ContextTypes.DEFAULT_TYPE, banned: bool) -> None:
    if not context.args:
        await reply_target(update, "❌ Provide a numeric user_id.")
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid user_id.")
        return
    svc = get_services(context)
    await svc.repo.set_user_banned(target_id, banned)
    label = "banned" if banned else "unbanned"
    await reply_target(update, f"✅ User <code>{target_id}</code> has been {label}.")


@admin_only
async def user_info_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/user <user_id>"""
    if not context.args:
        await reply_target(update, "❌ Usage: <code>/user &lt;user_id&gt;</code>")
        return
    try:
        target_id = int(context.args[0])
    except ValueError:
        await reply_target(update, "❌ Invalid user_id.")
        return
    svc = get_services(context)
    target = await svc.repo.get_user(target_id)
    if target is None:
        await reply_target(update, "⚠️ User not found.")
        return
    gift = await svc.repo.has_gift(target_id)
    await reply_target(
        update,
        (
            f"👤 <b>User {target['user_id']}</b> (@{escape(target['username'] or 'none')})\n"
            f"• Name: {escape(target['full_name'] or '')}\n"
            f"• Trial Used: {target['trial_used']} | Bonus: {target['bonus_credits']}\n"
            f"• Channel Bonus: {'yes' if target['channel_bonus_granted'] else 'no'}\n"
            f"• Gift: {'yes' if gift else 'no'}\n"
            f"• Active Key: <code>{escape(target['active_key'] or 'None')}</code>\n"
            f"• Proxy Mode: <b>{escape(target['proxy_mode'] or 'direct')}</b>\n"
            f"• Proxy URL: <code>{escape(target['proxy_url'] or 'None')}</code>\n"
            f"• Proxy Since: {escape((target['proxy_updated_at'] or 'None')[:19])}\n"
            f"• Sent: {target['total_sent']} | Failed: {target['total_failed']}\n"
            f"• Banned: {bool(target['is_banned'])}"
        ),
    )


@admin_only
async def proxies_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/proxies [limit] — every user with a saved proxy route."""
    svc = get_services(context)
    limit = 25
    if context.args:
        try:
            limit = max(1, min(50, int(context.args[0])))
        except ValueError:
            pass
    rows = await svc.repo.list_users_with_proxy(limit=limit)
    if not rows:
        await reply_target(update, "🌐 No users have a proxy saved.")
        return
    lines = [f"🌐 <b>Saved Proxies ({len(rows)})</b>\n"]
    for row in rows:
        lines.append(
            f"• <code>{row['user_id']}</code> (@{escape(row['username'] or 'none')}) "
            f"[{escape(row['proxy_mode'] or 'direct')}]\n"
            f"   <code>{escape(row['proxy_url'] or '')}</code>\n"
            f"   since {escape((row['proxy_updated_at'] or 'unknown')[:19])} · "
            f"sent {row['total_sent']} / failed {row['total_failed']}"
        )
    await reply_target(update, "\n".join(lines))


@admin_only
async def global_stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/stats — Global service metrics."""
    svc = get_services(context)
    s = await svc.repo.get_global_stats()
    await reply_target(
        update,
        (
            f"📈 <b>{escape(svc.settings.bot_name)} Global Stats</b>\n"
            f"• Total Users: <b>{s['total_users']}</b>\n"
            f"• Active Keys: <b>{s['active_keys']}</b> | Unused Keys: <b>{s['unused_keys']}</b>\n"
            f"• Gift Users: <b>{s['gift_users']}</b>\n"
            f"• Pending Payments: <b>{s['pending_payments']}</b>\n"
            f"• Opted-In Contacts: <b>{s['total_contacts']}</b>\n"
            f"• Messages Sent: <b>{s['total_sent']}</b>\n"
            f"• Failed / Blocked: <b>{s['total_failed']}</b>"
        ),
    )


@admin_only
async def export_users_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/exportusers — Export all users to CSV."""
    if not update.effective_message:
        return
    svc = get_services(context)
    svc.settings.ensure_directories()
    users = await svc.repo.list_all_users(limit=5000)
    out_path = write_users_csv(svc.settings.reports_dir / "users_export.csv", users)
    with out_path.open("rb") as fp:
        await update.effective_message.reply_document(
            document=fp,
            filename=out_path.name,
            caption=f"📥 Exported {len(users)} users",
        )