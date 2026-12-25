"""ERP nusxasidan (qarz.json, sotuv.json) kunlik hisobotlar: kechagi savdo, kim qachon olishi kerak, qarzdorlar.

sotuv.json: {"vaqt": "25.12.2026 09:50", "sotuvlar": [["2026-12-24", "Mijoz nomi", "Sotuv bo'limi", 4796500], ...]}, kamida oxirgi 90 kun.
"""
import asyncio
import json
import logging
import os
from datetime import date, datetime, timedelta
from statistics import median

log = logging.getLogger("lichka")
SB, DILLER, XARIDOR = "Sotuv bo'limi", "Diller", "Xaridor"
TURLAR = (SB, DILLER, XARIDOR)
SOAT = 11  # hisobot shu soatda chiqadi
OYNA = 90  # olish oralig'i shuncha kunlik xaridlardan hisoblanadi
KAM = 3  # kamida shuncha kun xarid qilgan mijozning oralig'i bor deb olinadi
YOQOLGAN = 30  # muddati shuncha kundan ko'p o'tganlar faqat dushanba kuni eslatiladi
KATTA = 1_000_000  # bundan kichik qarzlar jamlab yoziladi
OYLAR = "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()

son = lambda x: f"{round(x):,}".replace(",", " ")


def savdo(sotuvlar, kun):
    """Kecha va oy boshidan beri: sotuv bo'limi, dillerlar va hammasi."""
    oy = [x for x in sotuvlar if x[0][:7] == kun[:7] and x[0] <= kun]
    def qator(nom, turlar):
        o = [x for x in oy if x[2] in turlar]
        k = [x[3] for x in o if x[0] == kun]
        return f"{nom}\nKun: {son(sum(k))} ({len(k)} ta sotuv)\nOy: {son(sum(x[3] for x in o))}"
    y, m, d = map(int, kun.split("-"))
    return "\n\n".join((f"📊 KECHAGI SAVDO, {d:02}.{m:02}.{y}\nOy: 1-{d} {OYLAR[m - 1]}, so'mda", qator("🏬 Sotuv bo'limi", (SB,)), qator("🚚 Dillerlar", (DILLER,)),
                        qator("➕ Ikkalasi jami", (SB, DILLER)), qator("🏭 ERP'dagi hamma savdo (xaridorlar bilan)", {x[2] for x in oy})))


def oraliqlar(sotuvlar, bugun):
    """Har mijozning odatdagi olish oralig'i (kunlar medianasi) va keyingi xarid kuni. Bir kundagi bir nechta sotuv bitta xarid."""
    kunlar, tur = {}, {}
    for s, nom, t, summa in sotuvlar:
        s = date.fromisoformat(s)
        if summa > 0 and t in TURLAR and "bir martalik" not in nom.lower() and bugun - timedelta(days=OYNA) <= s <= bugun:
            kunlar.setdefault(nom, set()).add(s)
            tur[nom] = t
    q = []
    for nom, k in kunlar.items():
        k = sorted(k)
        if len(k) >= KAM:
            oraliq = max(1, round(median((b - a).days for a, b in zip(k, k[1:]))))
            q.append({"nomi": nom, "tur": tur[nom], "oraliq": oraliq, "oxirgi": k[-1], "keyingi": k[-1] + timedelta(days=oraliq)})
    return q


