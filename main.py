import asyncio
import os, logging, requests, html, secrets, asyncio, json
from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters
from telegram.request import HTTPXRequest

def load_env():
    if os.path.exists(".env"):
        for line in open(".env"):
            line=line.strip()
            if line and not line.startswith("#") and "=" in line:
                k,v=line.split("=",1)
                os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))

load_env()
TOKEN=os.getenv("BOT_TOKEN")
URL=os.getenv("SUPABASE_URL","").rstrip("/")
KEY=os.getenv("SUPABASE_SECRET_KEY")
ADMINS={x.strip() for x in os.getenv("ADMINS","").split(",") if x.strip()}
SUPPORT=os.getenv("SUPPORT_URL","https://t.me/PSTRUSTBOIL")
PAY=os.getenv("PAYMENT_BASE_URL","https://tickai.online/pay").rstrip("/")
CHANNEL_ID = -1005764337173
logging.basicConfig(level=logging.INFO)
H={"apikey":KEY,"Authorization":f"Bearer {KEY}","Content-Type":"application/json","Prefer":"return=representation"}

GOLD=""
def safe(x):
    return html.escape(str(x or ""),quote=True)

_PS_HTTP = requests.Session()

def db(method,table,params=None,data=None):
    r=_PS_HTTP.request(method,f"{URL}/rest/v1/{table}",headers=H,params=params,json=data,timeout=20)
    if not r.ok:
        print("\nSUPABASE ERROR STATUS:", r.status_code)
        print("SUPABASE ERROR BODY:", r.text[:3000])
        r.raise_for_status()
    return r.json() if r.text else []

def money(x):
    return f"₹{float(x or 0):,.2f}"

def button(label,action):
    return B(label,callback_data=action)


def force_join_keys():
    return K([
        [B("📢 JOIN PS VERIFY CHANNEL", url="https://t.me/PSVERIFY")],
        [button("✅ VERIFY JOIN", "verify_join")]
    ])


def force_join_text():
    return (
        "<b>🔒 CHANNEL SUBSCRIPTION REQUIRED</b>\n\n"
        "Please join our official channel to access PS TRUST.\n\n"
        "1. Click JOIN CHANNEL.\n"
        "2. Join the channel.\n"
        "3. Click VERIFY JOIN.\n\n"
        "<i>Joining our channel is mandatory.</i>"
    )


CHANNEL_MEMBER_CACHE = {}
CHANNEL_CACHE_TTL = 30

# PS TRUST: Disable Coupon, Flash Sale and Low Stock keyboards
_TGKeyboard = K

def K(rows):
    blocked = ("admin_coupon", "admin_flash", "admin_stock_alert")
    cleaned = []

    for row in rows:
        kept = []
        for btn in row:
            callback = str(getattr(btn, "callback_data", "") or "").lower()
            label = str(getattr(btn, "text", "") or "").lower()
            url = str(getattr(btn, "url", "") or "").lower()

            if any(callback.startswith(x) for x in blocked):
                continue

            danger = ("cancel", "delete", "reject", "remove")
            success = (
                "confirm", "approve", "delivered", "activate",
                "prime video", "customer support", "support",
                "buy now", "purchase", "pay securely", "verify",
                "checkout", "place order"
            )

            if any(x in label for x in danger) or any(
                callback.startswith(x) for x in ("cancel_", "delete_", "reject_")
            ):
                style = "danger"
            elif (
                any(x in label for x in success)
                or any(callback.startswith(x) for x in (
                    "buy_", "purchase_", "checkout_", "cashfree_pay:",
                    "wallet_pay", "verify_join"
                ))
                or "support" in url
            ):
                style = "success"
            else:
                style = "primary"

            try:
                data = btn.to_dict()
                data["style"] = style
                btn = B(**data)
            except Exception:
                pass

            kept.append(btn)

        if kept:
            cleaned.append(kept)

    return _TGKeyboard(cleaned)


async def channel_joined(bot, user_id, force_refresh=False):
    import time

    now = time.monotonic()
    cached = CHANNEL_MEMBER_CACHE.get(user_id)

    if not force_refresh and cached and now - cached[0] < CHANNEL_CACHE_TTL:
        return cached[1]

    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        joined = (
            member.status in ("creator", "administrator", "member")
            or (
                member.status == "restricted"
                and bool(getattr(member, "is_member", False))
            )
        )
        CHANNEL_MEMBER_CACHE[user_id] = (now, joined)
        return joined

    except Exception:
        logging.exception("Channel membership verification failed")
        return False



def home_keys():
    return K([
        [button("✦ EXPLORE PREMIUM PRODUCTS ✦", "categories")],
        [button("💰 WALLET", "wallet"), button("🎁 REFER & EARN", "referral")],
        [button("📦 MY ORDERS", "orders"), button("👤 MY ACCOUNT", "account")],
        [B("💬 CUSTOMER SUPPORT", url=SUPPORT)]
    ])

def brand():
    return "<b>PS TRUST</b>\n<i>Your Digital World. Your Trusted Zone.</i>"



async def home_text(uid, username=None, first_name=None):
    name = safe(first_name or username or "Valued Customer")

    return (
        f"👋 <b>Hi {name}</b>\n\n"
        "🎉 Welcome to <b>PS TRUST</b>\n\n"
        "⚡ Premium digital products with instant delivery\n\n"
        "<blockquote>"
        "🛍️ <b>Shop</b> – Browse &amp; buy premium products\n"
        "💰 <b>Deposit</b> – Add balance via UPI (₹ INR) 🇮🇳\n"
        "📸 <b>My Profile</b> – Balance, Orders &amp; Settings\n"
        "🤝 <b>Support</b> – Contact Admin\n"
        "👑 <b>Owner:</b> @PSTRUSTBOIL"
        "</blockquote>\n\n"
        "🔐 Fast • Secure • Automated 🚀\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "<i>Thank you for choosing PS TRUST.</i>\n"
        "<i>Enjoy your shopping experience!</i> 💎"
    )

async def show(q,text,keys=None):
    if isinstance(text, str):
        text = text.replace(r"\\n", "\\n")
    if q.message and q.message.photo:
        await q.message.delete()
        await q.get_bot().send_message(
            chat_id=q.message.chat_id,
            text=text,
            parse_mode="HTML",
            reply_markup=keys,
            disable_web_page_preview=True
        )
    else:
        await q.edit_message_text(
            text,
            parse_mode="HTML",
            reply_markup=keys,
            disable_web_page_preview=True
        )

async def customer(uid):
    rows=db("GET","pst_customers",{"select":"id,phone","telegram_user_id":f"eq.{uid}","limit":"1"})
    return rows[0] if rows else None


async def register(user):
    rows=db("GET","pst_customers",{"select":"id","telegram_user_id":f"eq.{user.id}","limit":"1"})
    payload={"telegram_user_id":user.id,"username":user.username,"full_name":user.full_name}
    if rows:
        db("PATCH","pst_customers",{"id":f"eq.{rows[0]['id']}"},payload)
    else:
        db("POST","pst_customers",data=payload)



async def start(u,c):
    uid = u.effective_user.id

    if str(uid) not in ADMINS and not await channel_joined(c.bot, uid):
        return await u.message.reply_text(
            force_join_text(),
            parse_mode="HTML",
            reply_markup=force_join_keys()
        )

    existing = await customer(uid)

    try:
        await register(u.effective_user)
    except Exception:
        logging.exception("Customer registration")

    payload = c.args[0] if c.args else ""

    if payload.startswith("p_"):
        pid = payload[2:]
        rows = db("GET", "pst_products", {
            "select": "*", "id": f"eq.{pid}",
            "is_active": "eq.true", "limit": "1"
        }) or []
        if not rows:
            await u.message.reply_text("This product is currently unavailable.")
            return
        p = rows[0]
        stock = p.get("stock_quantity")
        available = stock is None or (str(stock).isdigit() and int(stock) > 0)
        text = (
            "<b>PS TRUST</b>\n<i>PRODUCT DETAILS</i>\n\n"
            f"<b>{safe(p['name'])}</b>\n"
            f"{safe(p.get('description') or 'A premium digital product from PS TRUST.')}\n\n"
            "<b>PRICING</b>\n"
            f"<b>{money(0) if q.from_user.id == 8706161602 else money(p['price'])}</b>"
        )
        old = p.get("compare_at_price")
        if q.from_user.id != 8706161602 and old and float(old) > float(p["price"]):
            text += f"  <s>{money(old)}</s>"
        text += (
            "\n\n<b>AVAILABILITY</b>\n"
            + ("Available" if available else "Currently out of stock")
            + "\n\n<i>Thank you for shopping with PS TRUST.</i>"
        )
        keys = []
        if available:
            if q.from_user.id == 8706161602:
                keys.append([button("🎁 FREE ADMIN PURCHASE", "admin_free_buy:" + str(p["id"]))])
            else:
                keys.append([button("PURCHASE NOW", f"buy:{p['id']}")])
        keys.extend([
            [button("BACK TO PRODUCTS", "products")],
            [button("VIEW COLLECTIONS", "categories")]
        ])
        await u.message.reply_text(
            text, parse_mode="HTML", reply_markup=K(keys),
            disable_web_page_preview=True
        )
        return
    if not existing and payload.startswith("ref_"):
        referrer_id = payload[4:]
        try:
            own = await customer(uid)
            if own and str(own["id"]) != referrer_id:
                referrers = db("GET", "pst_customers", {
                    "select": "id",
                    "id": f"eq.{referrer_id}",
                    "limit": "1"
                }) or []
                if referrers:
                    db("POST", "pst_referrals", data={
                        "referrer_customer_id": str(referrers[0]["id"]),
                        "referred_customer_id": str(own["id"]),
                        "status": "registered",
                        "reward_amount": 0
                    })
        except Exception:
            logging.exception("Referral registration failed")

    text = await home_text(uid, u.effective_user.username, u.effective_user.first_name)
    await u.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=home_keys(),
        disable_web_page_preview=True
    )

