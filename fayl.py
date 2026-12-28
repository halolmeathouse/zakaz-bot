"""Mijoz yuborgan fayl AI o'qiydigan ko'rinishga keltiriladi: rasm va PDF o'zi, Word, Excel va matn fayli matni bilan, qolgani nomi bilan."""
import base64
import html
import io
import re
import zipfile

RASM_CHEKI = 5_000_000  # Claude bundan katta rasmni olmaydi
BELGI = ((b"%PDF", "application/pdf"), (b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"), (b"GIF8", "image/gif"))


def zip_matni(b):
    """docx va xlsx: ichidagi XML dan faqat matn."""
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        q = [x for x in z.infolist() if re.fullmatch(r"word/document\.xml|xl/sharedStrings\.xml|xl/worksheets/sheet\d+\.xml", x.filename) and x.file_size < 3_000_000][:5]
        return "\n".join(re.sub(r"<[^>]+>", " ", re.sub(r"</(w:p|row|si)>", "\n", z.read(x).decode("utf-8", "replace"))) for x in q)


def fayl_url(b, tur, nom=""):
    """Turi Telegram aytganidan emas, faylning o'zidan aniqlanadi: ilovalar PDF ni ko'pincha "octet-stream" deb yuboradi."""
    asl = next((t for boshi, t in BELGI if b.lstrip()[:8].startswith(boshi)), "image/webp" if b[:4] == b"RIFF" and b[8:12] == b"WEBP" else "")
    if not asl and not nom and tur.startswith("image/"):
        asl = tur
    if asl and (asl == "application/pdf" or len(b) <= RASM_CHEKI):
        return f"data:{asl};base64,{base64.b64encode(b).decode()}"
    matn = ""
    try:
        if b[:2] == b"PK":
            matn = zip_matni(b)
        elif b and not asl and b"\x00" not in b[:2000]:
            matn = re.sub(r"<(style|script)\b.*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S | re.I)
    except Exception:  # buzilgan arxiv: nomi baribir ko'rinadi
        pass
    matn = re.sub(r"\s*\n\s*", "\n", re.sub(r"[ \t\r]+", " ", html.unescape(matn))).strip()[:6000]
    y = f"Fayl nomi: {nom or 'nomsiz'}\n" + (f"Ichidagi matn:\n{matn}" if matn else "Ichini o'qib bo'lmadi, faqat nomi ma'lum")
    return "data:text/plain;base64," + base64.b64encode(y.encode()).decode()


def bloklar(rasmlar):
    """Claude uchun. Bir nechta fayl bo'lsa har birining raqami yoziladi: AI chekni raqami bilan qaytaradi."""
    q = []
    for i, x in enumerate(rasmlar, 1):
        tur, b64 = x.removeprefix("data:").split(";base64,", 1)
        if len(rasmlar) > 1 or tur == "text/plain":
            q.append({"type": "text", "text": f"{i}-fayl:"})
        if tur == "text/plain":
            q.append({"type": "text", "text": base64.b64decode(b64).decode()})
        else:
            q.append({"type": "document" if tur == "application/pdf" else "image", "source": {"type": "base64", "media_type": tur, "data": b64}})
    return q