def eslatma(sotuvlar, qarzlar, bugun):
    q = oraliqlar(sotuvlar, bugun)
    qarz = lambda x: f", qarzi {son(qarzlar[x['nomi']])}" if qarzlar.get(x["nomi"]) else ""
    qator = lambda x: f"• {x['nomi']}: har {x['oraliq']} kunda, oxirgi {x['oxirgi']:%d.%m}{qarz(x)}"
    kech = lambda x: (bugun - x["keyingi"]).days
    def bolim(sarlavha, royxat, matn=qator):
        return [f"{sarlavha}: {len(royxat)} ta\n" + "\n".join(map(matn, royxat))] if royxat else []
    kechikkan = sorted((x for x in q if 0 < kech(x) <= YOQOLGAN), key=kech)
    yoqolgan = sorted((x for x in q if kech(x) > YOQOLGAN), key=kech)
    kechdi = lambda x: f"• {x['nomi']}: {kech(x)} kun kechikdi (har {x['oraliq']} kunda olardi, oxirgi {x['oxirgi']:%d.%m}){qarz(x)}"
    ertaga = [x for x in q if kech(x) == -1]
    har_kun = [x["nomi"] for x in ertaga if x["oraliq"] == 1]  # bugun ham olgan, har kunlik mijozlar bitta qatorda
    y = (bolim("🔔 ERTAGA OLISHI KERAK", [x for x in ertaga if x["oraliq"] > 1]) + ([f"🔁 Har kuni oladiganlar, ertaga ham kutamiz: {', '.join(har_kun)}"] if har_kun else []) + bolim("📅 BUGUN OLISHI KERAK", [x for x in q if kech(x) == 0])
         + bolim("⚠️ OLMAY QOLGANLAR, yozib ko'ring", kechikkan, kechdi) + (bolim("🕳 1 OYDAN KO'P OLMAYOTGANLAR", yoqolgan, kechdi) if bugun.weekday() == 0 else []))
    return "\n\n".join(y) or "🔔 Bugun va ertaga olishi kerak bo'lgan yoki kechikkan mijoz yo'q"


def qarzdorlar(mijozlar, sotuvlar, bugun):
    """Sotuv bo'limi qarzdorlari alohida, har biri shu oyda olgan va olmaganlarga bo'linadi."""
    faol = {x[1] for x in sotuvlar if x[0][:7] == f"{bugun:%Y-%m}" and x[3] > 0}
    hammasi = sorted((x for x in mijozlar if x["qarz"] > 0 and x["tur"] in TURLAR), key=lambda x: -x["qarz"])
    jami = lambda q: son(sum(x["qarz"] for x in q))
    q = [f"💰 QARZDORLAR: {len(hammasi)} ta, jami {jami(hammasi)} so'm"]
    for nom, turlar in (("🏬 SOTUV BO'LIMI", (SB,)), ("🛒 XARIDOR VA DILLERLAR", (XARIDOR, DILLER))):
        for holat, f in (("shu oyda olib turganlar", True), ("bu oyda olmaganlar", False)):
            y = [x for x in hammasi if x["tur"] in turlar and (x["nomi"] in faol) == f]
            if y:
                kichik = [x for x in y if x["qarz"] < KATTA]
                q.append(f"{nom}, {holat}: {len(y)} ta, {jami(y)}\n" + "\n".join([f"• {x['nomi']}: {son(x['qarz'])}" for x in y if x["qarz"] >= KATTA]
                         + ([f"va yana {len(kichik)} ta 1 mln dan kam qarz: {jami(kichik)}"] if kichik else [])))
    return "\n\n".join(q)


def bolaklar(matn, chegara=4000):
    """Telegram xabari 4096 belgidan oshmaydi: qator o'rtasidan emas, qator oxiridan bo'linadi."""
    q = [""]
    for x in matn.split("\n"):
        if len(q[-1]) + len(x) + 1 > chegara:
            q.append("")
        q[-1] += x[:chegara - 1] + "\n"
    return [x.strip() for x in q if x.strip()]