async def categories(q):
    try:
        cats = db("GET", "pst_categories", {
            "select": "id,name",
            "is_active": "eq.true",
            "order": "name.asc",
            "limit": "30"
        }) or []
        rows = db("GET", "pst_products", {
            "select": "category_id",
            "is_active": "eq.true",
            "limit": "1000"
        }) or []
    except Exception:
        logging.exception("Collections loading failed")
        cats, rows = [], []

    ids = {str(x["category_id"]) for x in rows if x.get("category_id")}
    keys = []

    for cat in cats:
        if str(cat["id"]) in ids:
            keys.append([button("›  " + str(cat["name"]), "cat:" + str(cat["id"]))])

    keys.append([button("VIEW ALL PRODUCTS", "products")])
    keys.append([button("BACK TO HOME", "home")])

    text = (
        "<b>PS TRUST</b>\n"
        "<i>THE DIGITAL COLLECTION</i>\n\n"
        "<b>Our Collections</b>\n"
        "Explore carefully selected digital products across our categories."
    )

    if not ids:
        text += "\n\n<i>Our collections are being updated. Please check back soon.</i>"

    await show(q, text, K(keys))

_PS_FLASH_CACHE = {"at": 0, "rows": []}

def _ps_get_flash_price_v1(product):
    try:
        import time
        from datetime import datetime, timezone

        base = float(product.get("price") or 0)
        pid = str(product.get("id") or "")
        if not pid:
            return base

        now_ts = time.time()
        if now_ts - _PS_FLASH_CACHE["at"] > 10:
            _PS_FLASH_CACHE["rows"] = db("GET", "pst_flash_sales", {
                "select": "product_id,discount_type,discount_value,starts_at,ends_at",
                "is_active": "eq.true",
                "limit": "5000"
            }) or []
            _PS_FLASH_CACHE["at"] = now_ts

        now = datetime.now(timezone.utc)
        best = base

        for sale in _PS_FLASH_CACHE["rows"]:
            if str(sale.get("product_id")) != pid:
                continue

            def parse_dt(value):
                if not value:
                    return None
                dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt

            start = parse_dt(sale.get("starts_at"))
            end = parse_dt(sale.get("ends_at"))

            if start and now < start:
                continue
            if end and now > end:
                continue

            value = float(sale.get("discount_value") or 0)
            kind = str(sale.get("discount_type") or "").lower()

            if kind in ("percentage", "percent"):
                price = base * (1 - value / 100)
            elif kind == "fixed":
                price = base - value
            else:
                continue

            best = min(best, max(0, price))

        return best
    except Exception:
        logging.exception("Flash sale price lookup failed")
        return float(product.get("price") or 0)


async def products(q, cat=None, offset=0, c=None):
    page_size = 12
    params = {
        "select": "id,name,price,compare_at_price,stock_quantity,category_id",
        "is_active": "eq.true",
        "order": "created_at.desc",
        "limit": str(page_size + 1),
        "offset": str(offset)
    }

    if cat and cat != "all":
        params["category_id"] = "eq." + str(cat)

    try:
        rows = db("GET", "pst_products", params) or []
    except Exception:
        logging.exception("Product catalogue loading failed")
        return await show(
            q,
            "<b>PS TRUST | PREMIUM COLLECTION</b>\n\nUnable to load products. Please try again.",
            K([[button("RETRY", "products")],
               [button("BACK TO HOME", "home")]])
        )

    has_next = len(rows) > page_size
    rows = rows[:page_size]
    keys = []

    for item in rows:
        stock = item.get("stock_quantity")
        available = stock is None or (
            str(stock).isdigit() and int(stock) > 0
        )

        if stock is None:
            stock_label = "IN STOCK"
        elif str(stock).isdigit() and int(stock) > 0:
            stock_label = f"STOCK {int(stock)}"
        else:
            stock_label = "SOLD OUT"

        icon = "🟩" if available else "🟥"
        name = str(item.get("name") or "Digital Product").strip()
        price = money(0) if q.from_user.id == 8706161602 else money(_ps_get_flash_price_v1(item))

        # Keep button text compact and readable on mobile.
        max_name = max(12, 48 - len(price) - len(stock_label))
        if len(name) > max_name:
            name = name[:max_name - 1].rstrip() + "…"

        label = f"{icon} {name} · {price} · {stock_label}"
        keys.append([button(label, f"p:{item['id']}")])

    if has_next:
        keys.append([
            button("NEXT PRODUCTS  →", f"pg:{cat or 'all'}:{offset + page_size}")
        ])

    if offset > 0:
        keys.append([
            button("← PREVIOUS PRODUCTS", f"pg:{cat or 'all'}:{max(0, offset-page_size)}")
        ])

    keys.extend([
        [button("BROWSE COLLECTIONS", "collections")],
        [button("🏠 HOME", "home")]
    ])

    text = (
        "<b>PS TRUST | PREMIUM DIGITAL STORE</b>\n"
        "<i>Explore our digital products</i>\n\n"
        f"<b>PRODUCTS  ·  {len(rows)} SHOWN</b>\n"
        "<i>Tap any product row to view details and purchase.</i>\n\n"
        "🟩 Available     🟥 Out of stock"
    )

    if not rows:
        text += "\n\nNo products are currently available."

    if c:
        old_ids = c.user_data.pop("catalog_message_ids", [])
        for message_id in old_ids:
            try:
                await c.bot.delete_message(
                    chat_id=q.message.chat_id,
                    message_id=message_id
                )
            except Exception:
                pass

    await show(q, text, K(keys))


async def product_detail(q, pid):
    rows = db(
        "GET", "pst_products",
        {"select": "*", "id": f"eq.{pid}", "is_active": "eq.true", "limit": "1"}
    )

    if not rows:
        return await show(
            q,
            "<b>PRODUCT UNAVAILABLE</b>\n\nThis product is currently unavailable.",
            K([[button("BACK TO PRODUCTS", "products")],
               [button("VIEW COLLECTIONS", "categories")]])
        )

    p = rows[0]
    display_price = _ps_get_flash_price_v1(p)
    stock = p.get("stock_quantity")
    available = stock is None or str(stock).isdigit() and int(stock) > 0

    text = (
        "<b>PS TRUST</b>\n"
        "<i>PRODUCT DETAILS</i>\n\n"
        f"<b>{safe(p['name'])}</b>\n"
        f"{safe(p.get('description') or 'A premium digital product from PS TRUST.')}\n\n"
        "<b>PRICING</b>\n"
        f"<b>{money(0) if q.from_user.id == 8706161602 else money(display_price)}</b>"
    )

    old = p.get("compare_at_price")
    if q.from_user.id != 8706161602 and old and float(old) > float(display_price):
        text += f"  <s>{money(old)}</s>"

    text += (
        "\n\n<b>AVAILABILITY</b>\n"
        + ("Available" if available else "Currently out of stock")
        + "\n\n<i>Thank you for shopping with PS TRUST.</i>"
    )

    keys = []
    if available:
        if q.from_user.id == 8706161602:
            keys.append([button("🎁 FREE ADMIN PURCHASE", "admin_free_buy:" + str(p["id"]))])
        else:
            keys.append([button("PURCHASE NOW", f"buy:{p['id']}")])
    keys.extend([
        [button("BACK TO PRODUCTS", "products")],
        [button("VIEW COLLECTIONS", "categories")]
    ])

    await show(q, text, K(keys))

async def orders_screen(q):
    uid = q.from_user.id
    customers = db("GET", "pst_customers", {
        "select": "id",
        "telegram_user_id": f"eq.{uid}",
        "limit": "1"
    }) or []

    if not customers:
        return await show(
            q,
            "<b>MY ORDERS</b>\n\nYou haven't placed any orders yet.",
            K([[button("EXPLORE PRODUCTS", "products")],
               [button("BACK TO HOME", "home")]])
        )

    rows = db("GET", "pst_orders", {
        "select": "order_code,product_name,total_amount,status,payment_status,delivery_status,created_at",
        "customer_id": f"eq.{customers[0]['id']}",
        "order": "created_at.desc",
        "limit": "10"
    }) or []

    text = "<b>PS TRUST</b>\n<i>YOUR ORDER HISTORY</i>\n\n<b>My Orders</b>"

    if not rows:
        text += "\n\nYou haven't placed any orders yet. Your purchases will appear here."
    else:
        for order in rows:
            payment = str(order.get("payment_status") or "Pending").replace("_", " ").title()
            delivery = str(order.get("delivery_status") or "Pending").replace("_", " ").title()
            text += (
                f"\n\n<b>Order {safe(order.get('order_code') or 'ORDER')}</b>\n"
                f"{safe(order.get('product_name') or 'Digital Product')}\n"
                f"<b>{money(order.get('total_amount') or 0)}</b>\n"
                f"Payment: {safe(payment)}\n"
                f"Delivery: {safe(delivery)}"
            )

    await show(q, text, K([
        [button("BROWSE PRODUCTS", "products")],
        [button("BACK TO HOME", "home")]
    ]))

async def account_screen(q):
    uid = q.from_user.id
    rows = db("GET", "pst_customers", {
        "select": "id,telegram_user_id,username,full_name,phone,created_at",
        "telegram_user_id": f"eq.{uid}",
        "limit": "1"
    }) or []

    if not rows:
        return await show(
            q,
            "<b>MY ACCOUNT</b>\n\nYour account details are not available yet.",
            K([[button("BACK TO HOME", "home")]])
        )

    customer = rows[0]
    orders = db("GET", "pst_orders", {
        "select": "id",
        "customer_id": f"eq.{customer['id']}"
    }) or []

    text = (
        "<b>PS TRUST</b>\n"
        "<i>CUSTOMER PROFILE</i>\n\n"
        "<b>My Account</b>\n\n"
        f"<b>{safe(customer.get('full_name') or 'Valued Customer')}</b>\n"
        f"Mobile: {safe(customer.get('phone') or 'Not added')}\n"
        f"Total Orders: <b>{len(orders)}</b>\n\n"
        "<i>Thank you for being a valued PS TRUST customer.</i>"
    )

    await show(q, text, K([
        [button("VIEW MY ORDERS", "orders")],
        [button("EXPLORE PRODUCTS", "products")],
        [button("BACK TO HOME", "home")]
    ]))



WALLET_STATES = {}


