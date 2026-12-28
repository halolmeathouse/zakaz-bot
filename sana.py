"""Zakazning chiqish sanasi (har xabarning birinchi, ajratilgan qatori) va o'sha kunning buyurtma raqami.

Raqamlar har chiqish kuni uchun 1 dan boshlanadi: self.d["raqamlar"] = {"30.12": {"zakaz kaliti": 1}}.
"""
import re
from datetime import timedelta

from telegram import MessageEntity

RANG = "🔴🟠🟡🟢🔵🟣🟤"  # Telegramda matn rangi yo'q: har hafta kunining o'z rangi bor
KUN = "dushanba seshanba chorshanba payshanba juma shanba yakshanba".split()
OY = "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr".split()
BOSH = "CHIQISH SANASI:"
SANA_YOZUVI = re.compile(rf"^\W*{BOSH}.*\n(\W*yangi buyurtma\W*\d*\s*\n)?", re.I)  # bot zakazidan ko'chirilgan matnda takrorlanmasin


def sanasi(matn, hozir):
    """Matndagi birinchi "30.12" ga to'g'ri keladigan kun, yili hozirga eng yaqini."""
    for a, b in re.findall(r"(?<![\d.])(\d{1,2})\.(\d\d)(?!\d)", matn or ""):
        kunlar = []
        for yil in (hozir.year - 1, hozir.year, hozir.year + 1):
            try:
                kunlar.append(hozir.replace(year=yil, month=int(b), day=int(a)))
            except ValueError:
                pass
        if kunlar:
            return min(kunlar, key=lambda k: abs(k - hozir))


def chiqish_qatori(kun, hozir):
    """"30.12, Yandex orqali" -> "🟡 CHIQISH SANASI: 30.12 (chorshanba), Yandex orqali"."""
    x = sanasi(kun, hozir)
    if not x:
        return f"📅 {BOSH} {kun}".rstrip()
    return f"{RANG[x.weekday()]} {BOSH} " + re.sub(r"(?<![\d.])\d{1,2}\.\d\d(?!\d)(\.\d{4})?", f"{x:%d.%m} ({KUN[x.weekday()]})", kun, count=1)


def bosh_qatorlar(kun, raqam, hozir, nomi="Yangi buyurtma"):
    return [chiqish_qatori(kun, hozir), f"📄 {nomi}" + (f" №{raqam}" if raqam else "")]


def ajrat(matn):
    """Birinchi qator qalin va rangli chiziqli blok bo'lib ko'rinadi. send_message va edit_message_text uchun qo'shimcha."""
    bosh = matn.partition("\n")[0]
    if BOSH not in bosh:
        return {}
    uzunlik = len(bosh.encode("utf-16-le")) // 2
    return {"entities": [MessageEntity(t, 0, uzunlik) for t in ("blockquote", "bold")]}


def matn_kuni(matn, hozir):
    """Menejer qo'lda yozgan zakaz qaysi kuni chiqadi. Kun yozilmagan bo'lsa doimiy mijoz qoidasi: 10:00 gacha shu kuni, keyin ertasiga."""
    q = [x.lower().replace("ʻ", "'").replace("’", "'") for x in matn.splitlines() if not re.search(r"buyurtma\s+(sana|berilgan)", x, re.I)]
    yaqin = lambda k: k and -2 < (k.date() - hozir.date()).days < 60 and k
    for soz in (r"chiq|jo'na|отправ", r"yetka|muddat|достав"):  # viloyatga chiqish kuni yetib borish kunidan oldin turadi
        for x in q:
            if re.search(soz, x) and (k := yaqin(sanasi(x, hozir))):
                return f"{k:%d.%m}"
    hammasi = "\n".join(q)
    for soz, n in ((r"\bindin", 2), (r"\bertaga|\bэртага|\bзавтра", 1), (r"\bbugun|\bбугун|\bсегодня", 0)):
        if re.search(soz, hammasi):
            return f"{hozir + timedelta(days=n):%d.%m}"
    if k := yaqin(sanasi(hammasi, hozir)):
        return f"{k:%d.%m}"
    if x := re.search(rf"\b(\d{{1,2}})\s*-?\s*({'|'.join(OY)})", hammasi):
        return f"{int(x[1]):02}.{OY.index(x[2]) + 1:02}"
    if x := re.search(r"\b(\d{1,2})\s*-?\s*(?:sana|kuni\b|chi\b|числ)", hammasi):
        for n in range(31):
            if (hozir + timedelta(days=n)).day == int(x[1]):
                return f"{hozir + timedelta(days=n):%d.%m}"
    for n in range(7):
        if re.search(rf"\b{KUN[(hozir + timedelta(days=n)).weekday()]}", hammasi):
            return f"{hozir + timedelta(days=n):%d.%m}"
    return f"{hozir + timedelta(days=hozir.hour >= 10 and 'yandex' not in hammasi):%d.%m}"


class Sana:
    def raqam_ol(self, kalit, kun):
        """Shu kunda bo'sh turgan eng kichik raqam. Kuni o'zgarmagan zakazning raqami ham o'zgarmaydi."""
        x = sanasi(kun, self.hozir())
        nom, kunlar = f"{x:%d.%m}" if x else "", self.d.setdefault("raqamlar", {})
        if nom and kalit in kunlar.get(nom, {}):
            return kunlar[nom][kalit]
        self.raqam_bosh(kalit)
        if not nom:
            return 0
        band = kunlar.setdefault(nom, {})
        band[kalit] = next(n for n in range(1, len(band) + 2) if n not in band.values())
        for k in list(kunlar)[:-40]:
            del kunlar[k]
        return band[kalit]

    def raqam_bosh(self, kalit):
        """Bekor bo'lgan zakazning raqami keyingisiga beriladi: oxirgi raqam o'sha kungi zakazlar soni bo'lib turadi."""
        for band in self.d.setdefault("raqamlar", {}).values():
            band.pop(kalit, None)

    @staticmethod
    def zakaz_kaliti(kalit, ch):
        return f"{kalit}|{ch['zakaz_vaqt']}"

    def raqamla(self, kalit, ch):
        ch["raqam"] = 0 if self.pauzada(ch) else self.raqam_ol(self.zakaz_kaliti(kalit, ch), ch["zakaz"]["yetkazish"])

    def faol(self, ch):
        """Zakaz hali yo'lda: chiqish kuni o'tmagan yoki oxirgi bir kunda berilgan."""
        hozir, x = self.hozir(), sanasi(ch["zakaz"]["yetkazish"], self.hozir())
        return bool(x and 0 <= (x.date() - hozir.date()).days < 14) or hozir - self.vaqt_oqi(ch["zakaz_vaqt"]) < timedelta(hours=24)

    def qolda_matni(self, t):
        """Qo'lda yozilgan zakaz so'zma-so'z turadi, tepasiga sanasi va raqami qo'yiladi."""
        return "\n".join([*bosh_qatorlar(t["sana"], t.get("raqam"), self.hozir()), "", t["qolda"]])[:4096] if t.get("sana") else t["qolda"]
