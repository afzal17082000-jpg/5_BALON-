# 🚗 Shina Do'kon Boshqaruv Boti

## Funksiyalar
- ✅ Yangi va ishlatilgan shina kirimi
- ✅ Shina sotuvi (foyda avtomatik hisoblanadi)
- ✅ Ombor holati (qoldiq ko'rish)
- ✅ Kunlik va oylik hisobot
- ✅ Foyda hisobi (bugun + oy + ombor qiymati)
- ✅ Har kuni 20:00 avtomatik hisobot
- ✅ Har oy 1-sana yakuniy hisobot

---

## O'rnatish

### 1️⃣ Bot yaratish
1. `@BotFather` → `/newbot`
2. Token oling: `123456:ABC...`

### 2️⃣ OWNER_ID olish
1. `@userinfobot` ga `/start` yuboring
2. Sizning ID raqamingiz ko'rinadi: masalan `987654321`

### 3️⃣ GitHub ga yuklash
Barcha fayllarni yangi repoga yuklang:
- `bot.py`
- `requirements.txt`
- `render.yaml`

### 4️⃣ Render.com da deploy
1. [render.com](https://render.com) → **New → Worker**
2. GitHub reponi ulang
3. Environment Variables:
   - `BOT_TOKEN` = BotFather tokeni
   - `OWNER_ID` = Sizning Telegram ID (avtomatik hisobotlar uchun)
4. **Deploy** → Tayyor! 🎉

---

## Foydalanish

### Menyu
Botga `/start` yuboring — tugmalar chiqadi:
```
📦 Kirim qilish   💰 Sotuv qilish
🏪 Ombor holati   📊 Hisobot
📈 Foyda hisob    ❓ Yordam
```

### Kirim jarayoni
```
1. "📦 Kirim qilish" bosing
2. Tur tanlang: Yangi / Ishlatilgan
3. O'lcham kiriting: 205/55 R16
4. Brend: Michelin
5. Kirim narxi: 350000
6. Sotuv narxi: 500000
7. Soni: 4
8. Tasdiqlang ✅
```

### Sotuv jarayoni
```
1. "💰 Sotuv qilish" bosing
2. Ombordan shinani tanlang
3. Soni kiriting: 2
4. Narxni tasdiqlang yoki o'zgartiring
5. Tasdiqlang ✅ — Foyda ko'rinadi
```

---

## Avtomatik eslatmalar
- ⏰ **Har kuni 20:00** — kunlik sotuv/kirim hisoboti
- 📅 **Har oy 1-sana 09:00** — o'tgan oyning yakuniy hisoboti

---

## Bir nechta do'kon uchun
Har bir do'kon uchun:
1. Alohida `@BotFather` da yangi bot yarating
2. Alohida Render servis yarating
3. Har xil `BOT_TOKEN` va `OWNER_ID` bering
