"""Yandex orqali ketadigan zakazlar: alohida bo'limga tushadi, kuryer havolasi kuzatiladi va mijozga yuboriladi.

Yoqish: YANDEX_MAVZU = sotuv guruhidagi "Yandex" bo'limi raqami. Kuryerni odam chaqiradi, bot faqat nazorat qiladi.
Sotuvchi qo'lda yozgan zakazga tegilmaydi, faqat kuzatiladi. Holati: bot kartasida self.d["tasdiq"][xabar]["yandex"],
qo'lda yozilganida self.d["yandex_qolda"][xabar] = {vaqt, muddat, nom, mijoz, havola, topsh}.
"""
import html
import logging
import re
from datetime import datetime, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TelegramError

log = logging.getLogger("lichka")
YANDEX = re.compile(r"\b(yan\w?de|ynade|янд[еэ])\w*", re.I)  # yandex, yanwdex, ynadex, Яндекс
HAVOLA = re.compile(r"https?://(?:delivery|dostavka)\.yandex\.[a-z.]+/route\S+", re.I)
TELEFON = re.compile(r"(?:\+?998)?[\s\-(]*\d{2}[\s\-)]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)")
YANDEX_KUTISH = timedelta(minutes=30)
YANDEX_ESKI = timedelta(days=2)  # bundan eski zakaz endi kuzatilmaydi
ISH_BOSHI, ISH_OXIRI = (9, 30), (18, 0)  # eslatma faqat shu orada


def telefonlar(matn):
    return {re.sub(r"\D", "", x)[-9:] for x in TELEFON.findall(matn or "")}