class Hisobot:
    """Lichka uchun qo'shimcha: ERP fayllarini o'qiydi va hisobotni har kuni 2+1 guruhiga tashlaydi."""

    def erp(self, nom):
        fayl = os.path.join(os.path.dirname(self.fayl), nom)
        if not os.path.exists(fayl):
            return None
        with open(fayl, encoding="utf-8") as f:
            return json.load(f)

    def hisobot_matni(self, tur):
        s, q = self.erp("sotuv.json"), self.erp("qarz.json")
        if not s or not q:
            return "ERP ma'lumoti hali yuklanmagan"
        olingan = datetime.strptime(s["vaqt"], "%d.%m.%Y %H:%M").date()
        if tur == "savdo":
            return savdo(s["sotuvlar"], (olingan - timedelta(days=1)).isoformat())
        if tur == "eslatma":
            return eslatma(s["sotuvlar"], {x["nomi"]: x["qarz"] for x in q["mijozlar"]}, olingan)
        return qarzdorlar(q["mijozlar"], s["sotuvlar"], olingan)

    def savdo_sorovi(self, dan, gacha, nom):
        """Guruhdagi savolga: davr va mijoz bo'yicha sotuv, turlar va eng katta mijozlar bilan."""
        s = self.erp("sotuv.json")
        if not s:
            return "ERP ma'lumoti hali yuklanmagan"
        sozlar = [self.sodda(w) for w in nom.split() if self.sodda(w)]
        q = [x for x in s["sotuvlar"] if dan <= x[0] <= gacha and all(w in self.sodda(x[1]) for w in sozlar)]
        turlar, mijoz = {}, {}
        for _, n, t, summa in q:
            turlar[t], mijoz[n] = turlar.get(t, 0) + summa, mijoz.get(n, 0) + summa
        matn = (f"ERP, {s['vaqt']} holatiga. Ma'lumot {min((x[0] for x in s['sotuvlar']), default='yoq')} dan boshlanadi\n{dan} dan {gacha} gacha: {len(q)} ta sotuv, jami {son(sum(turlar.values()))}\n"
                + "\n".join(f"{t}: {son(x)}" for t, x in turlar.items()) + "\n\nMijozlar:\n" + "\n".join(f"{n}: {son(x)}" for n, x in sorted(mijoz.items(), key=lambda x: -x[1])[:40]))
        if sozlar:
            olingan = datetime.strptime(s["vaqt"], "%d.%m.%Y %H:%M").date()
            matn += "\n\nSotuvlar:\n" + "\n".join(f"{x[0]} {x[1]}: {son(x[3])}" for x in q[-40:]) + "\n\nOlish oralig'i:\n" + "\n".join(
                f"{x['nomi']}: har {x['oraliq']} kunda, oxirgi {x['oxirgi']}, keyingi taxminan {x['keyingi']}" for x in oraliqlar(s["sotuvlar"], olingan) if x["nomi"] in mijoz)
        return matn

    async def hisobot_tashla(self, bot):
        """Soat 11 dan keyin, ERP bugun yangilangan bo'lsa, kuniga bir marta. Mac kech yoqilsa, hisobot ma'lumot kelishi bilan chiqadi."""
        hozir = self.hozir()
        kun, holat = f"{hozir:%d.%m.%Y}", self.d["hisobot"]
        if not self.topshiriq_id or hozir.hour < SOAT or holat.get("kun") == kun:
            return
        s, q = self.erp("sotuv.json"), self.erp("qarz.json")
        if not s and not q:
            return  # bu serverda ERP ulanmagan
        if not (s and q and s["vaqt"].startswith(kun) and q["vaqt"].startswith(kun)):
            if holat.get("ogoh") != kun:
                holat["ogoh"] = kun
                self.saqla()
                await bot.send_message(self.admin_id, "📊 Kunlik hisobot kutib turibdi: ERP bugun hali yangilanmadi. Mac va Chrome'ni ochib qo'ying")
            return
        matnlar = [y for tur in ("savdo", "eslatma", "qarz") for y in bolaklar(self.hisobot_matni(tur))]
        holat["kun"] = kun  # avval belgilanadi: yarmida xato bo'lsa, guruhga qayta-qayta tushmasin
        self.saqla()
        for x in matnlar:
            y = await bot.send_message(self.topshiriq_id, x)
            self.ichki_yoz(y.message_id, "bot", x)

    async def hisobot_kut(self, bot):
        while True:
            try:
                await self.hisobot_tashla(bot)
            except Exception:
                log.exception("Kunlik hisobot chiqmadi")
            await asyncio.sleep(120)
