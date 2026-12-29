"""Sotuv rahbari vazifasi: sotuvchilarning kelish-ketish vaqti (video xabardan), kunlik jadval, reja va hisobot so'rash, topshiriqni egasiga berish.

Yoqish: ISH_JADVALI="telegram_id:dam_kuni,..." (dam kuni 0 dushanba ... 6 yakshanba). Bo'sh bo'lsa, bu qism ishlamaydi.
Ertalabki zakaz tekshiruvi: TEKSHIRUVCHI="har_kungi_id,kun:id" (masalan shanba kuni boshqa odam: "111,5:222").
"""
import asyncio
import html
import logging
import os
import re
import shutil
import textwrap
from datetime import datetime, timedelta

from video import Video

log = logging.getLogger("lichka")
KEL, KET = "09:00", "18:00"
KECH_CHEGARA = 5  # shuncha daqiqagacha kechikish hisoblanmaydi
OYLAR = "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()
HAFTA = "dushanba seshanba chorshanba payshanba juma shanba yakshanba".split()
KUNLAR = "Du Se Cho Pa Ju Sha Yak".split()
SAVOLLAR = (  # tushlikdan keyingi yengil savol, kuniga bittadan
    "Bugun eng qiziq mijoz kim bo'ldi?", "Bitta ertakdagi sehrli tayoq bo'lsa, savdoda nimani o'zgartirardingiz?", "Kimga donar sotish qiyinroq: vegetarianga yoki qaynonaga? 😄",
    "Bugungi eng yaxshi gapingiz nima bo'ldi, mijoz \"ha\" degan?", "Ertaga bitta yangi mijoz kelsa, u kim bo'lishini xohlardingiz?", "Mijoz \"qimmat\" desa, eng zo'r javobingiz qanday?",
    "Bugunni 10 ballik tizimda baholang, nega shuncha?", "Raqobatchi bizdan nimani o'rgansa bo'ladi?", "Meat House'ni bitta so'z bilan ayting", "Bu hafta nimadan faxrlandingiz?",
    "Bugun kim kimga choy damladi? ☕",
)
NAZORAT = """

HOZIRGI ISH: buyruq yo'q, siz o'zingiz sotuv rahbari o'rnida sotuvchilarga bitta xabar yozasiz. Pastdagi ma'lumotdan bugun eng muhim 1-3 narsani tanlang: uzoq turgan ochiq topshiriq,
rejadagi ish qanday ketyapti, muddati o'tgan mijozga yozildimi, yangi mijozlar bilan ish. Kim javobgar bo'lsa, unga aniq bitta savol yoki topshiriq bering, ismi o'rniga faqat <<id>> yozing (masalan <<123>>, ismni qo'shmang: u o'zi chiqadi).
Faqat bugun ishdagilarga yozing. Bugun javob berilgan narsani qayta so'ramang. Do'stona, hurmat bilan, 500 belgigacha, oddiy matn. Kechikish uchun uyaltirmang. Mijozning qarz summasini yozmang."""


def daqiqa(vaqt):
    s, d = map(int, vaqt.split(":"))
    return s * 60 + d


def davomiylik(d):
    return " ".join(x for x in (f"{d // 60} soat" if d >= 60 else "", f"{d % 60} daqiqa" if d % 60 else "") if x) or "0 daqiqa"