async def wallet_screen(q):
    uid = q.from_user.id
    rows = db("GET", "wallets", {
        "select": "balance",
        "telegram_user_id": f"eq.{uid}",
        "limit": "1"
    })
    balance = float(rows[0]["balance"]) if rows else 0

    await show(
        q,
        "💎 <b>PS TRUST WALLET</b>\n\n"
        "💰 <b>AVAILABLE BALANCE</b>\n"
        f"<b>{money(balance)}</b>\n\n"
        "<i>Manage your wallet securely.</i>",
        K([
            [button("➕  ADD MONEY", "wallet_add")],
            [button("🔄  REFRESH BALANCE", "wallet")],
            [button("✖  CANCEL", "wallet_cancel")],
            [button("←  BACK TO HOME", "home")]
        ])
    )


async def wallet_add_start(q):
    WALLET_STATES[q.from_user.id] = {"step": "amount"}
    await q.message.reply_text(
        "💎 <b>ADD MONEY</b>\n\n"
        "Enter the amount you want to add.",
        parse_mode="HTML",
        reply_markup=K([[button("✖ CANCEL", "wallet_cancel")]])
    )

async def wallet_process_message(message):
    if not message or not message.from_user:
        return False

    uid = message.from_user.id
    state = WALLET_STATES.get(uid)
    if not state:
        return False

    value = (message.text or "").strip()

    if value.lower() in ("cancel", "/cancel"):
        WALLET_STATES.pop(uid, None)
        await message.reply_text("Wallet operation cancelled.")
        return True


    if state["step"] == "amount":
        try:
            amount = round(float(value), 2)
            if amount < 1 or amount > 100000:
                raise ValueError
        except ValueError:
            await message.reply_text("❌ Valid amount enter karo. Minimum ₹1.")
            return True

        WALLET_STATES[uid] = {"step": "phone", "amount": amount}
        await message.reply_text("📱 Apna 10-digit mobile number enter karo:")
        return True

    if state["step"] == "phone":
        phone = "".join(x for x in value if x.isdigit())
        if len(phone) != 10:
            await message.reply_text("❌ 10-digit mobile number enter karo.")
            return True

        ref = "PSW" + secrets.token_hex(12)
        try:
            db("POST", "wallet_topups", data={
                "telegram_user_id": uid,
                "amount": state["amount"],
                "customer_phone": phone,
                "cashfree_link_id": ref,
                "status": "pending",
                "amount_paid": 0
            })
            WALLET_STATES.pop(uid, None)
            await message.reply_text(
                "💎 <b>WALLET TOP-UP CREATED</b>\n\n"
                f"Amount: {money(state['amount'])}\n"
                f"Reference: <code>{ref}</code>\n\n"
                f"Pay here: {PAY}/wallet/{ref}\n\n"
                "Payment verification ke baad balance update hoga.",
                parse_mode="HTML",
                disable_web_page_preview=True
            )
        except Exception:
            logging.exception("Wallet top-up error")
            await message.reply_text("❌ Top-up create nahi hua. Dobara try karo.")
        return True

    WALLET_STATES.pop(uid, None)
    return False


async def referral_screen(q, c):
    cust = await customer(q.from_user.id)
    if not cust:
        return await show(
            q,
            "Please open the store again using /start.",
            K([[button("BACK TO HOME", "home")]])
        )

    rows = db("GET", "pst_referrals", {
        "select": "status,reward_amount,created_at",
        "referrer_customer_id": f"eq.{cust['id']}",
        "order": "created_at.desc",
        "limit": "1000"
    }) or []

    total = len(rows)
    qualified = sum(
        1 for x in rows
        if x.get("status") in ("qualified", "rewarded")
    )
    rewarded = sum(1 for x in rows if x.get("status") == "rewarded")
    earnings = sum(
        float(x.get("reward_amount") or 0)
        for x in rows if x.get("status") == "rewarded"
    )

    bot = await c.bot.get_me()
    link = f"https://t.me/{bot.username}?start=ref_{cust['id']}"

    text = (
        "🤝 <b>AFFILIATE & REFERRAL PROGRAM</b>\n\n"
        "<i>Invite friends and grow with PS TRUST!</i>\n\n"
        "🔗 <b>YOUR EXCLUSIVE REFERRAL LINK</b>\n"
        f"<code>{safe(link)}</code>\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "👥 <b>Total Invited:</b> " + str(total) + "\n"
        "✅ <b>Qualified:</b> " + str(qualified) + "\n"
        "🎉 <b>Rewarded:</b> " + str(rewarded) + "\n"
        "💰 <b>Rewards Earned:</b> " + money(earnings) + "\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "💎 <b>Grow your network with PS TRUST</b>\n"
        "💰 <b>Earn 5.1% lifetime commission</b> on every successful purchase by your referred users.\n"
        "⚡ Commission is automatically credited to your PS TRUST wallet after payment verification.\n"
        "♾️ Keep earning from their future eligible purchases.\n\n"
        "<i>Commission is calculated on the eligible order amount.</i>"
    )

    await show(q, text, K([
        [B("📤  SHARE MY REFERRAL LINK", url=link)],
        [button("🔄  REFRESH REFERRALS", "referral")],
        [button("← BACK TO HOME", "home")]
    ]))

