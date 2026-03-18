import os
import json
import asyncio
from datetime import datetime, timedelta
from collections import defaultdict
import calendar

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, ContextTypes, filters
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ─── STATES ──────────────────────────────────────────────────────────────────
(
    KIRIM_TURI, KIRIM_OLCHAM, KIRIM_BREND, KIRIM_MIQDOR,
    KIRIM_NARX, KIRIM_SONI, KIRIM_CONFIRM,
    SOTUV_TANLASH, SOTUV_SONI, SOTUV_NARX, SOTUV_CONFIRM,
) = range(11)

# ─── DATA ────────────────────────────────────────────────────────────────────
DATA_FILE = "tires.json"

def load():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"stock": [], "transactions": []}

def save(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def today():
    return datetime.now().strftime("%Y-%m-%d")

def this_month():
    return datetime.now().strftime("%Y-%m")

def fmt(n):
    return f"{n:,.0f} so'm"

# ─── STOCK HELPERS ───────────────────────────────────────────────────────────
def find_stock(data, olcham, brend, turi):
    for item in data["stock"]:
        if (item["olcham"].lower() == olcham.lower() and
            item["brend"].lower() == brend.lower() and
            item["turi"] == turi):
            return item
    return None

def stock_summary(data):
    lines = []
    yangi = [s for s in data["stock"] if s["turi"] == "yangi" and s["soni"] > 0]
    ishlatilgan = [s for s in data["stock"] if s["turi"] == "ishlatilgan" and s["soni"] > 0]

    if yangi:
        lines.append("🆕 *Yangi shinalar:*")
        for s in sorted(yangi, key=lambda x: x["olcham"]):
            lines.append(
                f"  📦 `{s['olcham']}` *{s['brend']}*\n"
                f"     Soni: *{s['soni']} ta* | Narx: {fmt(s['kirim_narx'])} → {fmt(s['sotuv_narx'])}"
            )

    if ishlatilgan:
        lines.append("\n♻️ *Ishlatilgan shinalar:*")
        for s in sorted(ishlatilgan, key=lambda x: x["olcham"]):
            lines.append(
                f"  📦 `{s['olcham']}` *{s['brend']}*\n"
                f"     Soni: *{s['soni']} ta* | Narx: {fmt(s['kirim_narx'])} → {fmt(s['sotuv_narx'])}"
            )

    if not lines:
        return "📭 Ombor bo'sh."

    total_yangi = sum(s["soni"] for s in yangi)
    total_ish = sum(s["soni"] for s in ishlatilgan)
    lines.append(f"\n📊 Jami: *{total_yangi + total_ish} ta* ({total_yangi} yangi, {total_ish} ishlatilgan)")
    return "\n".join(lines)

# ─── /start ───────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📦 Kirim qilish", callback_data="menu:kirim"),
         InlineKeyboardButton("💰 Sotuv qilish", callback_data="menu:sotuv")],
        [InlineKeyboardButton("🏪 Ombor holati", callback_data="menu:ombor"),
         InlineKeyboardButton("📊 Hisobot", callback_data="menu:hisobot")],
        [InlineKeyboardButton("📈 Foyda hisob", callback_data="menu:foyda"),
         InlineKeyboardButton("❓ Yordam", callback_data="menu:yordam")],
    ]
    text = (
        "🚗 *Shina Do'kon Boshqaruv Boti*\n\n"
        "Assalomu alaykum! Quyidagi amallardan birini tanlang:"
    )
    if update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data.split(":")[1]

    if action == "kirim":
        await start_kirim(update, ctx)
    elif action == "sotuv":
        await start_sotuv(update, ctx)
    elif action == "ombor":
        data = load()
        await query.edit_message_text(
            "🏪 *Ombor Holati*\n\n" + stock_summary(data),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
        )
    elif action == "hisobot":
        await show_hisobot_menu(query)
    elif action == "foyda":
        await show_foyda(query)
    elif action == "yordam":
        await show_yordam(query)
    elif action == "back":
        await cmd_start(update, ctx)

