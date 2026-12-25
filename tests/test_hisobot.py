import json, os
from datetime import datetime, date, timedelta
from test_lichka import ADMIN, AsyncMock, N, s, yur  # noqa: F401
import hisobot as H

BUGUN = date(2026, 12, 25)


def kunlar(nom, *oldin, tur=H.SB, summa=1000):
    return [[(BUGUN - timedelta(days=x)).isoformat(), nom, tur, summa] for x in oldin]


def test_savdo_kun_va_oy():
    q = kunlar("A", 1, 1, 2, 30) + kunlar("D", 1, tur=H.DILLER, summa=5000) + kunlar("X", 1, tur=H.XARIDOR, summa=9000) + kunlar("A", 0, summa=7)
    sb, d, ikki, hamma = H.savdo(q, "2026-12-24").split("\n\n")[1:]
    assert "Kun: 2 000 (2 ta sotuv)\nOy: 3 000" in sb and "Kun: 5 000" in d and "Kun: 7 000" in ikki and "Oy: 8 000" in ikki and "Kun: 16 000" in hamma
    assert "1-31 dekabr" in H.savdo(q, "2026-12-31")  # yil boshida ham kechagi oy olinadi


def test_eslatma_oraliq():
    q = (kunlar("Ertaga", 6, 6, 13, 20) + kunlar("Bugun", 7, 14, 21) + kunlar("Kech", 10, 15, 20) + kunlar("Yoq", 60, 65, 70)
         + kunlar("Yangi", 5, 9) + kunlar("Xodim", 7, 14, 21, tur="Xodim") + kunlar("Nol", 7, 14, 21, summa=0))
    m = H.eslatma(q, {"Kech": 5000, "Bugun": 0}, BUGUN)
    e, b, k = m.split("\n\n")
    assert "Ertaga: har 7 kunda, oxirgi 19.12" in e and "ERTAGA OLISHI KERAK: 1" in e and "• Bugun" in b and "qarzi" not in b
    assert "Kech: 5 kun kechikdi" in k and "qarzi 5 000" in k and not any(x in m for x in ("Yoq", "Yangi", "Xodim", "Nol"))
    m = H.eslatma(kunlar("Kunlik", 0, 1, 2) + kunlar("Bir martalik mijoz", 6, 13, 20), {}, BUGUN)
    assert m == "🔁 Har kuni oladiganlar, ertaga ham kutamiz: Kunlik"
    dushanba = H.eslatma(kunlar("Yoq", 60, 65, 70), {}, BUGUN + timedelta(days=3))
    assert "1 OYDAN KO'P" in dushanba and "Yoq" in dushanba


def test_qarzdorlar_bolinadi():
    mij = [dict(nomi=n, tur=t, qarz=q) for n, t, q in (("A", H.SB, 5_000_000), ("B", H.SB, 2_000_000), ("Mayda", H.SB, 10), ("X", H.XARIDOR, 9_000_000), ("Ishchi", "Xodim", 9), ("Yopgan", H.SB, 0))]
    m = H.qarzdorlar(mij, kunlar("A", 3) + kunlar("B", 40) + kunlar("X", 1, tur=H.XARIDOR), BUGUN)
    bosh, faol, emas, xar = m.split("\n\n")
    assert "4 ta, jami 16 000 010" in bosh and "olib turganlar: 1 ta" in faol and "• A: 5 000 000" in faol
    assert "olmaganlar: 2 ta" in emas and "• B" in emas and "yana 1 ta" in emas and "• X" in xar and "Ishchi" not in m


def test_uzun_matn_qator_oxiridan_bolinadi():
    q = H.bolaklar("\n".join(f"{i} " + "x" * 50 for i in range(300)))
    assert len(q) > 3 and all(len(x) <= 4000 for x in q) and "\n".join(q).count("\n") == 299


def test_kuniga_bir_marta_va_faqat_yangi_malumot(s):
    async def f():
        s.l.topshiriq_id, vaqt = -8, datetime(2026, 12, 25, 10, 59)
        s.l.hozir = lambda: vaqt
        guruhga = lambda: [a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == -8]
        admin = lambda: [a for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN]
        def yoz(kun):
            for nom, y in (("sotuv.json", {"sotuvlar": kunlar("A", 1, 8, 15)}), ("qarz.json", {"mijozlar": [dict(nomi="A", tur=H.SB, qarz=5, avans=0, sotuv=0, tolov=0)]})):
                with open(os.path.join(s.papka, nom), "w") as fayl:
                    json.dump({"vaqt": kun + " 09:50", **y}, fayl)
        vaqt = datetime(2026, 12, 25, 11, 0); await s.l.hisobot_tashla(s.bot); assert not admin()  # ERP ulanmagan server
        yoz("25.12.2026"); vaqt = datetime(2026, 12, 25, 10, 59); await s.l.hisobot_tashla(s.bot); assert not guruhga()
        vaqt = datetime(2026, 12, 25, 11, 0); await s.l.hisobot_tashla(s.bot); await s.l.hisobot_tashla(s.bot)
        assert len(guruhga()) == 1 and "KECHAGI SAVDO, 24.12.2026" in guruhga()[0] and "QARZDORLAR" in guruhga()[0]
        vaqt = datetime(2026, 12, 26, 11, 0); await s.l.hisobot_tashla(s.bot); await s.l.hisobot_tashla(s.bot)
        assert len(guruhga()) == 1 and len(admin()) == 1  # eski ma'lumot guruhga chiqmaydi, rahbar bir marta ogohlantiriladi
        yoz("26.12.2026"); await s.l.hisobot_tashla(s.bot); assert len(guruhga()) == 2
        q = AsyncMock(); q.data, q.message, q.from_user = "lhis:qarz", N(chat=N(id=-8), message_id=5), N(id=77)
        await s.l.hisobot_toliq(N(callback_query=q), s.c); assert len(guruhga()) == 2  # begona odam
        q.from_user = N(id=ADMIN); await s.l.hisobot_toliq(N(callback_query=q), s.c); assert len(guruhga()) == 3 and guruhga()[2].startswith("💰")
        j = s.l.savdo_sorovi("2026-12-01", "2026-12-31", "a"); assert "3 ta sotuv, jami 3 000" in j and "har 7 kunda" in j
    yur(f)


def test_qisqa_hisobot():
    q = [x for i in range(9) for x in kunlar(f"M{i}", 10, 15, 20)]
    m = H.eslatma(q, {"M7": 5000}, BUGUN, qisqa=True)
    assert "9 ta\n• M7: 5 kun kechikdi, qarzi 5 000" in m and m.count("•") == 5 and "va yana 4 ta" in m
    m = H.qarzdorlar([dict(nomi=f"M{i}", tur=H.SB, qarz=i + 1) for i in range(9)], q, BUGUN, qisqa=True)
    assert m.count("•") == 3 and "• M8: 9" in m and "va yana 6 ta: 21" in m
    m = H.eslatma(kunlar("E", 6, 13, 20) + kunlar("B", 7, 14, 21) + kunlar("K", 0, 1, 2), {}, BUGUN, qisqa=True)
    assert m == "🔔 Ertaga olishi kerak: E\n📅 Bugun olishi kerak: B\n🔁 Har kuni oladiganlar: 1 ta"
    assert "🏬 Sotuv bo'limi: 1 000 | oy 2 000" in H.savdo(kunlar("A", 1, 2), "2026-12-24", qisqa=True)