class Yandex:
    def yandexmi(self, ch):
        z = ch.get("zakaz") or {}
        return bool(self.yandex_id and not ch.get("guruh") and not (ch.get("karta") or {}).get("faqat_zakaz") and YANDEX.search(z.get("yetkazish") or ""))

    def yandex_kochdi(self, ch, t):
        """Zakaz boshqa bo'limga o'tishi kerak: Yandexdan yuboriladigan bo'ldi yoki aksincha."""
        return bool(self.yandex_id) and not self.pauzada(ch) and self.yandexmi(ch) != bool(t.get("yandex"))

    def yandex_kuzat(self, m):
        """Sotuvchi Yandex bo'limiga yozgan zakaz yoki zakazga "Yandexdan yuboring" degan javobi."""
        matn = m.text or m.caption or ""
        if not self.yandex_id or not m.is_topic_message or m.message_thread_id != self.yandex_id or m.from_user and m.from_user.is_bot or not YANDEX.search(matn):
            return
        i, j = m.message_id, m.reply_to_message
        if j and j.message_id != m.message_thread_id:
            i, matn = j.message_id, getattr(j, "text", None) or getattr(j, "caption", None) or ""
        if not telefonlar(matn) and len(matn.splitlines()) < 2 or str(i) in self.d["yandex_qolda"] or str(i) in self.d["tasdiq"]:
            return  # "Yandexdan chiqdimi?" kabi oddiy gap
        y = self.yandex_yozuvi(self.qolda_nomi(matn), matn)
        for k, eski in self.yandex_ochiq().items():
            if self.sodda(eski["nom"]) == self.sodda(y["nom"]) or y["mijoz"] and eski["mijoz"] == y["mijoz"]:
                if k in self.d["tasdiq"]:
                    return  # botning kartasi kuzatilyapti
                del self.d["yandex_qolda"][k]  # sotuvchi qayta yozdi
        self.d["yandex_qolda"][str(i)] = y
        for k in list(self.d["yandex_qolda"])[:-200]:
            del self.d["yandex_qolda"][k]
        self.saqla()

    def yandex_topilgan(self):
        """Kuzatuvdagi hamma zakaz: xabar -> yozuv."""
        return {**self.d["yandex_qolda"], **{i: t["yandex"] for i, t in self.d["tasdiq"].items() if t.get("yandex") and not t.get("eskirgan")}}

    def yandex_muddati(self, matn):
        """Havola qachongacha kutiladi: tashlanganidan yarim soat, oldindan berilgan zakazda o'sha kuni ertalab. Faqat ish vaqti."""
        hozir = self.hozir()
        vaqt = hozir + YANDEX_KUTISH
        for kun, oy in re.findall(r"(?<!\d)(\d{2})\.(\d{2})(?!\d)", matn or ""):
            for yil in (hozir.year, hozir.year + 1):
                try:
                    k = hozir.replace(year=yil, month=int(oy), day=int(kun), hour=10, minute=30)
                except ValueError:
                    continue
                if timedelta(0) < k.date() - hozir.date() <= timedelta(days=7):
                    vaqt = max(vaqt, k)
        if (vaqt.hour, vaqt.minute) > ISH_OXIRI:
            vaqt = (vaqt + timedelta(days=1)).replace(hour=ISH_BOSHI[0], minute=ISH_BOSHI[1])
        elif (vaqt.hour, vaqt.minute) < ISH_BOSHI:
            vaqt = vaqt.replace(hour=ISH_BOSHI[0], minute=ISH_BOSHI[1])
        return vaqt

    def yandex_yoz(self, i, nom, matn, kalit=None):
        """Bot tashlagan zakazni kuzatuvga oladi."""
        self.d["tasdiq"][str(i)]["yandex"] = self.yandex_yozuvi(nom, matn, kalit)
        self.saqla()

    def yandex_yozuvi(self, nom, matn, kalit=None):
        return {"vaqt": self.hozir().isoformat(), "muddat": self.yandex_muddati(matn).isoformat(), "nom": nom[:40], "mijoz": kalit or self.yandex_mijozi(matn)}

    def yandex_mijozi(self, matn):
        """Qo'lda yozilgan zakaz qaysi lichkaniki: telefoni yoki kartadagi nomi bitta mijozga to'g'ri kelsa. Shubhali bo'lsa None."""
        lichka = {k: ch for k, ch in self.d["chatlar"].items() if ch.get("conn") and not ch.get("guruh") and not (ch.get("karta") or {}).get("faqat_zakaz")}
        tel, qatorlar = telefonlar(matn), {self.sodda(q.partition(":")[2] if re.match(r"\W*mijoz", q, re.I) else q) for q in matn.splitlines()} - {""}
        telefoni = {k for k, ch in lichka.items() if tel & telefonlar((ch.get("karta") or {}).get("telefon"))}
        nomi = {k for k, ch in lichka.items() if len(nom := self.sodda((ch.get("karta") or {}).get("nomi") or "")) > 3 and nom in qatorlar}
        topildi = telefoni & nomi if telefoni and nomi else telefoni or nomi  # telefon bittasiniki, nomi boshqasiniki: kimligi noma'lum
        return topildi.pop() if len(topildi) == 1 else None

    def yandex_ochiq(self):
        """Havolasi hali kelmagan zakazlar: xabar -> yozuv."""
        hozir, q = self.hozir(), {}
        for i, y in self.yandex_topilgan().items():
            if not y.get("havola") and hozir - max(datetime.fromisoformat(y["vaqt"]), datetime.fromisoformat(y["muddat"])) < YANDEX_ESKI \
                    and not (y.get("topsh") and y["topsh"] not in self.d["topshiriqlar"]):  # eslatmada "Bajarildi" bosilgan
                q[i] = y
        return q

    async def yandex_havola(self, m, bot):
        """Yandex bo'limiga tashlangan kuryer havolasi. True: xabar shu edi."""
        if not self.yandex_id or not m.is_topic_message or m.message_thread_id != self.yandex_id:
            return False
        x = HAVOLA.search(" ".join([m.text or m.caption or "", *(e.url for e in (getattr(m, "entities", None) or []) if getattr(e, "url", None))]))
        if not x:
            return False
        ochiq, javob = self.yandex_ochiq(), str(m.reply_to_message.message_id) if m.reply_to_message else ""
        if any(y.get("havola") == x[0] for y in self.yandex_topilgan().values()):
            return True  # shu havola yozilgan
        if javob in ochiq:
            await self.yandex_chiqdi(javob, x[0], bot)
        elif ochiq:
            # Boshqa mijozga begona manzil ketib qolmasin: qaysi zakazniki ekanini odam aytadi
            k = str(m.message_id)
            self.d["yandex_kutish"][k] = x[0]
            for eski in list(self.d["yandex_kutish"])[:-50]:
                del self.d["yandex_kutish"][eski]
            self.saqla()
            await bot.send_message(self.topshiriq_id, f"🚕 Bu kuryer havolasi qaysi zakazniki? Bossangiz, mijozga yuboraman\n{self.havola(k)}", reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton(y["nom"], callback_data=f"lyan:{k}:{i}")] for i, y in list(ochiq.items())[-12:]]
                + [[InlineKeyboardButton("Hech biriniki emas", callback_data=f"lyan:{k}:0")]]))
        return True

    async def yandex_tanla(self, u, c):
        q = u.callback_query
        _, k, i = q.data.split(":")
        if not self.buyuradimi(q.from_user.id):
            return await q.answer("Buni faqat sotuvchilar bosadi", show_alert=True)
        if k not in self.d["yandex_kutish"] or i != "0" and i not in self.yandex_ochiq():
            return await q.answer("Bu allaqachon belgilangan", show_alert=True)
        havola = self.d["yandex_kutish"].pop(k)
        self.saqla()
        await q.answer()
        nom = self.yandex_topilgan()[i]["nom"] if i != "0" else ""
        ketdi = i != "0" and await self.yandex_chiqdi(i, havola, c.bot)
        await q.edit_message_text(f"🚕 {nom}: " + ("havola mijozga yuborildi" if ketdi else "havola zakazga qo'yildi") if nom else "🚕 Havola hech qaysi zakazga qo'yilmadi")

    async def yandex_chiqdi(self, i, havola, bot, mijozda=False):
        """Kuryer yo'lda: zakazga havola tugmasi qo'yiladi, eslatma yopiladi, mijozga havola boradi. True: mijozga yetdi."""
        y = self.yandex_topilgan()[i]
        y["havola"] = havola
        topsh = self.d["topshiriqlar"].pop(y.get("topsh"), None)
        self.saqla()
        if i in self.d["tasdiq"]:
            try:
                await bot.edit_message_reply_markup(chat_id=self.guruh_id, message_id=int(i), reply_markup=self.tugma(i))
            except TelegramError as e:
                log.warning("Kuryer tugmasi qo'yilmadi: %s", e)
        if topsh:
            try:
                await bot.edit_message_text(f"{topsh['html']}\n✅ Havola keldi", chat_id=self.topshiriq_id, message_id=topsh["id"], parse_mode="HTML")
            except TelegramError as e:
                log.warning("Yandex eslatmasi yopilmadi: %s", e)
        ch = self.d["chatlar"].get(y.get("mijoz"))
        if mijozda or ch and any(havola in t["matn"] for t in ch["tarix"]):
            return True  # sotuvchi o'zi yuborgan
        if ch and await self.javob(ch, self.yandex_matni(ch, havola), bot, kuzatsin=False):
            return True
        await self.topshiriq_ber(bot, self.topshiriq_id, f"🚕 {y['nom']}: kuryer yo'lda, mijozning lichkasi menda topilmadi. Havolani unga yuboring\n{havola}", ch=ch)
        return False

    def yandex_matni(self, ch, havola):
        if self.ruschami(self.oxirgi_matn(ch) or ""):
            return f"🚕 Ваш заказ отправлен через Яндекс. Следить за курьером можно здесь:\n{havola}"
        return f"🚕 Zakazingiz Yandex orqali yo'lga chiqdi. Kuryerni shu yerdan kuzating:\n{havola}"

    async def yandex_lichkada(self, kalit, matn, bot):
        """Sotuvchi havolani mijozga o'zi yubordi: guruhdagi zakaz ham yopiladi."""
        x = HAVOLA.search(matn or "")
        bor = [i for i, y in self.yandex_ochiq().items() if y.get("mijoz") == kalit] if x and self.yandex_id else []
        if len(bor) == 1:
            await self.yandex_chiqdi(bor[0], x[0], bot, mijozda=True)

    async def yandex_tik(self, bot):
        if not self.yandex_id or not self.topshiriq_id or self.d.get("pauza"):
            return
        hozir, ochiq = self.hozir(), self.yandex_ochiq()
        if self.jadval and not self.ishdagilar():
            return
        otgan = {i: y for i, y in ochiq.items() if datetime.fromisoformat(y["muddat"]) <= hozir}
        if ISH_BOSHI <= (hozir.hour, hozir.minute) <= ISH_OXIRI:
            for i, y in otgan.items():
                if not y.get("topsh"):
                    y["topsh"] = "-"  # xato bo'lsa guruhga qayta-qayta tushmasin
                    x = await self.topshiriq_ber(bot, self.topshiriq_id, f"🚕 {y['nom']}: Yandex zakazi chiqdimi? Kuryer havolasini zakazga javob qilib tashlang\n🔗 {self.havola(i)}",
                                                 ch=self.d["chatlar"].get(y.get("mijoz")))
                    y["topsh"] = f"{self.topshiriq_id}:{x.message_id}"
                    self.saqla()
        kun = f"{hozir:%Y-%m-%d}"
        if hozir.hour == 18 and hozir.minute >= 15 and self.d.get("yandex_kun") != kun:
            self.d["yandex_kun"] = kun
            self.saqla()
            if otgan:
                await self.rahbar_yoz(bot, "🚕 Havolasi kelmagan Yandex zakazlar\n" + "\n".join(f'• <a href="{self.havola(i)}">{html.escape(y["nom"])}</a>' for i, y in otgan.items())
                                      + "\nKetgan bo'lsa, eslatmasida \"Bajarildi\"ni bosing")