# ─── KIRIM CONVERSATION ───────────────────────────────────────────────────────
async def start_kirim(update, ctx):
    query = update.callback_query
    keyboard = [
        [InlineKeyboardButton("🆕 Yangi shina", callback_data="turi:yangi")],
        [InlineKeyboardButton("♻️ Ishlatilgan shina", callback_data="turi:ishlatilgan")],
        [InlineKeyboardButton("🔙 Bekor qilish", callback_data="menu:back")],
    ]
    await query.edit_message_text(
        "📦 *Kirim — Shina turi:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return KIRIM_TURI

async def kirim_turi(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    turi = query.data.split(":")[1]
    ctx.user_data["kirim"] = {"turi": turi}

    emoji = "🆕" if turi == "yangi" else "♻️"
    await query.edit_message_text(
        f"{emoji} *{turi.capitalize()} shina*\n\n"
        f"📏 O'lchamni kiriting:\n"
        f"Masalan: `205/55 R16` yoki `185/65 R15`",
        parse_mode="Markdown"
    )
    return KIRIM_OLCHAM

async def kirim_olcham(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    olcham = update.message.text.strip().upper()
    ctx.user_data["kirim"]["olcham"] = olcham
    await update.message.reply_text(
        f"✅ O'lcham: `{olcham}`\n\n🏷️ *Brend nomini kiriting:*\nMasalan: `Michelin`, `Bridgestone`, `Nokian`",
        parse_mode="Markdown"
    )
    return KIRIM_BREND

async def kirim_brend(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    brend = update.message.text.strip()
    ctx.user_data["kirim"]["brend"] = brend
    await update.message.reply_text(
        f"✅ Brend: *{brend}*\n\n💵 *Kirim narxini kiriting (1 ta uchun):*\nMasalan: `350000`",
        parse_mode="Markdown"
    )
    return KIRIM_NARX

async def kirim_narx(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        narx = float(update.message.text.replace(",", "").replace(" ", ""))
        ctx.user_data["kirim"]["kirim_narx"] = narx
        await update.message.reply_text(
            f"✅ Kirim narxi: *{fmt(narx)}*\n\n💰 *Sotuv narxini kiriting (1 ta uchun):*",
            parse_mode="Markdown"
        )
        return KIRIM_MIQDOR
    except ValueError:
        await update.message.reply_text("❌ Faqat raqam kiriting. Masalan: `350000`", parse_mode="Markdown")
        return KIRIM_NARX

async def kirim_miqdor(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        sotuv_narx = float(update.message.text.replace(",", "").replace(" ", ""))
        ctx.user_data["kirim"]["sotuv_narx"] = sotuv_narx
        kirim_narx = ctx.user_data["kirim"]["kirim_narx"]
        marja = sotuv_narx - kirim_narx
        marja_pct = (marja / kirim_narx * 100) if kirim_narx > 0 else 0

        await update.message.reply_text(
            f"✅ Sotuv narxi: *{fmt(sotuv_narx)}*\n"
            f"📈 Marja: *{fmt(marja)}* ({marja_pct:.1f}%)\n\n"
            f"📦 *Necha dona kirim bo'ldi?*",
            parse_mode="Markdown"
        )
        return KIRIM_SONI
    except ValueError:
        await update.message.reply_text("❌ Faqat raqam kiriting.", parse_mode="Markdown")
        return KIRIM_MIQDOR

async def kirim_soni(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        soni = int(update.message.text.strip())
        k = ctx.user_data["kirim"]
        k["soni"] = soni

        marja = k["sotuv_narx"] - k["kirim_narx"]
        jami_kirim = k["kirim_narx"] * soni
        jami_potensial = marja * soni

        keyboard = [
            [InlineKeyboardButton("✅ Tasdiqlash", callback_data="kirim:confirm"),
             InlineKeyboardButton("❌ Bekor qilish", callback_data="menu:back")]
        ]
        await update.message.reply_text(
            f"📋 *Kirim ma'lumotlari:*\n\n"
            f"🔹 Tur: *{'🆕 Yangi' if k['turi'] == 'yangi' else '♻️ Ishlatilgan'}*\n"
            f"🔹 O'lcham: `{k['olcham']}`\n"
            f"🔹 Brend: *{k['brend']}*\n"
            f"🔹 Soni: *{soni} ta*\n"
            f"🔹 Kirim narxi: *{fmt(k['kirim_narx'])}* / ta\n"
            f"🔹 Sotuv narxi: *{fmt(k['sotuv_narx'])}* / ta\n"
            f"🔹 Jami sarflangan: *{fmt(jami_kirim)}*\n"
            f"🔹 Potensial foyda: *{fmt(jami_potensial)}*\n\n"
            f"Tasdiqlaysizmi?",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return KIRIM_CONFIRM
    except ValueError:
        await update.message.reply_text("❌ Faqat butun son kiriting. Masalan: `4`", parse_mode="Markdown")
        return KIRIM_SONI

async def kirim_confirm(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data != "kirim:confirm":
        await cmd_start(update, ctx)
        return ConversationHandler.END

    k = ctx.user_data.get("kirim", {})
    data = load()

    existing = find_stock(data, k["olcham"], k["brend"], k["turi"])
    if existing:
        existing["soni"] += k["soni"]
        existing["kirim_narx"] = k["kirim_narx"]
        existing["sotuv_narx"] = k["sotuv_narx"]
    else:
        data["stock"].append({
            "olcham": k["olcham"],
            "brend": k["brend"],
            "turi": k["turi"],
            "soni": k["soni"],
            "kirim_narx": k["kirim_narx"],
            "sotuv_narx": k["sotuv_narx"],
        })

    data["transactions"].append({
        "tur": "kirim",
        "olcham": k["olcham"],
        "brend": k["brend"],
        "shina_turi": k["turi"],
        "soni": k["soni"],
        "kirim_narx": k["kirim_narx"],
        "sotuv_narx": k["sotuv_narx"],
        "jami": k["kirim_narx"] * k["soni"],
        "sana": now_str(),
    })
    save(data)

    emoji = "🆕" if k["turi"] == "yangi" else "♻️"
    await query.edit_message_text(
        f"✅ *Kirim muvaffaqiyatli saqlandi!*\n\n"
        f"{emoji} `{k['olcham']}` *{k['brend']}* — *{k['soni']} ta*\n"
        f"💵 {fmt(k['kirim_narx'])} → {fmt(k['sotuv_narx'])}\n\n"
        f"🏪 Ombordagi jami: *{(existing['soni'] if existing else k['soni'])} ta*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
    )
    ctx.user_data.pop("kirim", None)
    return ConversationHandler.END

# ─── SOTUV CONVERSATION ───────────────────────────────────────────────────────
async def start_sotuv(update, ctx):
    query = update.callback_query
    data = load()

    available = [s for s in data["stock"] if s["soni"] > 0]
    if not available:
        await query.edit_message_text(
            "📭 *Ombor bo'sh!*\n\nAvval kirim qiling.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
        )
        return ConversationHandler.END

    keyboard = []
    for s in sorted(available, key=lambda x: x["olcham"]):
        emoji = "🆕" if s["turi"] == "yangi" else "♻️"
        label = f"{emoji} {s['olcham']} {s['brend']} ({s['soni']} ta)"
        key = f"sotuv_item:{s['olcham']}|{s['brend']}|{s['turi']}"
        keyboard.append([InlineKeyboardButton(label, callback_data=key)])
    keyboard.append([InlineKeyboardButton("🔙 Bekor qilish", callback_data="menu:back")])

    await query.edit_message_text(
        "💰 *Sotuv — Shinani tanlang:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return SOTUV_TANLASH

async def sotuv_tanlash(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.replace("sotuv_item:", "").split("|")
    olcham, brend, turi = parts[0], parts[1], parts[2]
    ctx.user_data["sotuv"] = {"olcham": olcham, "brend": brend, "turi": turi}

    data = load()
    stock = find_stock(data, olcham, brend, turi)
    emoji = "🆕" if turi == "yangi" else "♻️"

    await query.edit_message_text(
        f"{emoji} `{olcham}` *{brend}*\n"
        f"Omborda: *{stock['soni']} ta*\n"
        f"Belgilangan sotuv narxi: *{fmt(stock['sotuv_narx'])}*\n\n"
        f"📦 *Necha dona sotildi?*",
        parse_mode="Markdown"
    )
    return SOTUV_SONI

async def sotuv_soni(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        soni = int(update.message.text.strip())
        s = ctx.user_data["sotuv"]
        data = load()
        stock = find_stock(data, s["olcham"], s["brend"], s["turi"])

        if soni > stock["soni"]:
            await update.message.reply_text(
                f"❌ Omborda faqat *{stock['soni']} ta* bor!\nQayta kiriting:",
                parse_mode="Markdown"
            )
            return SOTUV_SONI

        ctx.user_data["sotuv"]["soni"] = soni
        ctx.user_data["sotuv"]["default_narx"] = stock["sotuv_narx"]

        keyboard = [
            [InlineKeyboardButton(f"✅ Standart narx: {fmt(stock['sotuv_narx'])}", callback_data=f"sotuv_narx:{stock['sotuv_narx']}")],
            [InlineKeyboardButton("✏️ Boshqa narx kiritish", callback_data="sotuv_narx:other")],
        ]
        await update.message.reply_text(
            f"✅ Soni: *{soni} ta*\n\n💰 *Sotuv narxi:*",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        return SOTUV_NARX
    except ValueError:
        await update.message.reply_text("❌ Butun son kiriting. Masalan: `2`", parse_mode="Markdown")
        return SOTUV_SONI

async def sotuv_narx_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    val = query.data.replace("sotuv_narx:", "")

    if val == "other":
        await query.edit_message_text("✏️ *Sotuv narxini kiriting:*", parse_mode="Markdown")
        return SOTUV_NARX
    else:
        narx = float(val)
        await process_sotuv_narx(query.message, ctx, narx, edit=True, query=query)
        return SOTUV_CONFIRM

async def sotuv_narx_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        narx = float(update.message.text.replace(",", "").replace(" ", ""))
        await process_sotuv_narx(update.message, ctx, narx)
        return SOTUV_CONFIRM
    except ValueError:
        await update.message.reply_text("❌ Faqat raqam kiriting.", parse_mode="Markdown")
        return SOTUV_NARX

async def process_sotuv_narx(message, ctx, narx, edit=False, query=None):
    s = ctx.user_data["sotuv"]
    s["sotuv_narx"] = narx
    data = load()
    stock = find_stock(data, s["olcham"], s["brend"], s["turi"])
    kirim_narx = stock["kirim_narx"]
    foyda_bitta = narx - kirim_narx
    jami_foyda = foyda_bitta * s["soni"]
    jami_summa = narx * s["soni"]

    s["kirim_narx"] = kirim_narx
    emoji = "🆕" if s["turi"] == "yangi" else "♻️"

    keyboard = [
        [InlineKeyboardButton("✅ Tasdiqlash", callback_data="sotuv:confirm"),
         InlineKeyboardButton("❌ Bekor qilish", callback_data="menu:back")]
    ]
    text = (
        f"📋 *Sotuv ma'lumotlari:*\n\n"
        f"{emoji} `{s['olcham']}` *{s['brend']}*\n"
        f"🔹 Soni: *{s['soni']} ta*\n"
        f"🔹 Sotuv narxi: *{fmt(narx)}* / ta\n"
        f"🔹 Kirim narxi: *{fmt(kirim_narx)}* / ta\n"
        f"🔹 Jami tushum: *{fmt(jami_summa)}*\n"
        f"🔹 Foyda: *{fmt(jami_foyda)}* "
        f"({'✅' if jami_foyda >= 0 else '🔴'})\n\n"
        f"Tasdiqlaysizmi?"
    )
    if edit and query:
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def sotuv_confirm(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data != "sotuv:confirm":
        await cmd_start(update, ctx)
        return ConversationHandler.END

    s = ctx.user_data.get("sotuv", {})
    data = load()
    stock = find_stock(data, s["olcham"], s["brend"], s["turi"])

    stock["soni"] -= s["soni"]
    foyda = (s["sotuv_narx"] - s["kirim_narx"]) * s["soni"]

    data["transactions"].append({
        "tur": "sotuv",
        "olcham": s["olcham"],
        "brend": s["brend"],
        "shina_turi": s["turi"],
        "soni": s["soni"],
        "kirim_narx": s["kirim_narx"],
        "sotuv_narx": s["sotuv_narx"],
        "jami": s["sotuv_narx"] * s["soni"],
        "foyda": foyda,
        "sana": now_str(),
    })
    save(data)

    emoji = "🆕" if s["turi"] == "yangi" else "♻️"
    await query.edit_message_text(
        f"✅ *Sotuv muvaffaqiyatli saqlandi!*\n\n"
        f"{emoji} `{s['olcham']}` *{s['brend']}* — *{s['soni']} ta*\n"
        f"💵 Tushum: *{fmt(s['sotuv_narx'] * s['soni'])}*\n"
        f"📈 Foyda: *{fmt(foyda)}*\n\n"
        f"🏪 Qolgan: *{stock['soni']} ta*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
    )
    ctx.user_data.pop("sotuv", None)
    return ConversationHandler.END

# ─── HISOBOT ─────────────────────────────────────────────────────────────────
async def show_hisobot_menu(query):
    keyboard = [
        [InlineKeyboardButton("📅 Bugungi hisobot", callback_data="hisobot:bugun"),
         InlineKeyboardButton("📆 Oylik hisobot", callback_data="hisobot:oy")],
        [InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]
    ]
    await query.edit_message_text(
        "📊 *Hisobot turini tanlang:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def handle_hisobot(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    period = query.data.split(":")[1]
    data = load()

    if period == "bugun":
        prefix = today()
        title = f"📅 Bugungi Hisobot — {today()}"
    else:
        prefix = this_month()
        now = datetime.now()
        title = f"📆 {now.strftime('%B %Y')} — Oylik Hisobot"

    transactions = [t for t in data["transactions"] if t["sana"].startswith(prefix)]

    kirimlar = [t for t in transactions if t["tur"] == "kirim"]
    sotuvlar = [t for t in transactions if t["tur"] == "sotuv"]

    lines = [f"*{title}*\n"]

    if sotuvlar:
        lines.append("💰 *Sotuvlar:*")
        total_sotuv = sum(t["jami"] for t in sotuvlar)
        total_foyda = sum(t.get("foyda", 0) for t in sotuvlar)
        for t in sotuvlar:
            emoji = "🆕" if t["shina_turi"] == "yangi" else "♻️"
            lines.append(f"  {emoji} `{t['olcham']}` {t['brend']} — {t['soni']} ta → {fmt(t['jami'])}")
        lines.append(f"  💸 Jami tushum: *{fmt(total_sotuv)}*")
        lines.append(f"  📈 Jami foyda: *{fmt(total_foyda)}*\n")
    else:
        lines.append("💰 Sotuv yo'q.\n")

    if kirimlar:
        lines.append("📦 *Kirimlar:*")
        total_kirim = sum(t["jami"] for t in kirimlar)
        for t in kirimlar:
            emoji = "🆕" if t["shina_turi"] == "yangi" else "♻️"
            lines.append(f"  {emoji} `{t['olcham']}` {t['brend']} — {t['soni']} ta → {fmt(t['jami'])}")
        lines.append(f"  💸 Jami sarflangan: *{fmt(total_kirim)}*")
    else:
        lines.append("📦 Kirim yo'q.")

    await query.edit_message_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
    )

# ─── FOYDA ───────────────────────────────────────────────────────────────────
async def show_foyda(query):
    data = load()
    now = datetime.now()

    # Bu oy
    month_sales = [t for t in data["transactions"]
                   if t["tur"] == "sotuv" and t["sana"].startswith(this_month())]
    # Bugun
    today_sales = [t for t in data["transactions"]
                   if t["tur"] == "sotuv" and t["sana"].startswith(today())]

    def calc(sales):
        tushum = sum(t["jami"] for t in sales)
        foyda = sum(t.get("foyda", 0) for t in sales)
        soni = sum(t["soni"] for t in sales)
        return tushum, foyda, soni

    t_bugun, f_bugun, s_bugun = calc(today_sales)
    t_oy, f_oy, s_oy = calc(month_sales)

    # Kategoriya bo'yicha foyda (bu oy)
    by_type = {"yangi": 0, "ishlatilgan": 0}
    for t in month_sales:
        by_type[t["shina_turi"]] = by_type.get(t["shina_turi"], 0) + t.get("foyda", 0)

    # Ombor qiymati
    stock_val = sum(s["kirim_narx"] * s["soni"] for s in data["stock"])
    stock_potential = sum((s["sotuv_narx"] - s["kirim_narx"]) * s["soni"] for s in data["stock"])

    lines = [
        "📈 *Foyda Hisobi*\n",
        f"*📅 Bugun:*",
        f"  Sotuv: *{s_bugun} ta* | Tushum: *{fmt(t_bugun)}*",
        f"  Foyda: *{fmt(f_bugun)}*\n",
        f"*📆 Bu oy ({now.strftime('%B')}):*",
        f"  Sotuv: *{s_oy} ta* | Tushum: *{fmt(t_oy)}*",
        f"  Foyda: *{fmt(f_oy)}*",
        f"  🆕 Yangi shinadan: *{fmt(by_type.get('yangi',0))}*",
        f"  ♻️ Ishlatilgandan: *{fmt(by_type.get('ishlatilgan',0))}*\n",
        f"*🏪 Ombor:*",
        f"  Joriy qiymat: *{fmt(stock_val)}*",
        f"  Potensial foyda: *{fmt(stock_potential)}*",
    ]

    await query.edit_message_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
    )

# ─── YORDAM ───────────────────────────────────────────────────────────────────
async def show_yordam(query):
    text = (
        "❓ *Yordam*\n\n"
        "*📦 Kirim qilish:*\n"
        "Yangi yoki ishlatilgan shinani omborga kiriting.\n"
        "O'lcham + brend + kirim narxi + sotuv narxi + soni.\n\n"
        "*💰 Sotuv qilish:*\n"
        "Ombordan shina sotish. Foyda avtomatik hisoblanadi.\n\n"
        "*🏪 Ombor holati:*\n"
        "Hozir omborda nechta shina borligini ko'ring.\n\n"
        "*📊 Hisobot:*\n"
        "Kunlik va oylik sotuv + kirim hisoboti.\n\n"
        "*📈 Foyda hisob:*\n"
        "Bugungi va oylik foyda, ombor qiymati.\n\n"
        "━━━━━━━━━━━━━━━\n"
        "🕗 *Avtomatik eslatmalar:*\n"
        "• Har kuni 20:00 — kunlik hisobot\n"
        "• Har oy 1-sana — oylik yakuniy hisobot"
    )
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Menyu", callback_data="menu:back")]])
    )

# ─── SCHEDULED ────────────────────────────────────────────────────────────────
async def daily_report(app):
    """Har kuni 20:00 da kunlik hisobot"""
    owner_id = os.environ.get("OWNER_ID")
    if not owner_id:
        return

    data = load()
    today_sales = [t for t in data["transactions"]
                   if t["tur"] == "sotuv" and t["sana"].startswith(today())]
    today_kirim = [t for t in data["transactions"]
                   if t["tur"] == "kirim" and t["sana"].startswith(today())]

    total_sotuv = sum(t["jami"] for t in today_sales)
    total_foyda = sum(t.get("foyda", 0) for t in today_sales)
    total_kirim_sum = sum(t["jami"] for t in today_kirim)

    if not today_sales and not today_kirim:
        msg = f"📅 *{today()} — Bugun faoliyat yo'q.*"
    else:
        lines = [f"📊 *{today()} — Kunlik Hisobot*\n"]
        if today_sales:
            lines.append(f"💰 Sotuv: *{len(today_sales)} ta tranzaksiya*")
            lines.append(f"   Tushum: *{fmt(total_sotuv)}*")
            lines.append(f"   Foyda: *{fmt(total_foyda)}*")
        if today_kirim:
            lines.append(f"\n📦 Kirim: *{sum(t['soni'] for t in today_kirim)} ta shina*")
            lines.append(f"   Sarflangan: *{fmt(total_kirim_sum)}*")
        msg = "\n".join(lines)

    try:
        await app.bot.send_message(chat_id=int(owner_id), text=msg, parse_mode="Markdown")
    except Exception as e:
        print(f"Daily report error: {e}")

async def monthly_report(app):
    """Har oy 1-sanasida oylik hisobot"""
    owner_id = os.environ.get("OWNER_ID")
    if not owner_id:
        return

    now = datetime.now()
    last = (now.replace(day=1) - timedelta(days=1))
    month_str = last.strftime("%Y-%m")
    month_name = last.strftime("%B %Y")

    data = load()
    sales = [t for t in data["transactions"]
             if t["tur"] == "sotuv" and t["sana"].startswith(month_str)]
    kirims = [t for t in data["transactions"]
              if t["tur"] == "kirim" and t["sana"].startswith(month_str)]

    total_foyda = sum(t.get("foyda", 0) for t in sales)
    total_sotuv = sum(t["jami"] for t in sales)
    total_kirim = sum(t["jami"] for t in kirims)

    msg = (
        f"📆 *{month_name} — Oylik Yakuniy Hisobot*\n\n"
        f"💰 Sotuv: *{sum(t['soni'] for t in sales)} ta*\n"
        f"   Tushum: *{fmt(total_sotuv)}*\n"
        f"   Foyda: *{fmt(total_foyda)}*\n\n"
        f"📦 Kirim: *{sum(t['soni'] for t in kirims)} ta*\n"
        f"   Sarflangan: *{fmt(total_kirim)}*\n\n"
        f"💹 Sof foyda: *{fmt(total_foyda)}*"
    )
    try:
        await app.bot.send_message(chat_id=int(owner_id), text=msg, parse_mode="Markdown")
    except Exception as e:
        print(f"Monthly report error: {e}")

# ─── MAIN ─────────────────────────────────────────────────────────────────────
def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise ValueError("BOT_TOKEN yo'q!")

    app = Application.builder().token(token).build()

    # Kirim conversation
    kirim_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_kirim, pattern="^menu:kirim$")],
        states={
            KIRIM_TURI:    [CallbackQueryHandler(kirim_turi, pattern="^turi:")],
            KIRIM_OLCHAM:  [MessageHandler(filters.TEXT & ~filters.COMMAND, kirim_olcham)],
            KIRIM_BREND:   [MessageHandler(filters.TEXT & ~filters.COMMAND, kirim_brend)],
            KIRIM_NARX:    [MessageHandler(filters.TEXT & ~filters.COMMAND, kirim_narx)],
            KIRIM_MIQDOR:  [MessageHandler(filters.TEXT & ~filters.COMMAND, kirim_miqdor)],
            KIRIM_SONI:    [MessageHandler(filters.TEXT & ~filters.COMMAND, kirim_soni)],
            KIRIM_CONFIRM: [CallbackQueryHandler(kirim_confirm, pattern="^kirim:confirm$|^menu:back$")],
        },
        fallbacks=[CallbackQueryHandler(cmd_start, pattern="^menu:back$")],
        allow_reentry=True,
    )

    # Sotuv conversation
    sotuv_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_sotuv, pattern="^menu:sotuv$")],
        states={
            SOTUV_TANLASH: [CallbackQueryHandler(sotuv_tanlash, pattern="^sotuv_item:")],
            SOTUV_SONI:    [MessageHandler(filters.TEXT & ~filters.COMMAND, sotuv_soni)],
            SOTUV_NARX:    [
                CallbackQueryHandler(sotuv_narx_callback, pattern="^sotuv_narx:"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, sotuv_narx_text),
            ],
            SOTUV_CONFIRM: [CallbackQueryHandler(sotuv_confirm, pattern="^sotuv:confirm$|^menu:back$")],
        },
        fallbacks=[CallbackQueryHandler(cmd_start, pattern="^menu:back$")],
        allow_reentry=True,
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(kirim_conv)
    app.add_handler(sotuv_conv)
    app.add_handler(CallbackQueryHandler(handle_menu, pattern="^menu:"))
    app.add_handler(CallbackQueryHandler(handle_hisobot, pattern="^hisobot:"))

    # Scheduler
    scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")
    scheduler.add_job(daily_report, "cron", hour=20, minute=0, args=[app])
    scheduler.add_job(monthly_report, "cron", day=1, hour=9, minute=0, args=[app])
    scheduler.start()

    print("✅ Shina boti ishga tushdi!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