class Rahbar(Video):
    """Lichka uchun qo'shimcha. self.d["davomat"]: kun -> {id: {keldi, ketdi}}, self.d["rejalar"]: oxirgi reja va hisobotlar."""

    def rahbar_sozla(self):
        self.jadval = {k.strip(): int(v) for k, _, v in (x.partition(":") for x in os.environ.get("ISH_JADVALI", "").split(",") if ":" in x)}
        self.jadval = {k: v for k, v in self.jadval.items() if k in self.sotuvchilar}
        self.tekshiruvchi = {int(k) if b else None: v.strip() for k, b, v in
                             (x.partition(":") if ":" in x else ("", "", x) for x in os.environ.get("TEKSHIRUVCHI", "").split(",") if x.strip())}
        self.nusxa_id = int(os.environ.get("NUSXA_ID") or 0)  # muammoli vaziyat nusxasi boradigan akkaunt
        self.d.setdefault("davomat", {})
        self.d.setdefault("rejalar", [])
        self.d.setdefault("dam_kunlari", {})
        self.d.setdefault("rahbar", {})
        if self.jadval and not shutil.which("ffmpeg"):
            log.warning("ffmpeg yo'q: kelish videosining faqat bitta kadri ko'riladi")

    def ishdagilar(self, kun=None):
        kun = kun or self.hozir()
        dam = self.d["dam_kunlari"].get(f"{kun:%Y-%m-%d}", [])
        return [] if "hamma" in dam else [k for k, v in self.jadval.items() if v != kun.weekday() and k not in dam]

    def belgi(self, uid):
        return f'<a href="tg://user?id={uid}">{html.escape(self.sotuvchilar[uid])}</a>'

    def ochiqlari(self, uid):
        return [x for k, x in self.d["topshiriqlar"].items() if k.startswith(f"{self.topshiriq_id}:") and uid in (x.get("kimga"), x.get("masul"))]

    def javobgar(self, ch=None):
        """Mijozning o'z sotuvchisi (ovozi biriktirilgan odam). U dam olayotgan yoki mijoz biriktirilmagan bo'lsa, ishdagi ochiq topshirig'i kami."""
        kun = self.hozir()
        if f"{kun:%H:%M}" >= KET:  # ish tugagan: bu ishni ertaga ishlaydigan odam bajaradi
            kun += timedelta(days=1)
        bor = self.ishdagilar(kun) or list(self.jadval)
        if not bor:
            return ""
        ism = self.sodda(((ch or {}).get("karta") or {}).get("ovoz") or self.d.get("ovozlar", {}).get(str((ch or {}).get("chat_id")), ""))
        oziniki = next((k for k in bor if ism and ism in self.sodda(self.sotuvchilar[k])), None)
        return oziniki or min(bor, key=lambda k: len(self.ochiqlari(k)))

    async def rahbar_yoz(self, bot, matn, **k):
        y = await bot.send_message(self.topshiriq_id, matn[:4000], parse_mode="HTML", **k)
        self.ichki_yoz(y.message_id, "bot", html.unescape(re.sub(r"<[^>]+>", "", matn)))
        return y

    async def nusxa(self, bot, matn):
        """Muammoli vaziyat Meat House akkauntiga ham boradi: sotuvchilar o'sha akkauntda ishlaydi."""
        if self.nusxa_id:
            try:
                await bot.send_message(self.nusxa_id, matn[:4000], disable_notification=True)
            except Exception:
                log.exception("Nusxa ketmadi. U akkaunt botga /start bosganmi?")

    # ---- kelish va ketish ----
    async def davomat_video(self, m, c):
        """Sotuvchining yumaloq videosi: kunning birinchisi kelgani, 16:00 dan keyingisi ketgani. Boshqa videolar odatdagi yo'lda qoladi."""
        if not self.jadval or not m.video_note or m.chat.id != self.topshiriq_id:
            return False
        bot = c.bot
        uid = str(m.from_user.id) if m.from_user else ""
        if m.from_user and self.umumiymi(m.from_user.id) and not getattr(m, "forward_origin", None) and (self.hozir().hour < 11 or self.hozir().hour >= 17):
            self.ichki_yoz(m.message_id, "Meat House akkaunti", "[video xabar]", m.from_user.id)
            await self.rahbar_yoz(bot, "🎥 Bu video Meat House akkauntidan keldi, kimniki ekani bilinmaydi. Kelish va ketish videosini o'z akkauntingizdan tashlang")
            return True
        if uid not in self.jadval or getattr(m, "forward_origin", None):
            return False
        hozir = self.hozir()
        x = self.d["davomat"].setdefault(f"{hozir:%Y-%m-%d}", {}).setdefault(uid, {})
        vaqt = f"{hozir:%H:%M}"
        if hozir.hour >= 16:
            yangi, x["ketdi"] = "ketdi" not in x, vaqt
            if not yangi:
                self.saqla()
                return True
            q = [f"👋 {self.belgi(uid)}, ketdingiz: {vaqt}"]
            if x.get("keldi"):
                q[0] += f". Bugun {davomiylik(self.ish_daqiqa(x))} ishladingiz, tushliksiz"
            matn = await self.ovoz(m, c) or ""
            matn = matn.partition(") ")[2].strip() if matn.startswith("(") else ""  # "(videodagi xabar) ..."; qolgani: ovozi yo'q
            if len(matn) > 40:  # hisobotni videoning o'zida aytgan
                self.reja_saqla(m, "kun hisoboti", matn)
                q.append("📝 Hisobotingizni yozib oldim, rahmat. Yaxshi dam oling")
            else:
                q.append("📝 Bugun nima qildingiz? Zakaz, yangi mijoz, undirilgan pul. Shu xabarga yozib yoki ovozda javob bering")
        elif "keldi" not in x:
            vaqt, kam = await self.kelish_tekshir(m, x)
            if "keldi" in x:  # tekshirilayotganda ikkinchi videosi yozib bo'lingan
                return True
            if kam:
                x.setdefault("urinish", f"{hozir:%H:%M}")
                self.ichki_yoz(m.message_id, m.from_user.first_name, "[video: ishga keldi, lekin to'liq emas]", m.from_user.id)
                await self.rahbar_yoz(bot, f"🎥 {self.belgi(uid)}, vaqtingiz hali yozilmadi: {html.escape(', '.join(kam))}. Videoni qayta tashlang. {self.video_namuna()}")
                return True
            x["keldi"] = vaqt
            kech = daqiqa(vaqt) - daqiqa(KEL)
            q = [f"✅ {self.belgi(uid)}, keldingiz: {vaqt}" + (f" ({davomiylik(kech)} kech)" if kech > KECH_CHEGARA else "")]
            ochiq = self.ochiqlari(uid)
            if ochiq:
                q.append(f"📌 Ochiq topshiriqlaringiz: {len(ochiq)} ta\n" + "\n".join(f"• {html.escape(self.qisqa_ish(t))}" for t in ochiq[-3:]) + (f"\n…yana {len(ochiq) - 3} ta: /topshiriqlar" if len(ochiq) > 3 else ""))
            q.append("🎯 Bugungi rejangiz qanday? Shu xabarga javob bering")
        else:
            return False
        self.ichki_yoz(m.message_id, m.from_user.first_name, "[video: ishga keldi yoki ketdi]", m.from_user.id)
        await self.rahbar_yoz(bot, "\n".join(q))
        return True

    def video_namuna(self):
        hozir = self.hozir()
        return f"Ofis ko'rinib tursin va ayting: \"Bugun {hozir.day}-{OYLAR[hozir.month - 1]}, {HAFTA[hozir.weekday()]}, soat {hozir:%H:%M} da keldim\""

    @staticmethod
    def qisqa_ish(t):
        return textwrap.shorten(t["ish"], 60, placeholder="…")

    @staticmethod
    def ish_daqiqa(x):
        """Ishda o'tgan vaqt, 1 soat tushlik chiqarilgan."""
        d = daqiqa(x["ketdi"]) - daqiqa(x["keldi"])
        return max(0, d - 60 if d > 300 else d)

    def davomat_kuni(self, kun):
        yozuv, q = self.d["davomat"].get(f"{kun:%Y-%m-%d}", {}), []
        for uid in self.jadval:
            x, ishda = yozuv.get(uid, {}), uid in self.ishdagilar(kun)
            if not x:
                q.append(f"{self.sotuvchilar[uid]}: " + ("video yo'q" if ishda else "dam"))
                continue
            if not x.get("keldi") and x.get("urinish"):
                q.append(f"{self.sotuvchilar[uid]}: videosi to'liq emas ({x['urinish']})" + (f", ketdi {x['ketdi']}" if x.get("ketdi") else ""))
                continue
            kech = daqiqa(x["keldi"]) - daqiqa(KEL) if x.get("keldi") else 0
            ortiq = daqiqa(x["ketdi"]) - daqiqa(KET) if x.get("ketdi") else 0
            q.append(f"{self.sotuvchilar[uid]}: {x.get('keldi', '?')} - {x.get('ketdi', '?')}" + (f", {davomiylik(self.ish_daqiqa(x))}" if x.get("keldi") and x.get("ketdi") else "")
                     + (f", {davomiylik(kech)} kech keldi" if kech > KECH_CHEGARA else "")
                     + (f", {davomiylik(ortiq)} ko'p ishladi" if ortiq > 15 else f", {davomiylik(-ortiq)} erta ketdi" if ortiq < -KECH_CHEGARA else ""))
        return "\n".join(q)

    def davomat_davri(self, dan, kunlar):
        """Bir necha kunlik jadval va har kishining jami soati, kechikishi."""
        q, jami = [], {}
        for i in range(kunlar):
            kun = dan + timedelta(days=i)
            yozuv = self.d["davomat"].get(f"{kun:%Y-%m-%d}")
            if yozuv:
                q.append(f"{KUNLAR[kun.weekday()]} {kun:%d.%m}\n{self.davomat_kuni(kun)}")
            for uid, x in (yozuv or {}).items():
                j = jami.setdefault(uid, [0, 0, 0])
                j[0] += bool(x.get("keldi"))
                j[1] += self.ish_daqiqa(x) if x.get("keldi") and x.get("ketdi") else 0
                kech = daqiqa(x["keldi"]) - daqiqa(KEL) if x.get("keldi") else 0
                j[2] += kech if kech > KECH_CHEGARA else 0
        q += ["Jami\n" + "\n".join(f"{self.sotuvchilar.get(u, u)}: {k} kun, {davomiylik(d)}, kechikishi {davomiylik(c)}" for u, (k, d, c) in jami.items())] if jami else []
        return "\n\n".join(q) or "Yozuv yo'q"

    # ---- kun tartibi ----
    async def rahbar_tik(self, bot):
        """Har ish vaqtining o'z oynasi bor: bot kech yoqilsa, o'tib ketgan xabar kechqurun chiqmaydi. Har biri kuniga bir marta."""
        if not self.jadval or not self.topshiriq_id:
            return
        hozir, kun = self.hozir(), f"{self.hozir():%Y-%m-%d}"
        if self.d["rahbar"].get("kun") != kun:
            self.d["rahbar"] = {**self.d["rahbar"], "kun": kun, "bor": []}
        ishda, bor, soat = self.ishdagilar(), self.d["rahbar"]["bor"], f"{hozir:%H:%M}"
        for n in (7, 8, 9):
            if f"tekshiruv{n}" not in bor and f"{n:02}:00" <= soat < f"{n:02}:50":
                bor.append(f"tekshiruv{n}")
                self.saqla()
                await self.zakaz_tekshiruvi(bot, n)
        if not ishda:
            return
        yozuv = self.d["davomat"].get(kun, {})
        for nom, dan, gacha, ish in (("tanishuv", "08:45", "13:00", self.tanishuv),
                                     ("keldi", "09:20", "10:00", self.kelmadi), ("keldi2", "10:00", "11:00", self.kelmadi), ("keldi3", "11:00", "12:00", self.kelmadi), ("keldi4", "12:00", "13:00", self.kelmadi),
                                     ("reja", "09:40", "12:00", self.hafta_boshi), ("tushlik", "14:05", "14:45", self.tushlik), ("nazorat", "15:30", "16:45", self.nazorat),
                                     ("ketdi", "18:05", "18:30", self.ketmadi), ("ketdi2", "18:30", "19:00", self.ketmadi), ("ketdi3", "19:00", "20:00", self.ketmadi), ("ketdi4", "20:00", "20:30", self.ketmadi),
                                     ("jadval", "20:30", "23:00", self.jadval_tashla)):
            if nom not in bor and dan <= soat < gacha:
                bor.append(nom)  # avval belgilanadi: xato bo'lsa guruhga qayta-qayta tushmasin
                self.saqla()
                await ish(bot, ishda, yozuv)

    async def tanishuv(self, bot, ishda, yozuv):
        """Yangi tartib birinchi kuni bir marta tushuntiriladi."""
        if self.d["rahbar"].get("tanishuv"):
            return
        self.d["rahbar"]["tanishuv"] = True
        self.saqla()
        dam = ", ".join(f"{self.sotuvchilar[u]} {'dushanba seshanba chorshanba payshanba juma shanba yakshanba'.split()[k]} kuni" for u, k in self.jadval.items())
        await self.rahbar_yoz(bot, html.escape(
            f"Assalomu alaykum! Lochin akaning topshirig'i bilan bugundan sotuv bo'limining kundalik nazoratini men olib boraman.\n\n⏰ Ish {KEL} dan {KET} gacha, tushlik 13:00 dan 14:00 gacha\n🛌 Dam olish: {dam}\n"
            "🎥 Ishga kelganda ham, ketayotganda ham shu yerga video xabar tashlang, vaqtini yozib boraman\n🎯 Ertalab reja, kechqurun qisqa hisobot so'rayman\n📌 Har topshiriqqa javobgarini belgilayman. Bajarsangiz, tugmani bosing\n\n"
            "Kech qolsangiz yoki dam kerak bo'lsa, Lochin akaga ayting.\n🤖 Donarbek"))

    async def zakaz_tekshiruvi(self, bot, soat):
        """Ertalab 7, 8 va 9 da bitta odam zakazlar bo'limini boshidan oxirigacha tekshirishi so'raladi."""
        hozir = self.hozir()
        dam = self.d["dam_kunlari"].get(f"{hozir:%Y-%m-%d}", [])
        uid = self.tekshiruvchi.get(hozir.weekday(), self.tekshiruvchi.get(None))
        if uid in dam:  # Lochin aka shu kunga dam bergan bo'lsa, ishdagi hamkasbi
            uid = next(iter(self.ishdagilar()), None)
        if uid not in self.sotuvchilar or "hamma" in dam:
            return
        bosh = {7: "ertalabki tekshiruv", 8: "zakazlarni tekshirdingizmi?", 9: "oxirgi eslatma"}[soat]
        q = [f"🔎 {self.belgi(uid)}, {bosh}\n\"Yangi buyurtmalar\"dagi hamma zakazni qayta ko'rib chiqing. Xatosi bo'lsa to'g'rilab, har birini tasdiqlang"]
        bugun = f"{hozir:%d.%m}"
        if soni := len(self.d.get("raqamlar", {}).get(bugun, {})):
            q.append(f"📦 Bugun chiqadigan: {soni} ta")
        noaniq = [ch for ch in self.d["chatlar"].values() if ch.get("zakaz") and ch.get("guruh_msg") and self.chati(ch["guruh_msg"]) == self.guruh_id
                  and bugun in (ch["zakaz"].get("yetkazish") or "") and (ch.get("zakaz_muammosi") or ch["zakaz"].get("noaniq"))]
        if noaniq:
            q.append("⚠️ Aniq emas: " + ", ".join(f'<a href="{self.havola(ch["guruh_msg"])}">{html.escape((ch.get("karta") or {}).get("nomi") or ch["ism"])}</a>' for ch in noaniq[:10]))
        await self.rahbar_yoz(bot, "\n".join(q))

    async def kelmadi(self, bot, ishda, yozuv):
        yoq = [u for u in ishda if not yozuv.get(u, {}).get("keldi")]
        if yoq:
            await self.rahbar_yoz(bot, f"⏰ {', '.join(map(self.belgi, yoq))}, kelish videongiz yo'q. Ishga kelgan bo'lsangiz, hozir tashlang. {self.video_namuna()}" + self.jarima_gapi("11:00"))

    async def hafta_boshi(self, bot, ishda, yozuv):
        hozir = self.hozir()
        oy, hafta = f"{hozir:%Y-%m}", f"{hozir:%G-%V}"
        if hozir.weekday() == 0 and self.d["rahbar"].get("hafta") != hafta:
            self.d["rahbar"]["hafta"] = hafta
            self.saqla()
            await self.rahbar_yoz(bot, "📅 O'tgan hafta davomati\n\n" + html.escape(self.davomat_davri(hozir - timedelta(days=7), 7))
                                  + f"\n\n🎯 {', '.join(map(self.belgi, ishda))}, shu haftaga rejangiz qanday? Nechta yangi mijoz, qancha savdo, kimdan pul undirasiz?")
        if self.d["rahbar"].get("oy") != oy:
            self.d["rahbar"]["oy"] = oy
            self.saqla()
            if hozir.day <= 5:
                await self.rahbar_yoz(bot, f"🗓 Yangi oy. {', '.join(map(self.belgi, ishda))}, shu oyga rejangizni yozing: savdo, yangi mijozlar, qarz undirish")

    async def tushlik(self, bot, ishda, yozuv):
        bor = [u for u in ishda if yozuv.get(u, {}).get("keldi")]
        if bor:
            await self.rahbar_yoz(bot, f"🍽 {', '.join(map(self.belgi, bor))}, tushlik qanday o'tdi, ishga qaytdingizmi?\n💬 {SAVOLLAR[self.hozir().toordinal() % len(SAVOLLAR)]}")

    async def ketmadi(self, bot, ishda, yozuv):
        yoq = [u for u in ishda if not yozuv.get(u, {}).get("ketdi")]  # ertalab video tashlamagandan ham so'raladi
        if yoq:
            await self.rahbar_yoz(bot, f"🕕 {', '.join(map(self.belgi, yoq))}, ishdan ketayotganda video xabar tashlang va bugun nima qilganingizni ayting" + self.jarima_gapi("19:00"))

    def jarima_gapi(self, dan):
        return "\n⚠️ Video bo'lmasa, jarima yoziladi" if f"{self.hozir():%H:%M}" >= dan else ""

    def davomat_jadvali(self, kunlar=7):
        """Har sotuvchining oxirgi kunlari ustunli jadvalda: kelgan, ketgan vaqti, ishlagan soati, kechikkan daqiqasi."""
        hozir, bosh, q = self.hozir(), min(self.d["davomat"], default=""), []
        for uid in self.jadval:
            qator, videosiz = [f"{'Kun':<10}{'Keldi':<6}{'Ketdi':<6}{'Soat':<5}Kech"], 0
            for i in range(kunlar - 1, -1, -1):
                kun = hozir - timedelta(days=i)
                x, ishda = self.d["davomat"].get(f"{kun:%Y-%m-%d}", {}).get(uid, {}), uid in self.ishdagilar(kun)
                if f"{kun:%Y-%m-%d}" < bosh:
                    continue
                nom = f"{KUNLAR[kun.weekday()]} {kun:%d.%m}"
                if not x and not ishda:
                    qator.append(f"{nom:<10}dam")
                    continue
                keldi, ketdi = x.get("keldi"), x.get("ketdi")
                videosiz += (not keldi) + (not ketdi)
                d = self.ish_daqiqa(x) if keldi and ketdi else None
                kech = daqiqa(keldi) - daqiqa(KEL) if keldi else 0
                qator.append(f"{nom:<10}{keldi or ('chala' if x.get('urinish') else '—'):<6}{ketdi or '—':<6}{'' if d is None else f'{d // 60}:{d % 60:02}':<5}{kech if kech > KECH_CHEGARA else ''}".rstrip())
            q.append(f"<b>{html.escape(self.sotuvchilar[uid])}</b>, tashlanmagan video: {videosiz} ta\n<pre>" + html.escape("\n".join(qator)) + "</pre>")
        return "\n".join(q)

    async def jadval_tashla(self, bot, ishda, yozuv):
        hozir = self.hozir()
        ochiq = {u: len(self.ochiqlari(u)) for u in self.jadval}
        await self.rahbar_yoz(bot, f"📋 Keldi-ketdi jadvali, {hozir:%d.%m}\n\n{self.davomat_jadvali()}\n📌 Ochiq topshiriqlar: "
                              + ", ".join(f"{html.escape(self.sotuvchilar[u])} {n} ta" for u, n in ochiq.items()))

    async def nazorat(self, bot, ishda, yozuv):
        """Kuniga bitta AI chaqiruvi: rahbar nomidan aniq savol yoki topshiriq."""
        if not self.claude or not any(x.get("keldi") for x in yozuv.values()):
            return
        hozir = self.hozir()
        malumot = "\n\n".join((
            f"Hozir: {KUNLAR[hozir.weekday()]} {hozir:%Y-%m-%d %H:%M}", "Bugun ishda: " + ", ".join(f"<<{u}>> {self.sotuvchilar[u]}" for u in ishda),
            "Ochiq topshiriqlar:\n" + ("\n".join(f"<<{u}>> {t['vaqt'][5:16]}: {self.qisqa_ish(t)}" for u in ishda for t in self.ochiqlari(u)[-8:]) or "yo'q"),
            "Reja va hisobotlar:\n" + self.rejalar_matni(), "Kim qachon olishi kerak (ERP):\n" + re.sub(r", qarzi [\d ]+", "", self.hisobot_matni("eslatma", qisqa=True)),
            "Guruhdagi oxirgi gaplar:\n" + "\n".join(f"{x['vaqt'][5:16]} {x['kim']}: {x['matn'][:300]}" for x in self.d["ichki_tarix"][-30:])))
        r = await self.claude.beta.messages.create(
            model=self.model, max_tokens=4000, betas=["server-side-fallback-2026-07-01"], fallbacks="default", system=self.RAHBAR_QOIDA + NAZORAT,
            output_config={"effort": "medium"}, messages=[{"role": "user", "content": self.kartasiz(malumot)}])
        matn = "".join(b.text for b in r.content if b.type == "text").strip()
        if r.stop_reason == "end_turn" and matn not in ("", "-"):
            matn = re.sub(r"&lt;&lt;(\d+)&gt;&gt;", lambda x: self.belgi(x[1]) if x[1] in self.sotuvchilar else "", html.escape(matn[:1500]))
            await self.rahbar_yoz(bot, "💼 " + matn)

    def reja_saqla(self, m, tur, matn, uid=""):
        self.d["rejalar"] = (self.d["rejalar"] + [{"vaqt": self.hozir().isoformat(), "uid": int(uid or m.from_user.id), "kim": self.sotuvchilar.get(uid) or m.from_user.first_name, "tur": tur, "matn": matn[:1000]}])[-200:]
        self.saqla()

    def rejalar_matni(self):
        return "\n".join(f"{x['vaqt'][5:16]} {x['kim']}, {x['tur']}: {x['matn'][:400]}" for x in self.d["rejalar"][-14:]) or "yo'q"

    def rahbar_holati(self):
        """2+1 dagi buyruqlarga: bugun kim ishda va kim nima rejalagan."""
        if not self.jadval:
            return ""
        return f"\n\nBugungi davomat:\n{self.davomat_kuni(self.hozir())}\n\nReja va hisobotlar:\n{self.rejalar_matni()}"

    def rahbar_asbobi(self, nom, x, m):
        """Yordamchi asboblari: davomat, reja_yoz, dam_kuni, davomat_tuzat. Vaqt va dam kunini faqat rahbar o'zgartiradi."""
        try:
            kun = datetime.strptime(x.get("kun") or x.get("dan") or f"{self.hozir():%Y-%m-%d}", "%Y-%m-%d")
        except ValueError:
            return "Sana 2026-12-27 ko'rinishida bo'lsin"
        if nom == "davomat":
            return self.davomat_davri(kun, min(max(x["kunlar"], 1), 31))
        if nom == "reja_yoz":
            if x["tur"] not in ("kunlik reja", "haftalik reja", "oylik reja", "kun hisoboti"):
                return "tur noto'g'ri"
            self.reja_saqla(m, x["tur"], x["matn"], x.get("kim", "") if self.umumiymi(m.from_user.id) else "")
            return "Yozib qo'yildi"
        if m.from_user.id != self.admin_id:
            return "Buni faqat Lochin aka o'zgartiradi"
        if x["odam"] not in (*self.jadval, "hamma"):
            return "Bunday sotuvchi id yo'q"
        if nom == "dam_kuni":
            q = self.d["dam_kunlari"].setdefault(f"{kun:%Y-%m-%d}", [])
            if x["dam"] and x["odam"] not in q:
                q.append(x["odam"])
            if not x["dam"]:
                self.d["dam_kunlari"][f"{kun:%Y-%m-%d}"] = [] if x["odam"] == "hamma" else [y for y in q if y != x["odam"]]
            self.saqla()
            return "Bajarildi"
        yangi = {k: x[k] for k in ("keldi", "ketdi") if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x.get(k, ""))}
        if not yangi or x["odam"] == "hamma":
            return "Vaqt 09:05 ko'rinishida, bitta odam uchun bo'lsin"
        self.d["davomat"].setdefault(f"{kun:%Y-%m-%d}", {}).setdefault(x["odam"], {}).update(yangi)
        self.saqla()
        return "Tuzatildi: " + self.davomat_kuni(kun)

    async def rahbar_kut(self, bot):
        while True:
            try:
                await self.rahbar_tik(bot)
            except Exception:
                log.exception("Rahbar xabari chiqmadi")
            try:
                await self.yandex_tik(bot)
            except Exception:
                log.exception("Yandex nazorati ishlamadi")
            await asyncio.sleep(60)