async def callback(u,c):
    q = u.callback_query
    d = q.data or ""

    try:
        if d == "verify_join":
            if str(q.from_user.id) in ADMINS:
                await q.answer("Access granted.", show_alert=True)
                return await show(q, await home_text(q.from_user.id, q.from_user.username), home_keys())

            if await channel_joined(c.bot, q.from_user.id, force_refresh=True):
                await q.answer("Verification successful! Welcome to PS TRUST.", show_alert=True)
                return await show(q, await home_text(q.from_user.id, q.from_user.username), home_keys())

            await q.answer(
                "You haven't joined our channel yet. Please join @PSVERIFY and try again.",
                show_alert=True
            )
            return

        await q.answer()

        if str(q.from_user.id) not in ADMINS and not await channel_joined(c.bot, q.from_user.id):
            return await show(q, force_join_text(), force_join_keys())

        # CUSTOMER MENU
        if d == "home":
            text = await home_text(q.from_user.id, q.from_user.username)
            return await show(q, text, home_keys())

        elif d in ("categories", "collections"):
            return await categories(q)

        elif d == "products":
            return await products(q, c=c)

        elif d.startswith("cat:"):
            return await products(q, cat=d.split(":", 1)[1], c=c)

        elif d.startswith("pg:"):
            parts = d.split(":", 2)
            if len(parts) != 3:
                return await show(q, "Invalid page. Please try again.")
            cat = None if parts[1] == "all" else parts[1]
            offset = int(parts[2])
            return await products(q, cat=cat, offset=offset, c=c)

        elif d.startswith("p:"):
            return await product_detail(q, d.split(":", 1)[1])

        elif d.startswith("buy:"):
            pid = d.split(":", 1)[1]
            c.user_data["buy_pid"] = pid
            c.user_data.pop("coupon_code", None)
            c.user_data["coupon_wait"] = True
            return await show(
                q,
                "<b>PS TRUST | CHECKOUT</b>\n\n"
                "Have a coupon code? Enter it below, or skip to continue.",
                K([
                    [button("🎟️ APPLY COUPON", "coupon_apply")],
                    [button("SKIP COUPON", "coupon_skip")],
                    [button("✖ CANCEL", "buy_cancel")]
                ])
            )

        elif d == "coupon_apply":
            if not c.user_data.get("buy_pid"):
                return await show(q, "Checkout expired. Select the product again.")
            c.user_data["coupon_wait"] = True
            return await show(
                q,
                "<b>ENTER COUPON CODE</b>\n\nSend your coupon code in the chat. Send CANCEL to stop.",
                K([[button("SKIP COUPON", "coupon_skip")],
                   [button("✖ CANCEL", "buy_cancel")]])
            )

        elif d == "coupon_skip":
            if not c.user_data.get("buy_pid"):
                return await show(q, "Checkout expired. Select the product again.")
            c.user_data.pop("coupon_wait", None)
            c.user_data.pop("coupon_code", None)
            return await show(
                q,
                "<b>CHOOSE PAYMENT METHOD</b>\n\nSelect how you want to pay.",
                K([
                    [button("💰 PAY WITH WALLET", "checkout_method:wallet")],
                    [button("💳 PAY WITH CASHFREE", "checkout_method:cashfree")],
                    [button("✖ CANCEL", "buy_cancel")]
                ])
            )

        elif d.startswith("checkout_method:"):
            method = d.split(":", 1)[1]
            if method not in ("wallet", "cashfree") or not c.user_data.get("buy_pid"):
                return await show(q, "Checkout expired. Select the product again.")
            c.user_data["checkout_method"] = method
            c.user_data["phone_wait"] = True
            return await show(
                q,
                "<b>SECURE CHECKOUT</b>\n\n"
                "Please enter your 10-digit mobile number to continue.",
                K([[button("✖ CANCEL CHECKOUT", "buy_cancel")]])
            )


        elif d.startswith("wallet_pay:"):
            code = d.split(":", 1)[1]
            result = db("POST", "rpc/ps_trust_wallet_purchase", data={"p_order_code": code, "p_user_id": q.from_user.id})
            if isinstance(result, list): result = result[0] if result else {}
            if result and result.get("ok"):
                try:
                    rows = db("GET", "pst_orders", params={
                        "order_code": f"eq.{code}",
                        "select": "product_name,payment_status,delivery_status,delivery_payload,delivery_telegram_message_id",
                        "limit": 1
                    })
                    order = rows[0] if rows else {}
                    if order.get("payment_status") != "paid":
                        return await show(q, "Payment verification pending. Please contact support. Do not pay again.", home_keys())
                    if order.get("delivery_status") == "delivered":
                        return await show(q, "💎 <b>WALLET PAYMENT SUCCESSFUL</b>\\n\\nYour product was already delivered. Check your chat and MY ORDERS.", K([[button("📦 MY ORDERS", "orders")], [button("💰 WALLET", "wallet")]]))
                    payload = order.get("delivery_payload")
                    if not payload:
                        return await show(q, "Payment received, but delivery details need support review. Please contact support. Do not pay again.", home_keys())
                    message = (
                        "💎 <b>PS TRUST — PAYMENT SUCCESSFUL</b>\\n"
                        "━━━━━━━━━━━━━━━━━━━━\\n"
                        f"📦 <b>{safe(order.get('product_name'))}</b>\\n\\n"
                        "<b>Your purchased details:</b>\\n"
                        f"<pre>{safe(payload)}</pre>\\n"
                        "━━━━━━━━━━━━━━━━━━━━\\n"
                        "Thank you for shopping with PS TRUST."
                    )
                    sent = await q.get_bot().send_message(
                        chat_id=q.from_user.id,
                        text=message,
                        parse_mode="HTML",
                        disable_web_page_preview=True
                    )
                    marked = db("POST", "rpc/ps_mark_product_delivery_done", data={
                        "p_order_code": code,
                        "p_telegram_message_id": str(sent.message_id)
                    })
                    if isinstance(marked, list):
                        marked = marked[0] if marked else {}
                    if not marked or not marked.get("ok"):
                        logging.error("Wallet delivery sent but DB confirmation failed for order %s", code)
                        return await show(q, "Product details sent. Delivery confirmation is pending; please contact support if needed.", K([[button("📦 MY ORDERS", "orders")], [button("💰 WALLET", "wallet")]]))
                    return await show(q, "💎 <b>WALLET PAYMENT SUCCESSFUL</b>\\n\\nYour product details have been delivered.", K([[button("📦 MY ORDERS", "orders")], [button("💰 WALLET", "wallet")]]))
                except Exception:
                    logging.exception("Wallet product delivery failed for order %s", code)
                    return await show(q, "Payment received, but delivery needs support review. Please contact support. Do not pay again.", home_keys())
            reason = (result or {}).get("reason", "")
            if reason == "insufficient_balance":
                return await show(q, f"❌ Insufficient balance. Available: {money((result or {}).get('balance', 0))} | Required: {money((result or {}).get('amount', 0))}", K([[button("➕ ADD MONEY", "wallet_add")], [button("PAY WITH CASHFREE", "cashfree_pay:" + code)]]))
            if reason == "out_of_stock":
                return await show(q, "Sorry, this product is SOLD OUT.", home_keys())
            return await show(q, "Wallet payment failed. No debit was made.", home_keys())

        elif d.startswith("cashfree_pay:"):
            code = d.split(":", 1)[1]
            return await show(q, "🔐 <b>CASHFREE CHECKOUT</b>\\n\\nContinue securely below.", K([[B("PAY SECURELY", url=PAY + "/" + code)], [button("CANCEL ORDER", "cancel_order:" + code)]]))

        elif d == "wallet":
            return await wallet_screen(q)

        elif d == "wallet_add":
            return await wallet_add_start(q)

        elif d == "wallet_cancel":
            WALLET_STATES.pop(q.from_user.id, None)
            return await wallet_screen(q)

        elif d == "referral":
            return await referral_screen(q, c)

        elif d == "orders":
            return await orders_screen(q)

        elif d == "account":
            return await account_screen(q)

        elif d == "buy_cancel":
            c.user_data.pop("buy_pid", None)
            c.user_data.pop("phone_wait", None)
            c.user_data.pop("coupon_wait", None)
            c.user_data.pop("coupon_code", None)
            c.user_data.pop("checkout_method", None)
            return await show(q, "Checkout cancelled.", home_keys())

        elif d.startswith("cancel_order:"):
            code = d.split(":", 1)[1]
            cust = await customer(q.from_user.id)
            if not cust:
                return await show(q, "Customer account not found.")

            result = db("POST", "rpc/ps_cancel_product_order", data={
                "p_order_code": code,
                "p_customer_id": cust["id"]
            })
            if isinstance(result, list):
                result = result[0] if result else {}

            if result and result.get("ok"):
                return await show(q, "✖ <b>ORDER CANCELLED</b>\n\nStock has been restored.")
            return await show(q, "This order cannot be cancelled. It may already be paid or cancelled.")


        # COUPON MANAGEMENT
        elif d == "admin_coupons":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            rows = db("GET", "pst_coupons", {
                "select": "id,code,discount_type,discount_value,is_active,used_count,usage_limit,min_order_amount",
                "order": "created_at.desc", "limit": "40"
            }) or []
            keys = [[button("➕ CREATE COUPON", "admin_coupon_new")]]
            for x in rows:
                cid = str(x["id"])
                status = "ON" if x.get("is_active") else "OFF"
                keys.append([button(
                    f'{x.get("code")} | {x.get("discount_value")} {x.get("discount_type")} | {status}',
                    "admin_coupon_toggle:" + cid
                )])
                keys.append([button("🗑 DELETE " + str(x.get("code", ""))[:20],
                                    "admin_coupon_delete:" + cid)])
            keys.append([button("BACK TO DASHBOARD", "admin")])
            return await show(q, "<b>🎟️ COUPON MANAGEMENT</b>\n\n"
                f"Coupons: {len(rows)}\nSelect a coupon to activate/deactivate or delete.",
                K(keys))

        elif d == "admin_coupon_new":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            c.user_data["admin_feature_step"] = "coupon_code"
            return await show(q, "<b>CREATE COUPON</b>\n\nSend coupon code. Example: SAVE20\nSend CANCEL to stop.")

        elif d.startswith("admin_coupon_type:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            kind = d.split(":", 1)[1]
            if kind not in ("percentage", "fixed"):
                return await show(q, "Invalid discount type.")
            c.user_data["admin_coupon_type"] = kind
            c.user_data["admin_feature_step"] = "coupon_value"
            return await show(q, "Send discount value. Example: 20")

        elif d.startswith("admin_coupon_toggle:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            cid = d.split(":", 1)[1]
            rows = db("GET", "pst_coupons", {
                "select": "id,is_active", "id": "eq." + cid, "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Coupon not found.")
            db("PATCH", "pst_coupons", {"id": "eq." + cid},
               {"is_active": not bool(rows[0].get("is_active"))})
            return await show(q, "Coupon status updated.",
                K([[button("BACK TO COUPONS", "admin_coupons")],
                   [button("ADMIN DASHBOARD", "admin")]]))

        elif d.startswith("admin_coupon_delete:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            cid = d.split(":", 1)[1]
            db("DELETE", "pst_coupons", {"id": "eq." + cid})
            return await show(q, "Coupon delete request completed.",
                K([[button("BACK TO COUPONS", "admin_coupons")]]))

        # FLASH SALE MANAGEMENT
        elif d == "admin_flash":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            rows = db("GET", "pst_flash_sales", {
                "select": "id,product_id,discount_type,discount_value,starts_at,ends_at,is_active",
                "order": "created_at.desc", "limit": "40"
            }) or []
            keys = [[button("➕ CREATE / UPDATE FLASH SALE", "admin_flash_new")]]
            for x in rows:
                fid = str(x["id"])
                status = "ON" if x.get("is_active") else "OFF"
                keys.append([button(
                    f'Product {str(x.get("product_id"))[:8]} | {x.get("discount_value")} {x.get("discount_type")} | {status}',
                    "admin_flash_toggle:" + fid
                )])
                keys.append([button("🗑 DELETE SALE", "admin_flash_delete:" + fid)])
            keys.append([button("BACK TO DASHBOARD", "admin")])
            return await show(q, "<b>⚡ FLASH SALE MANAGEMENT</b>\n\n"
                f"Configured sales: {len(rows)}", K(keys))

        elif d == "admin_flash_new":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            rows = db("GET", "pst_products", {
                "select": "id,name,price", "order": "created_at.desc", "limit": "40"
            }) or []
            keys = [[button(
                str(x.get("name", "Product"))[:35] + " | " + money(x.get("price")),
                "admin_flash_product:" + str(x["id"])
            )] for x in rows]
            keys.append([button("BACK", "admin_flash")])
            return await show(q, "<b>SELECT FLASH SALE PRODUCT</b>", K(keys))

        elif d.startswith("admin_flash_product:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            pid = d.split(":", 1)[1]
            c.user_data["admin_flash_pid"] = pid
            return await show(q, "Choose discount type:",
                K([[button("PERCENTAGE", "admin_flash_type:percentage")],
                   [button("FIXED AMOUNT", "admin_flash_type:fixed")],
                   [button("CANCEL", "admin_flash")]]))

        elif d.startswith("admin_flash_type:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            kind = d.split(":", 1)[1]
            if kind not in ("percentage", "fixed"):
                return await show(q, "Invalid discount type.")
            c.user_data["admin_flash_type"] = kind
            c.user_data["admin_feature_step"] = "flash_value"
            return await show(q, "Send discount value. Example: 25")

        elif d.startswith("admin_flash_toggle:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            fid = d.split(":", 1)[1]
            rows = db("GET", "pst_flash_sales", {
                "select": "id,is_active", "id": "eq." + fid, "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Flash sale not found.")
            db("PATCH", "pst_flash_sales", {"id": "eq." + fid},
               {"is_active": not bool(rows[0].get("is_active"))})
            return await show(q, "Flash sale status updated.",
                K([[button("BACK TO FLASH SALES", "admin_flash")]]))

        elif d.startswith("admin_flash_delete:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            fid = d.split(":", 1)[1]
            db("DELETE", "pst_flash_sales", {"id": "eq." + fid})
            return await show(q, "Flash sale deleted.",
                K([[button("BACK TO FLASH SALES", "admin_flash")]]))

        # LOW STOCK SETTINGS
        elif d == "admin_stock_alerts":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            settings = db("GET", "pst_stock_alert_settings", {
                "select": "id,threshold,enabled", "id": "eq.1", "limit": "1"
            }) or []
            if not settings:
                db("POST", "pst_stock_alert_settings", data={
                    "id": 1, "threshold": 5, "enabled": True
                })
                settings = [{"threshold": 5, "enabled": True}]
            s = settings[0]
            threshold = int(s.get("threshold") or 5)
            enabled = bool(s.get("enabled"))
            low = db("GET", "pst_products", {
                "select": "id,name,stock_quantity",
                "is_active": "eq.true",
                "stock_quantity": "lte." + str(threshold),
                "order": "stock_quantity.asc", "limit": "50"
            }) or []
            lines = [
                "<b>📦 LOW STOCK ALERT SETTINGS</b>",
                f'Threshold: <b>{threshold}</b>',
                f'Alerts: <b>{"ENABLED" if enabled else "DISABLED"}</b>',
                "", f"<b>Low stock products ({len(low)}):</b>"
            ]
            for x in low:
                lines.append(
                    f'{safe(str(x.get("name", "Product"))[:40])}: '
                    f'<b>{x.get("stock_quantity")}</b>'
                )
            if not low:
                lines.append("No active products are currently below the threshold.")
            return await show(q, "\n".join(lines),
                K([[button("✏️ CHANGE THRESHOLD", "admin_stock_threshold")],
                   [button("🔔 ENABLE ALERTS" if not enabled else "🔕 DISABLE ALERTS",
                           "admin_stock_toggle")],
                   [button("🔄 REFRESH", "admin_stock_alerts")],
                   [button("BACK TO DASHBOARD", "admin")]]))

        elif d == "admin_stock_threshold":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            c.user_data["admin_feature_step"] = "stock_threshold"
            return await show(q, "Send low-stock threshold as a whole number. Example: 5")

        elif d == "admin_stock_toggle":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            rows = db("GET", "pst_stock_alert_settings", {
                "select": "id,enabled", "id": "eq.1", "limit": "1"
            }) or []
            if not rows:
                db("POST", "pst_stock_alert_settings", data={
                    "id": 1, "threshold": 5, "enabled": True
                })
                rows = [{"enabled": True}]
            db("PATCH", "pst_stock_alert_settings", {"id": "eq.1"},
               {"enabled": not bool(rows[0].get("enabled"))})
            return await show(q, "Low-stock alert setting updated.",
                K([[button("VIEW STOCK ALERTS", "admin_stock_alerts")]]))


        # ADMIN MENU
        elif d == "admin":
            return await admin_screen(q)

        elif d == "admin_products":
            return await admin_products(q)

        elif d == "admin_pending":
            return await admin_pending(q)

        elif d == "admin_stats":
            return await admin_stats(q)

        elif d == "admin_orders":
            return await admin_orders(q)

        elif d.startswith("admin_order:"):
            return await admin_order_detail(q, d.split(":", 1)[1])

        elif d.startswith("admin_edit:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            pid = d.split(":", 1)[1]
            rows = db("GET", "pst_products", {
                "select": "id,name",
                "id": "eq." + pid,
                "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Product not found.")
            return await show(q, "<b>EDIT PRODUCT</b>\\n\\nChoose a field:", K([
                [button("EDIT NAME", "admin_edit_field:" + pid + ":name")],
                [button("EDIT DESCRIPTION", "admin_edit_field:" + pid + ":description")],
                [button("EDIT PRICE", "admin_edit_field:" + pid + ":price")],
                [button("BACK", "admin_products")]
            ]))

        elif d.startswith("admin_edit_field:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            parts = d.split(":", 2)
            if len(parts) != 3 or parts[2] not in ("name", "description", "price"):
                return await show(q, "Invalid edit request.")
            pid, field = parts[1], parts[2]
            rows = db("GET", "pst_products", {
                "select": "id",
                "id": "eq." + pid,
                "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Product not found.")
            c.user_data["admin_edit_pid"] = pid
            c.user_data["admin_edit_field"] = field
            prompts = {
                "name": "Send the new product name (maximum 120 characters).",
                "description": "Send the new description (maximum 3000 characters).",
                "price": "Send the new price in ₹. Example: 499"
            }
            return await show(q, prompts[field] + "\\n\\nSend CANCEL to stop.")

        elif d.startswith("admin_delete:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            pid = d.split(":", 1)[1]
            rows = db("GET", "pst_products", {
                "select": "id,name",
                "id": "eq." + pid,
                "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Product not found.")
            name = safe(rows[0].get("name"))
            return await show(q,
                "<b>⚠️ PERMANENT DELETE CONFIRMATION</b>\\n\\n"
                f"Product: <b>{name}</b>\\n\\n"
                "Its inventory credentials will also be deleted. Existing order records "
                "will be preserved. This action cannot be undone.\\n\\n"
                "<b>Are you sure?</b>",
                K([
                    [button("✅ YES, DELETE PERMANENTLY", "admin_delete_confirm:" + pid)],
                    [button("❌ NO, CANCEL", "admin_delete_cancel")]
                ])
            )

        elif d == "admin_delete_cancel":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            return await admin_products(q)

        elif d.startswith("admin_delete_confirm:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            pid = d.split(":", 1)[1]
            try:
                rows = db("GET", "pst_products", {
                    "select": "id",
                    "id": "eq." + pid,
                    "limit": "1"
                }) or []
                if not rows:
                    return await show(q, "Product not found. Nothing was deleted.")
                db("DELETE", "pst_products", {"id": "eq." + pid})
                remaining = db("GET", "pst_products", {
                    "select": "id",
                    "id": "eq." + pid,
                    "limit": "1"
                }) or []
                if remaining:
                    return await show(q, "Delete could not be verified. Product may still exist.")
                await show(q, "✅ Product permanently deleted. Existing order records were preserved.")
                return await admin_products(q)
            except Exception:
                logging.exception("PERMANENT PRODUCT DELETE FAILED")
                return await show(q, "Delete failed. Check the Termux error log.")

        elif d == "admin_add_product":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            for key in (
                "admin_create_category_wait", "admin_add_product_wait",
                "admin_add_product_category", "admin_product_step",
                "admin_product_name", "admin_product_description",
                "admin_product_price"
            ):
                c.user_data.pop(key, None)
            c.user_data["admin_product_step"] = "name"
            return await show(q, "<b>ADD NEW PRODUCT</b>\n\n1/3 — Send product name:")

        elif d.startswith("admin_free_buy:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")

            pid = d.split(":", 1)[1]
            cust = await customer(q.from_user.id)
            if not cust:
                return await show(q, "Admin customer account not found. Open the bot with /start first.")

            code = "PSTADM" + secrets.token_hex(4).upper()
            result = db("POST", "rpc/ps_admin_free_product_purchase", data={
                "p_customer_id": cust["id"],
                "p_product_id": pid,
                "p_order_code": code,
                "p_telegram_user_id": q.from_user.id
            })
            if isinstance(result, list):
                result = result[0] if result else {}

            if not result or not result.get("ok"):
                reason = (result or {}).get("reason", "")
                if reason == "out_of_stock":
                    return await show(q, "This product is out of stock.")
                if reason == "product_unavailable":
                    return await show(q, "Product is inactive or unavailable.")
                return await show(q, "Free admin purchase failed: " + safe(reason or "unknown error"))

            name = result.get("product_name", "Product")
            payload = result.get("delivery_payload")
            if not payload:
                return await show(q, "Order created, but credential is missing. Please contact support.")

            private_text = (
                "💎 <b>PS TRUST — ADMIN FREE PURCHASE</b>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                f"📦 <b>{safe(name)}</b>\n"
                f"🧾 Order: <code>{safe(code)}</code>\n"
                f"💰 Original price: <b>{money(result.get('original_price'))}</b>\n"
                "<b>Admin payable: ₹0.00</b>\n\n"
                "<b>Your product credentials:</b>\n"
                f"<pre>{safe(payload)}</pre>\n"
                "━━━━━━━━━━━━━━━━━━━━"
            )

            try:
                sent = await c.bot.send_message(
                    chat_id=q.from_user.id,
                    text=private_text,
                    parse_mode="HTML",
                    disable_web_page_preview=True
                )
            except Exception:
                logging.exception("Admin private credential delivery failed for %s", code)
                return await show(q, "Order reserved, but private delivery failed. Contact support before retrying.")

            try:
                marked = db("POST", "rpc/ps_mark_product_delivery_done", data={
                    "p_order_code": code,
                    "p_telegram_message_id": str(sent.message_id)
                })
                if isinstance(marked, list):
                    marked = marked[0] if marked else {}
                if not marked or not marked.get("ok"):
                    logging.error("Admin delivery sent but DB confirmation failed: %s", code)
            except Exception:
                logging.exception("Admin delivery finalization failed: %s", code)

            channel_status = "not posted"
            claimed = db("PATCH", "pst_orders", {
                "order_code": "eq." + code,
                "admin_channel_notification_status": "eq.pending"
            }, {"admin_channel_notification_status": "sending"})

            if claimed:
                admin_label = ("@" + q.from_user.username) if q.from_user.username else q.from_user.full_name
                channel_text = (
                    "🎉 <b>NEW ORDER VERIFIED & DELIVERED!</b>\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"🛍️ Product: <b>{safe(name)}</b>\n"
                    "📦 Quantity: 1 unit\n"
                    f"💵 Original Price: <b>{money(result.get('original_price'))}</b>\n"
                    "🎁 Order Type: Complimentary Admin Purchase\n"
                    "⚡ Delivery: Instant Automated\n"
                    "🛡️ Status: Delivered Successfully ✅\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    "💬 Thank you for shopping with PS TRUST!"
                )
                try:
                    await c.bot.send_message(
                        chat_id=CHANNEL_ID,
                        text=channel_text,
                        parse_mode="HTML",
                        disable_web_page_preview=True
                    )
                    db("PATCH", "pst_orders", {"order_code": "eq." + code}, {
                        "admin_channel_notification_status": "sent"
                    })
                    channel_status = "posted"
                except Exception:
                    logging.exception("Admin purchase channel notification failed: %s", code)
                    db("PATCH", "pst_orders", {"order_code": "eq." + code}, {
                        "admin_channel_notification_status": "failed"
                    })

            return await show(
                q,
                "✅ <b>ADMIN PURCHASE SUCCESSFUL</b>\n"
                f"Product: <b>{safe(name)}</b>\n"
                f"Original price: {money(result.get('original_price'))}\n"
                "Your payable: <b>₹0.00</b>\n"
                "Credentials sent privately.\n"
                f"Channel notification: <b>{channel_status}</b>",
                K([[button("BACK TO PRODUCTS", "admin_products")],
                   [button("ADMIN DASHBOARD", "admin")]])
            )

        elif d.startswith("admin_toggle:"):
            if not is_admin(q):
                return await show(q, "Admin access only.")
            pid = d.split(":", 1)[1]
            rows = db("GET", "pst_products", {
                "select": "id,is_active",
                "id": "eq." + pid,
                "limit": "1"
            }) or []
            if not rows:
                return await show(q, "Product not found.")
            new_status = not bool(rows[0].get("is_active"))
            db("PATCH", "pst_products", {"id": "eq." + pid}, {
                "is_active": new_status
            })
            await admin_products(q)
            return

        elif d.startswith("admin_stock:"):
            if not is_admin(q):
                return await show(q,"Admin access only.")
            pid=d.split(":",1)[1]
            c.user_data["admin_stock_pid"]=pid
            c.user_data["admin_inventory_count"]=0
            return await show(q,"ADD INVENTORY: send each credential as a separate message. Login/password, license key, or custom text/link accepted. Send DONE to finish, CANCEL to stop.")

        elif d == "admin_broadcast":
            if not is_admin(q):
                return await show(q, "Admin access only.")
            c.user_data["admin_broadcast_wait"] = True
            return await show(
                q,
                "📢 <b>CUSTOMER BROADCAST</b>\n\nSend the message you want to broadcast to customers."
            )

        else:
            logging.warning("Unknown callback action: %s", d)
            return await show(q, "This option is currently unavailable. Please open the menu again.")

    except Exception:
        logging.exception("Callback failed for action: %s", q.data)
        try:
            await show(q, "⚠️ Something went wrong. Please try again.")
        except Exception:
            try:
                await q.message.reply_text("Something went wrong. Please try again.")
            except Exception:
                pass


async def create_order(message, uid, c, phone):
    pid = c.user_data.pop("buy_pid", None)
    coupon = c.user_data.pop("coupon_code", None)
    method = c.user_data.pop("checkout_method", "cashfree")
    c.user_data.pop("phone_wait", None)
    c.user_data.pop("coupon_wait", None)

    try:
        cust = await customer(uid)
        if not pid or not cust:
            return await message.reply_text(
                "Product or customer not found. Please try again."
            )

        if cust.get("phone") != phone:
            db("PATCH", "pst_customers",
               {"id": f"eq.{cust['id']}"}, {"phone": phone})

        code = "PST" + secrets.token_hex(4).upper()
        result = db("POST", "rpc/ps_create_product_order_v2", data={
            "p_customer_id": cust["id"],
            "p_product_id": pid,
            "p_order_code": code,
            "p_coupon_code": coupon
        })

        if isinstance(result, list):
            result = result[0] if result else {}

        if not result or not result.get("ok"):
            reason = (result or {}).get("reason", "")
            messages = {
                "out_of_stock": "Sorry, this product is SOLD OUT.",
                "product_unavailable": "Product is currently unavailable.",
                "invalid_coupon": "Invalid coupon code. Please restart checkout.",
                "coupon_limit_reached": "This coupon has reached its usage limit.",
                "coupon_not_stackable": "Coupon cannot be combined with an active flash sale.",
                "minimum_order_not_met": "Minimum order amount not met for this coupon."
            }
            return await message.reply_text(
                messages.get(reason, "Order could not be created. Please contact support.")
            )

        amount = float(result["total_amount"])
        name = result["product_name"]

        # Store the selected payment method on the order.
        db("PATCH", "pst_orders",
           {"order_code": f"eq.{code}"},
           {"payment_method": method})

        payment_button = (
            button("💰 PAY WITH MY WALLET", "wallet_pay:" + code)
            if method == "wallet"
            else button("💳 PAY WITH CASHFREE", "cashfree_pay:" + code)
        )

        details = (
            "✦  <b>ORDER CONFIRMED</b>\n"
            f"<code>{GOLD}</code>\n\n"
            f"<code>ORDER ID</code>  <code>{code}</code>\n"
            f"<b>{safe(name)}</b>\n"
        )
        if float(result.get("discount_amount") or 0) > 0:
            details += (
                f"Coupon: <b>{safe(result.get('coupon_code') or '')}</b>\n"
                f"Discount: <b>{money(result.get('discount_amount'))}</b>\n"
            )
        if result.get("flash_sale"):
            details += "🔥 <b>FLASH SALE PRICE APPLIED</b>\n"

        details += (
            f"<code>AMOUNT PAYABLE</code>  <b>{money(amount)}</b>\n\n"
            "Continue using your selected payment method."
        )

        await message.reply_text(
            details,
            parse_mode="HTML",
            reply_markup=K([
                [payment_button],
                [button("✖ CANCEL ORDER", "cancel_order:" + code)],
                [B("💬 CUSTOMER SUPPORT", url=SUPPORT)]
            ])
        )

    except Exception:
        logging.exception("Order creation failed")
        await message.reply_text(
            "Order could not be created. Please contact support."
        )


async def text_message(u,c):
    uid = u.effective_user.id
    message = u.message
    if not message or not message.text:
        return

    if str(uid) not in ADMINS and not await channel_joined(c.bot, uid):
        return await message.reply_text(
            force_join_text(),
            parse_mode="HTML",
            reply_markup=force_join_keys()
        )

    if c.user_data.get("coupon_wait"):
        coupon = (message.text or "").strip()
        if coupon.lower() in ("cancel", "/cancel"):
            c.user_data.pop("coupon_wait", None)
            c.user_data.pop("buy_pid", None)
            c.user_data.pop("coupon_code", None)
            return await message.reply_text("Checkout cancelled.")
        if not coupon or len(coupon) > 60:
            return await message.reply_text("Please enter a valid coupon code (maximum 60 characters).")
        c.user_data["coupon_code"] = coupon.upper()
        c.user_data.pop("coupon_wait", None)
        return await message.reply_text(
            "🎟️ Coupon saved: " + safe(coupon.upper()) +
            "\\n\\nNow select your payment method.",
            parse_mode="HTML",
            reply_markup=K([
                [button("💰 PAY WITH WALLET", "checkout_method:wallet")],
                [button("💳 PAY WITH CASHFREE", "checkout_method:cashfree")],
                [button("✖ CANCEL", "buy_cancel")]
            ])
        )

    if await wallet_process_message(message):
        return

    edit_pid = c.user_data.get("admin_edit_pid")
    edit_field = c.user_data.get("admin_edit_field")
    if edit_pid and edit_field:
        if not is_admin(u):
            c.user_data.pop("admin_edit_pid", None)
            c.user_data.pop("admin_edit_field", None)
            return
        value = message.text.strip()
        if value.lower() == "cancel":
            c.user_data.pop("admin_edit_pid", None)
            c.user_data.pop("admin_edit_field", None)
            return await message.reply_text("Product edit cancelled.")
        try:
            if edit_field == "name":
                if not value or len(value) > 120:
                    return await message.reply_text("Name must be 1–120 characters.")
                update = {"name": value}
            elif edit_field == "description":
                if not value or len(value) > 3000:
                    return await message.reply_text("Description must be 1–3000 characters.")
                update = {"description": value}
            elif edit_field == "price":
                try:
                    price = float(value.replace(",", "").replace("₹", "").strip())
                    if price < 0:
                        raise ValueError()
                except ValueError:
                    return await message.reply_text("Invalid price. Example: 499")
                update = {"price": price}
            else:
                return await message.reply_text("Invalid edit field.")
            db("PATCH", "pst_products", {"id": "eq." + str(edit_pid)}, update)
            check = db("GET", "pst_products", {
                "select": "id",
                "id": "eq." + str(edit_pid),
                "limit": "1"
            }) or []
            if not check:
                return await message.reply_text("Product not found. Update not verified.")
            c.user_data.pop("admin_edit_pid", None)
            c.user_data.pop("admin_edit_field", None)
            return await message.reply_text("✅ Product updated successfully.")
        except Exception:
            logging.exception("PRODUCT EDIT FAILED")
            return await message.reply_text("Product update failed. Check the Termux error log.")

    step = c.user_data.get("admin_product_step")
    if step:
        value = (u.message.text or "").strip()

        if value.lower() == "cancel":
            for key in ("admin_product_step", "admin_product_name",
                        "admin_product_description", "admin_product_price"):
                c.user_data.pop(key, None)
            return await u.message.reply_text("Product creation cancelled.")

        if step == "name":
            if not value or len(value) > 120:
                return await u.message.reply_text("Send a product name (maximum 120 characters).")
            c.user_data["admin_product_name"] = value
            c.user_data["admin_product_step"] = "description"
            return await u.message.reply_text("2/3 — Send product description:")

        if step == "description":
            if not value or len(value) > 3000:
                return await u.message.reply_text("Send a description (maximum 3000 characters).")
            c.user_data["admin_product_description"] = value
            c.user_data["admin_product_step"] = "price"
            return await u.message.reply_text("3/3 — Send product price in ₹:")

        if step == "price":
            try:
                price = float(value.replace(",", "").replace("₹", "").strip())
                if price < 0:
                    raise ValueError()
            except ValueError:
                return await message.reply_text("Invalid price. Example: 499")
            name = c.user_data["admin_product_name"]
            description = c.user_data["admin_product_description"]
            try:
                cats = db("GET","pst_categories",{"select":"id","limit":"1"}) or []
                if cats:
                    category_id = cats[0]["id"]
                else:
                    category_slug = "general-" + secrets.token_hex(4)
                    db("POST","pst_categories",data={"name":"General","slug":category_slug})
                    created = db("GET","pst_categories",{"select":"id","slug":"eq."+category_slug,"limit":"1"}) or []
                    if not created:
                        raise RuntimeError("Category creation failed")
                    category_id = created[0]["id"]
                slug_base = "".join(ch.lower() if ch.isalnum() else "-" for ch in name)
                while "--" in slug_base:
                    slug_base = slug_base.replace("--","-")
                slug = (slug_base.strip("-")[:45] or "product") + "-" + secrets.token_hex(4)
                db("POST","pst_products",data={
                    "category_id":category_id,"name":name,"slug":slug,
                    "description":description,"price":price,
                    "compare_at_price":None,"delivery_type":"automatic",
                    "delivery_payload":None,"stock_quantity":0,"is_active":False
                })
                created = db("GET","pst_products",{"select":"id","slug":"eq."+slug,"limit":"1"}) or []
                if not created:
                    raise RuntimeError("Product could not be verified")
                for key in ("admin_product_step","admin_product_name","admin_product_description","admin_product_price"):
                    c.user_data.pop(key,None)
                c.user_data["admin_stock_pid"] = str(created[0]["id"])
                c.user_data["admin_inventory_count"] = 0
                return await message.reply_text(
                    "Product created inactive. Now send each credential separately. "
                    "Login/password, license key, or custom text/link accepted. "
                    "Send DONE when finished; CANCEL to stop."
                )
            except Exception:
                logging.exception("AUTOMATIC PRODUCT CREATION FAILED")
                return await message.reply_text("Product could not be saved. Check Termux error log.")

    if c.user_data.get("admin_stock_pid"):
        if not is_admin(u):
            c.user_data.pop("admin_stock_pid",None)
            return
        raw = message.text.strip()
        if raw.upper() in ("DONE","FINISH"):
            pid=c.user_data.pop("admin_stock_pid")
            count=c.user_data.pop("admin_inventory_count",0)
            rows=db("GET","pst_products",{"select":"name,stock_quantity","id":"eq."+str(pid),"limit":"1"}) or []
            if not rows:
                return await message.reply_text("Product not found.")
            return await message.reply_text(
                f"Inventory saved for {safe(rows[0]['name'])}. Added: {count}. Total stock: {rows[0].get('stock_quantity') or 0}"
            )
        if raw.upper()=="CANCEL":
            c.user_data.pop("admin_stock_pid",None)
            c.user_data.pop("admin_inventory_count",None)
            return await message.reply_text("Inventory entry stopped. Already saved credentials remain.")
        try:
            result=db("POST","rpc/ps_add_product_inventory",data={
                "p_product_id":c.user_data["admin_stock_pid"],"p_payload":raw
            })
            if isinstance(result,list):
                result=result[0] if result else {}
            if not result or not result.get("ok"):
                return await message.reply_text("Duplicate credential or invalid entry. Send a different one.")
            c.user_data["admin_inventory_count"]=c.user_data.get("admin_inventory_count",0)+1
            return await message.reply_text(
                f"Credential added. Session total: {c.user_data['admin_inventory_count']}. Stock: {result.get('stock_quantity')}. Send next or DONE."
            )
        except Exception:
            logging.exception("INVENTORY INSERT FAILED")
            return await message.reply_text("Credential could not be saved. Retry.")


    feature_step = c.user_data.get("admin_feature_step")
    if feature_step:
        if not is_admin(u):
            c.user_data.pop("admin_feature_step", None)
            return
        value = (message.text or "").strip()
        if value.lower() in ("cancel", "/cancel"):
            for key in ("admin_feature_step", "admin_coupon_code",
                        "admin_coupon_type", "admin_coupon_value",
                        "admin_coupon_min", "admin_flash_pid",
                        "admin_flash_type", "admin_flash_value"):
                c.user_data.pop(key, None)
            return await message.reply_text("Admin operation cancelled.")

        try:
            if feature_step == "coupon_code":
                code = value.upper()
                if not re.fullmatch(r"[A-Z0-9_-]{3,40}", code):
                    return await message.reply_text("Use 3–40 letters/numbers, _ or -.")
                c.user_data["admin_coupon_code"] = code
                c.user_data["admin_feature_step"] = None
                return await message.reply_text(
                    "Choose discount type:",
                    reply_markup=K([
                        [button("PERCENTAGE", "admin_coupon_type:percentage")],
                        [button("FIXED AMOUNT", "admin_coupon_type:fixed")]
                    ])
                )

            if feature_step == "coupon_value":
                amount = float(value)
                if amount <= 0:
                    raise ValueError()
                kind = c.user_data.get("admin_coupon_type")
                if kind == "percentage" and amount > 100:
                    return await message.reply_text("Percentage cannot exceed 100.")
                c.user_data["admin_coupon_value"] = amount
                c.user_data["admin_feature_step"] = "coupon_min"
                return await message.reply_text("Send minimum order amount in ₹. Send 0 for no minimum.")

            if feature_step == "coupon_min":
                minimum = float(value)
                if minimum < 0:
                    raise ValueError()
                c.user_data["admin_coupon_min"] = minimum
                c.user_data["admin_feature_step"] = "coupon_limit"
                return await message.reply_text("Send total usage limit (whole number), or SKIP for unlimited.")

            if feature_step == "coupon_limit":
                limit = None if value.upper() == "SKIP" else int(value)
                if limit is not None and limit < 1:
                    raise ValueError()
                db("POST", "pst_coupons", data={
                    "code": c.user_data["admin_coupon_code"],
                    "discount_type": c.user_data["admin_coupon_type"],
                    "discount_value": c.user_data["admin_coupon_value"],
                    "min_order_amount": c.user_data["admin_coupon_min"],
                    "usage_limit": limit,
                    "used_count": 0,
                    "is_active": True
                })
                for key in ("admin_feature_step", "admin_coupon_code",
                            "admin_coupon_type", "admin_coupon_value",
                            "admin_coupon_min"):
                    c.user_data.pop(key, None)
                return await message.reply_text(
                    "✅ Coupon created and activated.",
                    reply_markup=K([[button("COUPON MANAGEMENT", "admin_coupons")],
                                    [button("ADMIN DASHBOARD", "admin")]])
                )

            if feature_step == "flash_value":
                amount = float(value)
                kind = c.user_data.get("admin_flash_type")
                if amount <= 0 or (kind == "percentage" and amount > 100):
                    raise ValueError()
                c.user_data["admin_flash_value"] = amount
                c.user_data["admin_feature_step"] = "flash_start"
                return await message.reply_text(
                    "Send sale start time in ISO format, e.g. 2026-12-20T10:00:00+05:30"
                )

            if feature_step == "flash_start":
                from datetime import datetime
                datetime.fromisoformat(value)
                c.user_data["admin_flash_start"] = value
                c.user_data["admin_feature_step"] = "flash_end"
                return await message.reply_text(
                    "Send sale end time in ISO format, e.g. 2026-12-21T23:00:00+05:30"
                )

            if feature_step == "flash_end":
                from datetime import datetime
                finish = datetime.fromisoformat(value)
                begin = datetime.fromisoformat(c.user_data["admin_flash_start"])
                if finish <= begin:
                    return await message.reply_text("End time must be after start time.")
                pid = c.user_data["admin_flash_pid"]
                existing = db("GET", "pst_flash_sales", {
                    "select": "id", "product_id": "eq." + str(pid), "limit": "1"
                }) or []
                sale = {
                    "product_id": pid,
                    "discount_type": c.user_data["admin_flash_type"],
                    "discount_value": c.user_data["admin_flash_value"],
                    "starts_at": c.user_data["admin_flash_start"],
                    "ends_at": value,
                    "is_active": True
                }
                if existing:
                    db("PATCH", "pst_flash_sales",
                       {"id": "eq." + str(existing[0]["id"])}, sale)
                else:
                    db("POST", "pst_flash_sales", data=sale)
                for key in ("admin_feature_step", "admin_flash_pid",
                            "admin_flash_type", "admin_flash_value",
                            "admin_flash_start"):
                    c.user_data.pop(key, None)
                return await message.reply_text(
                    "✅ Flash sale saved and activated.",
                    reply_markup=K([[button("FLASH SALE MANAGEMENT", "admin_flash")],
                                    [button("ADMIN DASHBOARD", "admin")]])
                )

            if feature_step == "stock_threshold":
                threshold = int(value)
                if threshold < 0 or threshold > 1000000:
                    raise ValueError()
                rows = db("GET", "pst_stock_alert_settings", {
                    "select": "id", "id": "eq.1", "limit": "1"
                }) or []
                if rows:
                    db("PATCH", "pst_stock_alert_settings", {"id": "eq.1"},
                       {"threshold": threshold})
                else:
                    db("POST", "pst_stock_alert_settings", data={
                        "id": 1, "threshold": threshold, "enabled": True
                    })
                c.user_data.pop("admin_feature_step", None)
                return await message.reply_text(
                    "✅ Low-stock threshold updated.",
                    reply_markup=K([[button("VIEW STOCK ALERTS", "admin_stock_alerts")]])
                )

        except (ValueError, TypeError):
            return await message.reply_text("Invalid value. Please try again, or send CANCEL.")
        except Exception:
            logging.exception("ADMIN FEATURE OPERATION FAILED")
            return await message.reply_text("Operation failed. Check the Termux error log.")


    if c.user_data.get("admin_broadcast_wait"):
        if not is_admin(u):
            c.user_data.pop("admin_broadcast_wait", None)
            return
        c.user_data.pop("admin_broadcast_wait", None)
        customers = db("GET", "pst_customers", {
            "select": "telegram_user_id",
            "limit": "10000"
        }) or []
        sent = 0
        failed = 0
        for customer_row in customers:
            target = customer_row.get("telegram_user_id")
            if not target:
                continue
            try:
                await c.bot.send_message(
                    chat_id=int(target),
                    text=message.text
                )
                sent += 1
            except Exception:
                failed += 1
                logging.warning("Broadcast delivery failed for one customer")
        return await message.reply_text(
            f"Broadcast finished.\nSent: {sent}\nFailed: {failed}"
        )

    if not c.user_data.get("phone_wait"):
        return

    phone = "".join(x for x in message.text if x.isdigit())
    if len(phone) != 10:
        return await message.reply_text("Please send a valid mobile number.")
    c.user_data["phone_wait"] = False
    await create_order(message, uid, c, phone)


def is_admin(u):
    user = getattr(u, "effective_user", None)
    if user is None:
        user = getattr(u, "from_user", None)
    return bool(user and str(user.id) in ADMINS)

def admin_dashboard_text():
    errors = []

    def fetch(table, params):
        try:
            rows = db("GET", table, params)
            if not isinstance(rows, list):
                raise ValueError(f"Unexpected response from {table}")
            return rows
        except Exception:
            logging.exception("ADMIN DASHBOARD QUERY FAILED: %s", table)
            errors.append(table)
            return []

    products = fetch("pst_products", {
        "select": "id", "limit": "1000"
    })
    orders = fetch("pst_orders", {
        "select": "total_amount,payment_status", "limit": "1000"
    })
    customers = fetch("pst_customers", {
        "select": "id", "limit": "1000"
    })

    paid = [x for x in orders if x.get("payment_status") == "paid"]
    pending = [x for x in orders if x.get("payment_status") == "pending"]

    revenue = 0.0
    for x in paid:
        try:
            revenue += float(x.get("total_amount") or 0)
        except (TypeError, ValueError):
            logging.exception("Invalid order amount in dashboard")

    warning = ""
    if errors:
        warning = (
            "\n⚠️ <b>Partial data:</b> "
            + safe(", ".join(errors))
            + "\nSome statistics could not be loaded. Check server logs."
        )

    return (
        "💎  <b>PS TRUST</b>  <code>ADMIN</code>\n"
        "<b>LUXURY COMMAND CENTER</b>\n"
        f"<code>{GOLD}</code>\n\n"
        "📊  <b>LIVE STORE OVERVIEW</b>\n\n"
        f"📦  Products          <b>{len(products)}</b>\n"
        f"👥  Customers         <b>{len(customers)}</b>\n"
        f"🧾  Total Orders      <b>{len(orders)}</b>\n"
        f"⏳  Pending Payments  <b>{len(pending)}</b>\n"
        f"✅  Paid Orders       <b>{len(paid)}</b>\n"
        f"💰  Paid Revenue      <b>{money(revenue)}</b>\n"
        f"{warning}\n\n"
        f"<code>{GOLD}</code>\n"
        "<i>Manage your digital store from one place.</i>"
    )

def admin_dashboard_keys():
    return K([
        [button("PRODUCT MANAGEMENT", "admin_products")],
        [button("🎟️ COUPON MANAGEMENT", "admin_coupons")],
        [button("⚡ FLASH SALE MANAGEMENT", "admin_flash")],
        [button("📦 LOW STOCK ALERTS", "admin_stock_alerts")],
        [button("PENDING PAYMENTS", "admin_pending")],
        [button("CUSTOMER BROADCAST", "admin_broadcast")]
    ])

async def admin_screen(q):
    if not is_admin(q):
        return await show(q, "⛔ Admin access only.")
    try:
        await show(q, admin_dashboard_text(), admin_dashboard_keys())
    except Exception:
        logging.exception("Admin dashboard failed")
        await show(q, "⚠️ Dashboard could not load. Please try again.")


async def admin(u, c):
    if not is_admin(u):
        return await u.message.reply_text("⛔ Admin access only.")
    try:
        await u.message.reply_text(
            admin_dashboard_text(),
            parse_mode="HTML",
            reply_markup=admin_dashboard_keys()
        )
    except Exception:
        logging.exception("Admin command failed")
        await u.message.reply_text("⚠️ Dashboard could not load. Please try again.")

async def admin_products(q):
    if not is_admin(q):
        return await show(q, "Admin access only.")

    rows = db("GET", "pst_products", {
        "select": "id,name,price,is_active,stock_quantity",
        "order": "created_at.desc",
        "limit": "40"
    }) or []

    keys = [[button("➕ ADD NEW PRODUCT", "admin_add_product")]]
    for x in rows:
        pid = str(x["id"])
        active = bool(x.get("is_active"))
        stock = x.get("stock_quantity")
        stock_text = "Unlimited" if stock is None else str(stock)
        name = str(x.get("name") or "Product")[:25]

        keys.append([button(
            f"{name} | {money(x.get('price'))}",
            "admin_edit:" + pid
        )])
        keys.append([
            button("✏️ EDIT", "admin_edit:" + pid),
            button("🗑️ DELETE", "admin_delete:" + pid)
        ])
        keys.append([
            button("👁️ TEMP REMOVE" if active else "♻️ RESTORE",
                   "admin_toggle:" + pid),
            button("STOCK: " + stock_text, "admin_stock:" + pid)
        ])
        keys.append([button("🎁 FREE ADMIN PURCHASE", "admin_free_buy:" + pid)])

    keys.append([button("BACK TO ADMIN DASHBOARD", "admin")])
    text = (
        "<b>PS TRUST | PRODUCT MANAGEMENT</b>\n\n"
        f"Products found: <b>{len(rows)}</b>\n"
        "<i>EDIT updates details. TEMP REMOVE hides a product from customers. "
        "RESTORE makes it visible again. DELETE asks for confirmation.</i>"
    )
    await show(q, text, K(keys))


async def admin_pending(q):
    if not is_admin(q):
        return await show(q, "Admin access only.")

    rows = db("GET", "pst_orders", {
        "select": "order_code,product_name,total_amount,payment_status,created_at",
        "payment_status": "eq.pending",
        "order": "created_at.desc",
        "limit": "30"
    }) or []

    keys = []
    for x in rows:
        code = str(x.get("order_code") or "")
        keys.append([button(
            f"{code} | {money(x.get('total_amount'))}",
            "admin_order:" + code
        )])

    keys.append([button("BACK TO ADMIN DASHBOARD", "admin")])
    text = "<b>PENDING PAYMENTS</b>\n\n"
    text += f"Pending orders: <b>{len(rows)}</b>\n"
    text += "<i>Select an order to inspect its payment status.</i>"
    await show(q, text, K(keys))

async def admin_stats(q):
    if not is_admin(q):
        return await show(q, "Admin access only.")

    products = db("GET", "pst_products", {
        "select": "id", "limit": "1000"
    }) or []
    customers = db("GET", "pst_customers", {
        "select": "id", "limit": "1000"
    }) or []
    orders = db("GET", "pst_orders", {
        "select": "total_amount,payment_status", "limit": "1000"
    }) or []

    paid = [x for x in orders if x.get("payment_status") == "paid"]
    pending = [x for x in orders if x.get("payment_status") == "pending"]
    revenue = sum(float(x.get("total_amount") or 0) for x in paid)

    text = (
        "<b>PS TRUST | STORE ANALYTICS</b>\n\n"
        f"Products: <b>{len(products)}</b>\n"
        f"Customers: <b>{len(customers)}</b>\n"
        f"Total orders: <b>{len(orders)}</b>\n"
        f"Paid orders: <b>{len(paid)}</b>\n"
        f"Pending payments: <b>{len(pending)}</b>\n"
        f"Verified paid revenue: <b>{money(revenue)}</b>"
    )
    await show(q, text, K([[button("BACK TO ADMIN DASHBOARD", "admin")]]))


async def admin_orders(q):
    if not is_admin(q):
        return await show(q, "Admin access only.")

    rows = db("GET", "pst_orders", {
        "select": "order_code,product_name,total_amount,payment_status,status,created_at",
        "order": "created_at.desc",
        "limit": "30"
    }) or []

    keys = []
    for x in rows:
        code = str(x.get("order_code") or "")
        keys.append([button(
            f"{code} | {str(x.get('payment_status') or 'unknown').upper()}",
            "admin_order:" + code
        )])

    keys.append([button("BACK TO ADMIN DASHBOARD", "admin")])
    await show(
        q,
        f"<b>ALL RECENT ORDERS</b>\n\nShowing {len(rows)} recent orders.\nSelect an order to inspect.",
        K(keys)
    )


async def admin_order_detail(q, code):
    if not is_admin(q):
        return await show(q, "Admin access only.")

    rows = db("GET", "pst_orders", {
        "select": "order_code,product_name,quantity,total_amount,status,payment_status,payment_method,cashfree_order_id,cashfree_payment_id,customer_note,delivery_status,created_at",
        "order_code": "eq." + str(code),
        "limit": "1"
    }) or []

    if not rows:
        return await show(q, "Order not found.", K([
            [button("BACK TO ORDERS", "admin_orders")]
        ]))

    x = rows[0]
    text = (
        "<b>ORDER DETAILS</b>\n\n"
        f"Order: <code>{safe(x.get('order_code'))}</code>\n"
        f"Product: <b>{safe(x.get('product_name'))}</b>\n"
        f"Quantity: {safe(x.get('quantity'))}\n"
        f"Amount: <b>{money(x.get('total_amount'))}</b>\n"
        f"Order status: <b>{safe(x.get('status'))}</b>\n"
        f"Payment status: <b>{safe(x.get('payment_status'))}</b>\n"
        f"Payment method: {safe(x.get('payment_method'))}\n"
        f"Delivery status: {safe(x.get('delivery_status'))}\n"
        f"Cashfree order ID: <code>{safe(x.get('cashfree_order_id'))}</code>\n"
        f"Cashfree payment ID: <code>{safe(x.get('cashfree_payment_id'))}</code>\n"
        f"Customer note: {safe(x.get('customer_note'))}"
    )
    await show(q, text, K([
        [button("BACK TO ORDERS", "admin_orders")],
        [button("ADMIN DASHBOARD", "admin")]
    ]))

async def products_command(u,c):
    if not is_admin(u):
        return await u.message.reply_text("Admin access only.")
    rows=db("GET","pst_products",{"select":"id,name,price,is_active","limit":"50"})
    msg="\n".join(f"{safe(x['name'])} | {money(x['price'])} | {x['id']} | Active:{x['is_active']}" for x in rows)
    await u.message.reply_text(msg or "No products.",parse_mode="HTML")

async def pending_command(u,c):
    if not is_admin(u):
        return await u.message.reply_text("Admin access only.")
    rows=db("GET","pst_orders",{"select":"order_code,product_name,total_amount","payment_status":"eq.pending","limit":"30"})
    await u.message.reply_text("\n".join(f"{x['order_code']} | {x['product_name']} | {money(x['total_amount'])}" for x in rows) or "No pending orders.")

async def myid(u,c):
    await u.message.reply_text(f"Telegram ID: {u.effective_user.id}")

def main():
    if not TOKEN or not URL or not KEY:
        raise SystemExit("Missing required credentials in .env")
    app=Application.builder().token(TOKEN).request(HTTPXRequest(connect_timeout=45,read_timeout=45,write_timeout=45,pool_timeout=45,connection_pool_size=8)).get_updates_request(HTTPXRequest(connect_timeout=45,read_timeout=45,write_timeout=45,pool_timeout=45)).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("admin",admin))
    app.add_handler(CommandHandler("products",products_command))
    app.add_handler(CommandHandler("pending",pending_command))
    app.add_handler(CommandHandler("myid",myid))
    app.add_handler(CallbackQueryHandler(callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_message))
    print("PS TRUST PREMIUM STORE STARTING...")

    app.run_polling(bootstrap_retries=-1, timeout=30, poll_interval=2)

if __name__=="__main__":
    main()
