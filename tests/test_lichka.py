from telegram.error import BadRequest
import asyncio, json, os, sys
from datetime import timedelta
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import pytest
from telegram import Bot, Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import lichka as L

GURUH, ADMIN, EGA, MIJOZ = -100500, 1, 77, 900
KALIT = f"{EGA}:{MIJOZ}"


def z(**k):
    return {**dict(mijoz="", telefon="", manzil="", yetkazish="", tolov="", izoh="",
                   mahsulotlar=[{"nomi": "Donar 70/30% go'sht", "miqdor": "20 kg"}]), **k}


class AI:
    def __init__(self):
        self.navbat, self.sorov = [], []
        self.chat = N(completions=N(create=self.create))
        self.audio = N(transcriptions=N(create=AsyncMock(return_value=N(text="yigirma kilo donar"))))

    async def create(self, **k):
        self.sorov.append(k)
        x = self.navbat.pop(0)
        if isinstance(x, Exception):
            raise x
        return N(choices=[N(message=N(content=json.dumps(x)))])


@pytest.fixture
def s(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "KUTISH", 0.03); monkeypatch.setattr(L, "ICHKI_KUTISH", 0)
    monkeypatch.setattr(L, "YANGI_ROLLAR", ["menejer", "xotam"])  # eski, ikki tasdiqli tartib ham sinalsin
    monkeypatch.setattr(L, "KECHIK_SOAT", (0, 0))
    ai = AI()
    l = L.Lichka(GURUH, ADMIN, "narxlar", "m", "k", str(tmp_path), ai=ai)
    l.d["egalar"] = [EGA]
    bot = AsyncMock()
    ids = iter(range(10, 99))
    bot.send_message.side_effect = lambda *a, **k: N(message_id=next(ids))
    bot.get_chat_member.return_value = N(status="left")
    bot.get_business_connection.return_value = N(id="c", user=N(id=EGA), is_enabled=True)
    return N(l=l, ai=ai, bot=bot, c=N(bot=bot), papka=str(tmp_path))


def m(matn="20 kg donar", kim=MIJOZ, **k):
    return N(**{**dict(business_connection_id="c", sender_business_bot=None, from_user=N(id=kim, is_bot=False),
             chat=N(id=MIJOZ, full_name="Ali", username="ali"), text=matn, caption=None, voice=None, audio=None, video=None, video_note=None,
             contact=None, location=None), **k})


def agent(s, *javoblar):
    """Claude o'rnida: ro'yxat bo'lsa asboblar chaqiruvi [(nom, kirish)], matn bo'lsa oxirgi javob. Asbobsiz so'rovlar s.ai.navbat dan."""
    navbat, sorov = list(javoblar), []
    async def create(**k):
        sorov.append(json.loads(json.dumps({**k, "tools": k.get("tools", [])}, default=lambda x: x.__dict__)))
        x = navbat.pop(0) if k.get("tools") else json.dumps(s.ai.navbat.pop(0))
        if isinstance(x, Exception):
            raise x
        asbobmi = isinstance(x, list)
        return N(stop_reason="tool_use" if asbobmi else "end_turn", usage=N(input_tokens=1, cache_read_input_tokens=0, output_tokens=1),
                 content=[N(type="tool_use", id=f"t{i}", name=n, input=y) for i, (n, y) in enumerate(x)] if asbobmi else [N(type="text", text=x)])
    s.l.claude = N(beta=N(messages=N(create=create)))
    return sorov


def ichki(matn, kim=5, ism="Bunyod", **k):
    x = AsyncMock(); x.reply_text.return_value = N(message_id=9000)
    for nom, y in {**dict(chat=N(id=-8), text=matn, caption=None, voice=None, video_note=None, photo=None, document=None, location=None, forward_origin=None, message_id=70,
                          reply_to_message=None, from_user=N(id=kim, first_name=ism, is_bot=False)), **k}.items():
        setattr(x, nom, y)
    return x


def guruh(s): return [a for a in s.bot.send_message.call_args_list if a.args[0] == GURUH]
def mijoz(s): return [a for a in s.bot.send_message.call_args_list if a.args[0] == MIJOZ]
def yur(f): asyncio.run(f())


async def bos(s, msg, tugma, kim=5, ism="Bunyod"):
    q = AsyncMock(); q.data = "lt:" + tugma; q.message = N(chat=N(id=GURUH), message_id=msg, message_thread_id=3); q.from_user = N(id=kim, first_name=ism)
    await s.l.tasdiq(N(callback_query=q), s.c)
    return q


def test_ketma_ket_xabarlar_bitta_zakaz(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Telefoningiz?", zakaz=z())]
        await s.l.xabar(m("salom"), s.c); await s.l.xabar(m("20 kg donar"), s.c)
        await asyncio.sleep(.1)
        assert len(s.ai.sorov) == 1 and "salom" in s.ai.sorov[0]["messages"][1]["content"][-1]["text"]
        assert len(guruh(s)) == 1 and "20 kg" in guruh(s)[0].args[1] and "Telefon: @ali\nManzil:" in guruh(s)[0].args[1]
        assert mijoz(s)[0].kwargs["business_connection_id"] == "c"
    yur(f)


def test_ozgarish_tahrirlaydi_qabuldan_keyin_yangi_xabar(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="zakaz_ozgardi", javob="", zakaz=z(telefon="+998")),
                       dict(holat="zakaz_ozgardi", javob="", zakaz=z(manzil="Chilonzor"))]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.08)
        await s.l.xabar(m("+998"), s.c); await asyncio.sleep(.08)
        assert "+998" in s.bot.edit_message_text.call_args.args[0]
        assert len(guruh(s)) == 2 and guruh(s)[1].args[1] == "✏️ Mijoz zakazini o'zgartirdi\n\nTelefon: @ali → Telefon: +998" and guruh(s)[1].kwargs["reply_to_message_id"] == 10
        await bos(s, 10, "menejer:ha")
        await s.l.xabar(m("Chilonzor"), s.c); await asyncio.sleep(.08)
        assert "O'ZGARDI" in guruh(s)[-1].args[1]
    yur(f)


def test_ai_ishlamasa_ham_guruhga_boradi(s):
    async def f():
        s.ai.navbat = [RuntimeError("x")]
        await s.l.xabar(m("50 kg naggets"), s.c); await asyncio.sleep(.1)
        assert "50 kg naggets" in guruh(s)[0].args[1] and not mijoz(s)
    yur(f)


def test_menejer_yozsa_bot_jim_lekin_zakaz_boradi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z())]
        await s.l.xabar(m("Assalomu alaykum", kim=EGA), s.c); await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert guruh(s) and not mijoz(s)
    yur(f)


def test_savol_guruhga_bormaydi(s):
    async def f():
        s.ai.navbat = [dict(holat="zakaz_emas", javob="120 000", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m("donar narxi?"), s.c); await asyncio.sleep(.1)
        assert not guruh(s) and mijoz(s)
    yur(f)


def test_begona_akkaunt_otmaydi(s):
    async def f():
        s.l.d["egalar"] = []
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert not s.ai.sorov and not s.bot.send_message.called
        await s.l.ulandi(N(id="d", is_enabled=True, user=N(id=5, username="x", full_name="X")), s.bot)
        assert s.bot.send_message.call_args.args[0] == ADMIN
        q = AsyncMock(); q.data = "lega:5"; q.from_user = N(id=999)
        await s.l.ruxsat(N(callback_query=q), s.c)
        assert s.l.d["egalar"] == []
    yur(f)


def test_bot_ochib_yonsa_davom_etadi(s):
    async def f():
        await s.l.xabar(m(), s.c); s.l.vazifa[KALIT].cancel()
        l2 = L.Lichka(GURUH, ADMIN, "", "m", "k", s.papka, ai=s.ai)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await l2.davom(N(bot=s.bot)); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1
    yur(f)


def test_ovoz_belgilanadi(s):
    async def f():
        v = AsyncMock(); v.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        v.file_size = 100
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(None, voice=v), s.c); await asyncio.sleep(.1)
        assert "yigirma kilo" in s.ai.sorov[0]["messages"][1]["content"][-1]["text"] and "ovozli xabar" not in guruh(s)[0].args[1]
    yur(f)


def test_haqiqiy_update_eski_rejimga_otmaydi(s, monkeypatch):
    """Telegram JSON'i PTB orqali o'tadi va eski handler ishga tushmaydi."""
    async def f():
        app = ApplicationBuilder().token("1:a").updater(None).build()
        eski = AsyncMock()
        app.add_handler(MessageHandler(filters.TEXT, eski)); s.l.ula(app)
        app._initialized = True
        s.l.ulanish["c"] = N(id="c", user=N(id=EGA)); monkeypatch.setattr(s.l, "rejala", lambda *a: None)
        x = dict(message_id=1, date=0, chat=dict(id=MIJOZ, type="private", first_name="Ali"), text="20 kg donar")
        x["from"] = dict(id=MIJOZ, is_bot=False, first_name="Ali")
        await app.process_update(Update.de_json(dict(update_id=1, business_message={**x, "business_connection_id": "c"}), app.bot))
        assert not eski.called and s.l.d["chatlar"][KALIT]["kutmoqda"]
        await app.process_update(Update.de_json(dict(update_id=2, message=x), app.bot))
        assert eski.called
    yur(f)


def test_menejer_kartasi_eslab_qolinadi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())] * 2
        await s.l.xabar(m("5 kg 70/30"), s.c); await asyncio.sleep(.08)
        assert "5 kg 70/30" not in guruh(s)[0].args[1]  # mijozning gapi zakazlar bo'limiga chiqmaydi
        x = AsyncMock(); x.text = "/mijoz Test Kafe; Markaz; 901112233"; x.chat = N(id=GURUH); x.reply_to_message = N(message_id=10)
        await s.l.mijoz_kartasi(N(effective_message=x), s.c)
        assert "Mijoz: Test Kafe (Ali)" in s.bot.edit_message_text.call_args.args[0]
        await s.l.xabar(m("yana 10 kg"), s.c); await asyncio.sleep(.08)
        g = guruh(s)[1].args[1]
        assert "Test Kafe" in g and "Telefon: 901112233" in g and "Aniqlang" not in g
        assert "Test Kafe" in s.ai.sorov[1]["messages"][1]["content"][-1]["text"]
    yur(f)


def test_jim_va_mavzu(s):
    async def f():
        s.l.mavzu_id = 5
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="ok", zakaz=z())] * 2
        await s.l.xabar(m(), s.c); await asyncio.sleep(.08)
        assert guruh(s)[0].kwargs["message_thread_id"] == 5 and len(mijoz(s)) == 1
        x = AsyncMock(); x.chat = N(id=GURUH); x.reply_to_message = N(message_id=10)
        await s.l.jim(N(effective_message=x), s.c)
        await s.l.xabar(m(), s.c); await asyncio.sleep(.08)
        assert len(guruh(s)) == 2 and len(mijoz(s)) == 1
    yur(f)


def test_karta_raqami_aiga_ketmaydi_lokatsiya_guruhga_ketadi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("8600 1234 5678 9012 ga tashladim"), s.c)
        await s.l.xabar(m(None, location=N(latitude=41.1, longitude=69.2)), s.c); await asyncio.sleep(.1)
        assert "5678" not in str(s.ai.sorov) and "41.1,69.2" in str(guruh(s)[0].kwargs["reply_markup"])
    yur(f)


def test_mijoz_guruhi(s):
    async def f():
        async def azo(g, uid): return N(status="member" if uid == 50 else "left")
        s.bot.get_chat_member.side_effect = azo
        s.bot.get_chat.return_value = N(title="Tarmoq")
        def g(matn, uid=60):
            return N(chat=N(id=-7, type="supergroup", title="Tarmoq"), from_user=N(id=uid, is_bot=False, first_name="Vali"),
                     text=matn, caption=None, voice=None, audio=None, video=None, video_note=None, contact=None, location=None, photo=None, document=None,
                     sender_chat=None, migrate_to_chat_id=None, is_topic_message=False, message_thread_id=None, reply_to_message=None)
        await s.l.guruh_xabari(g("30 kg donar"), s.c, False); await asyncio.sleep(.08)
        assert not s.ai.sorov  # ruxsatsiz guruh
        q = AsyncMock(); q.data = "lguruh:-7"; q.from_user = N(id=ADMIN)
        await s.l.guruh_ruxsati(N(callback_query=q), s.c)
        s.ai.navbat = [dict(holat="zakaz_emas", javob="salom", zakaz=z(mahsulotlar=[])), dict(holat="yangi_zakaz", javob="Yuborildi", zakaz=z())]
        await s.l.guruh_xabari(g("mashina qachon"), s.c, False); await asyncio.sleep(.08)
        assert not [a for a in s.bot.send_message.call_args_list if a.args[0] == -7]
        await s.l.guruh_xabari(g("30 kg donar"), s.c, False); await asyncio.sleep(.08)
        assert "Mijoz: Tarmoq\n" in guruh(s)[0].args[1] and "nomi" not in guruh(s)[0].args[1]
        assert not [a for a in s.bot.send_message.call_args_list if a.args[0] == -7]  # mijoz guruhida jim
        x = AsyncMock(); x.chat = N(id=ADMIN)
        await s.l.guruh_javobi(N(effective_message=x), s.c)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Yuborildi", zakaz=z(mijoz="Tarmoq Minor"))]
        await s.l.guruh_xabari(g("Minorga 2 karobka", 61), s.c, False); await asyncio.sleep(.08)
        # Ikkinchi filial zakazi birinchisini o'zgartirmaydi, alohida tushadi
        assert "Joriy zakaz: yoq" in str(s.ai.sorov[-1]["messages"][1]) and "30 kg donar" not in str(s.ai.sorov[-1]["messages"][1])
        assert "Mijoz: Tarmoq Minor\n" in guruh(s)[1].args[1] and s.l.d["chatlar"]["g:-7:60"]["zakaz"]
        assert [a for a in s.bot.send_message.call_args_list if a.args[0] == -7][0].kwargs["business_connection_id"] is None
        n = len(s.ai.sorov)
        await s.l.guruh_xabari(g("40 kg chiqdi", 50), s.c, False); await asyncio.sleep(.08)
        assert len(s.ai.sorov) == n  # xodim yozgani zakaz emas
        assert s.l.d["chatlar"]["g:-7:61"]["tarix"][-1]["kim"] == "menejer"  # oxirgi yozgan mijozga javob
        javob = g("ertaga boradi", 50); javob.reply_to_message = N(from_user=N(id=60))
        await s.l.guruh_xabari(javob, s.c, False)
        assert s.l.d["chatlar"]["g:-7:60"]["tarix"][-1]["matn"] == "ertaga boradi"
    yur(f)


def test_sinov_guruhga_yubormaydi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z())]
        x = AsyncMock(); x.text = "/sinov 20 kg donar"; x.chat = N(id=ADMIN)
        await s.l.sinov(N(effective_message=x), s.c)
        assert "20 kg" in x.reply_text.call_args.args[0] and not s.bot.send_message.called and not s.l.d["chatlar"]
    yur(f)


def test_nomsiz_mahsulot_belgilanadi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(mahsulotlar=[{"nomi": "?", "miqdor": "5 kg"}]))]
        await s.l.xabar(m("5 kg qo'shib qo'ying"), s.c); await asyncio.sleep(.08)
        assert "\n? 5 kg\n" in guruh(s)[0].args[1]
    yur(f)


def test_tayyor_karta_rasm_va_mavzu(s):
    async def f():
        x = AsyncMock(); x.chat = N(id=ADMIN)
        x.document.get_file.return_value.download_as_bytearray.return_value = json.dumps(
            {str(MIJOZ): dict(nomi="Test Tarmoq", manzil="Markaz", telefon="90", izoh="aytmasa donar 30/70")}).encode()
        await s.l.kartalar(N(effective_message=x), s.c)
        y = AsyncMock(); y.text = "/yonalt tarmoq"; y.chat = N(id=GURUH); y.is_topic_message = True; y.message_thread_id = 9
        await s.l.yonalt(N(effective_message=y), s.c)
        p = AsyncMock(file_id="Fp", file_unique_id="p"); p.file_size = 10; p.mime_type = "image/png"; p.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("5 kg qo'shib qo'ying"), s.c)
        await s.l.xabar(m(None, photo=[p]), s.c); await asyncio.sleep(.1)
        c = s.ai.sorov[0]["messages"][1]["content"]
        assert c[0]["image_url"]["url"].startswith("data:image/png;base64,") and "aytmasa donar 30/70" in c[-1]["text"]
        assert "Mijoz: Test Tarmoq" in guruh(s)[0].args[1] and "Aniqlang" not in guruh(s)[0].args[1]
        assert guruh(s)[0].kwargs["message_thread_id"] == 9
    yur(f)


def test_dumaloq_videodagi_shikoyat_guruhga_tushadi(s):
    async def f():
        v = AsyncMock(); v.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        v.file_size, v.thumbnail = 100, None
        s.ai.audio.transcriptions.create.return_value = N(text="kotlet qotib qolibdi")
        s.ai.navbat = [dict(holat="shikoyat", javob="Uzr so'raymiz, menejer bog'lanadi", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m(None, video_note=v), s.c); await asyncio.sleep(.1)
        assert s.ai.audio.transcriptions.create.call_args.kwargs["file"].name == "ovoz.mp4"
        assert len(guruh(s)) == 1 and "❗ Muammo" in guruh(s)[0].args[1] and "qotib qolibdi" in guruh(s)[0].args[1]
        assert "Uzr" in mijoz(s)[0].args[1] and not s.l.d["chatlar"][KALIT].get("zakaz")
    yur(f)


def test_ikki_tasdiq_va_otkaz(s):
    async def f():
        s.l.d["xotam"] = 8
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.08)
        await s.l.xabar(m("yana zakaz"), s.c); await asyncio.sleep(.08)
        assert [len(x) for x in guruh(s)[0].kwargs["reply_markup"].inline_keyboard] == [2, 2, 1]
        # Birinchi zakaz ikkinchisi kelgandan keyin ham tasdiqlanadi.
        q = await bos(s, 10, "menejer:ha")
        assert "Bunyod" in q.edit_message_reply_markup.call_args.args[0].inline_keyboard[0][0].text and not mijoz(s)
        q = await bos(s, 10, "xotam:ha")
        assert "faqat Xotam aka" in q.answer.call_args.args[0] and not mijoz(s)
        await bos(s, 10, "xotam:ha", 8, "Xotam")
        assert "tasdiqlandi" in mijoz(s)[0].args[1]
        await bos(s, 10, "xotam:qayt", 8, "Xotam")
        assert s.l.d["tasdiq"]["10"]["xotam"]["ha"]
        # Otkaz guruhga chiqadi, mijozga bormaydi; bosgan odam qaytarib oladi.
        await bos(s, 11, "xotam:yoq", 8, "Xotam")
        assert "Xotam aka otkaz qildi" in guruh(s)[-1].args[1] and len(mijoz(s)) == 1
        await bos(s, 11, "xotam:qayt", 9, "Begona")
        assert "xotam" in s.l.d["tasdiq"]["11"]
        await bos(s, 11, "xotam:qayt", 8, "Xotam")
        assert "xotam" not in s.l.d["tasdiq"]["11"]
    yur(f)


def test_lavozimni_faqat_admin_beradi(s):
    async def f():
        for kim, natija in ((55, None), (ADMIN, 8)):
            x = AsyncMock(); x.text = "/xotam"; x.chat = N(id=GURUH); x.from_user = N(id=kim)
            x.reply_to_message = N(from_user=N(id=8, is_bot=False, first_name="Xotam"), forum_topic_created=None)
            await s.l.lavozim(N(effective_message=x), s.c)
            assert s.l.d.get("xotam") == natija
    yur(f)


def test_bekor_zakaz_tasdiqlanmaydi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="zakaz_bekor", javob="", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.08)
        await s.l.xabar(m("kerakmas"), s.c); await asyncio.sleep(.08)
        q = await bos(s, 10, "menejer:ha")
        assert "bekor" in q.answer.call_args.args[0] and "menejer" not in s.l.d["tasdiq"]["10"]
    yur(f)


def test_qolda_yozilgan_zakazga_tugma(s):
    async def f():
        s.l.d["xotam"] = 8
        x = AsyncMock(); x.chat = N(id=GURUH); x.is_topic_message = True; x.message_thread_id = 3; x.text = "/tugma 41.1,69.2"
        x.reply_to_message = N(text="Mijoz: Test", caption=None)
        await s.l.tugma_qoy(N(effective_message=x), s.c)
        assert guruh(s)[0].args[1] == "Mijoz: Test" and guruh(s)[0].kwargs["message_thread_id"] == 3
        assert "~41.1,69.2" in str(guruh(s)[0].kwargs["reply_markup"])
        await bos(s, 10, "xotam:yoq", 8, "Xotam")
        assert "otkaz qildi" in guruh(s)[1].args[1]
        await bos(s, 10, "xotam:qayt", 8, "Xotam"); await bos(s, 10, "xotam:ha", 8, "Xotam"); await bos(s, 10, "menejer:ha")
        assert s.l.d["tasdiq"]["10"]["aytildi"] and not mijoz(s)
    yur(f)


def test_claude_bilan_zakaz_va_rasm(s):
    async def f():
        create = AsyncMock(return_value=N(stop_reason="end_turn", usage=N(input_tokens=1, cache_read_input_tokens=0, output_tokens=1), content=[
            N(type="thinking"), N(type="text", text=json.dumps(dict(holat="yangi_zakaz", javob="", zakaz=z())))]))
        s.l.claude, s.l.ai = N(beta=N(messages=N(create=create))), None
        p = AsyncMock(file_id="Fp", file_unique_id="p"); p.file_size = 10; p.mime_type = "image/png"; p.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        await s.l.xabar(m(None, photo=[p]), s.c); await s.l.xabar(m(None, voice=AsyncMock()), s.c); await asyncio.sleep(.1)
        k = create.call_args.kwargs["messages"][0]["content"]
        assert k[0]["source"] == {"type": "base64", "media_type": "image/png", "data": "eA=="} and "eshita olmadi" in k[1]["text"]
        assert len(guruh(s)) == 1 and "20 kg" in guruh(s)[0].args[1]
        create.return_value.stop_reason = "refusal"
        await s.l.xabar(m("5 kg"), s.c); await asyncio.sleep(.1)
        assert "odam o'qisin" in guruh(s)[1].args[1]
    yur(f)


def test_imzo_kuzatuv_va_orgatish(s):
    async def f():
        s.ai.navbat = [dict(holat="zakaz_emas", javob="Narxi 80 ming", zakaz=z()), dict(holat="zakaz_emas", javob="Салом, қанча керак?", zakaz=z())]
        await s.l.xabar(m("narxi qancha"), s.c); await asyncio.sleep(.1)
        assert mijoz(s)[0].args[1].startswith("Assalomu alaykum! Yaxshimisiz?\n\nNarxi 80 ming") and mijoz(s)[0].args[1].endswith("🤖 Meat House sotuv bo'limi")
        k = [a for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN]
        assert "narxi qancha" in k[0].args[1] and "Narxi 80 ming" in k[0].args[1]
        mid = int(next(iter(s.l.d["kuzatuv"])))
        r = m("Narxni menejer aytadi", kim=ADMIN, chat=N(id=ADMIN), reply_to_message=N(message_id=mid), reply_text=AsyncMock())
        assert await s.l.organ(r)
        await s.l.xabar(m("салом"), s.c); await asyncio.sleep(.1)
        assert "Narxni menejer aytadi" in s.ai.sorov[1]["messages"][0]["content"]
        assert "сотув бўлими" in mijoz(s)[1].args[1]
        o = m("/ochir 1", chat=N(id=ADMIN), reply_text=AsyncMock())
        await s.l.saboqlar(N(effective_message=o), s.c)
        assert s.l.d["saboqlar"] == []
    yur(f)


def test_xodim_lichkasi_oqilmaydi(s):
    async def f():
        s.bot.get_chat_member.return_value = N(status="member")
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert not s.l.d["chatlar"] and not s.ai.sorov
    yur(f)


def test_hamkor_lichkasidan_faqat_zakaz_olinadi(s):
    async def f():
        s.bot.get_chat_member.return_value = N(status="member")  # sotuv guruhida bor, xodimdek
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Sariq bola pizza", "faqat_zakaz": True, "narxsiz": True}}
        s.ai.navbat = [dict(holat="shikoyat", javob="Uzr", mazmun="maxfiy gap", muammo_turi=["mahsulot"], zakaz=z()),
                       dict(holat="yangi_zakaz", javob="Qabul qildik", ovozli_javob="Qabul", zakaz=z()), RuntimeError("AI")]
        await s.l.xabar(m("maxfiy gap"), s.c); await asyncio.sleep(.1)
        assert not s.bot.send_message.called
        await s.l.xabar(m("Tovuq 250 kg"), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1 and "Sariq bola pizza" in guruh(s)[0].args[1] and not mijoz(s)
        matn = s.ai.sorov[1]["messages"][1]["content"][-1]["text"]
        assert "DIQQAT: bu odam hamkor" in matn and "(soatsiz)" in matn and "So'ralsin" not in matn
        await s.l.xabar(m("yana maxfiy"), s.c); await asyncio.sleep(.1)
        assert s.l.d["chatlar"][KALIT]["asl"] == "Tovuq 250 kg"
        assert "maxfiy" not in str(s.bot.send_message.call_args_list) and "AI javob bermadi" in str(guruh(s)[-1]) and not mijoz(s)
    yur(f)
    shanba = L.datetime(2026, 12, 26, 18)
    assert L.ertangi_kun(shanba) == "28.12" and L.ertangi_kun(shanba.replace(day=25)) == "26.12"


def test_hamkor_zakazi_ozi_yozganidek_tushadi(s):
    async def f():
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Sariq bola pizza", "faqat_zakaz": True, "narxsiz": True, "asl_nom": True}}
        ikki = [dict(nomi="Катлет", miqdor="20 кг"), dict(nomi="донар жаренный", miqdor="40 kg"), dict(nomi="Yo'q nom", miqdor="1 kg")]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(mahsulotlar=ikki, izoh=""))]
        await s.l.xabar(m("Катлет.  20 кг\nдонар жаренный - 40kg\nertaga majlis bor"), s.c); await asyncio.sleep(.1)
        matn = guruh(s)[-1].args[1]
        assert "\nКатлет.  20 кг\nдонар жаренный - 40kg\nYo'q nom - 1 kg" in matn and "majlis" not in matn
        assert "harfma-harf" in s.ai.sorov[-1]["messages"][1]["content"][-1]["text"]
    yur(f)


def test_hamkorga_zakaz_qabul_qilindi_deyiladi(s, monkeypatch):
    async def f():
        s.bot.get_chat_member.return_value = N(status="member")
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Hamkor", "faqat_zakaz": True, "qabul_javobi": "Zakaz guruhga jo'natildi"}}
        s.ai.navbat = [dict(holat="zakaz_emas", javob="Xo'p", zakaz=z()), dict(holat="yangi_zakaz", javob="Qabul", ovozli_javob="Qabul", zakaz=z()),
                       dict(holat="zakaz_ozgardi", javob="Xo'p", zakaz=z(izoh="tez")), dict(holat="zakaz_emas", javob="Xo'p", zakaz=z())]
        await s.l.xabar(m("boshqa gap"), s.c); await asyncio.sleep(.1)
        assert not mijoz(s)
        await s.l.xabar(m("Tovuq 250 kg"), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1 and len(mijoz(s)) == 1 and "Zakaz guruhga jo'natildi" in str(mijoz(s)[0])
        await s.l.xabar(m("tezroq"), s.c); await asyncio.sleep(.1)
        await s.l.xabar(m("rahmat"), s.c); await asyncio.sleep(.1)
        assert len(mijoz(s)) == 1
        # Guruhga tushmagan zakaz "jo'natildi" deyilmaydi
        monkeypatch.setattr(s.l, "guruhga", AsyncMock(side_effect=RuntimeError("tarmoq")))
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Qabul", zakaz=z())]
        await s.l.xabar(m("Donar 50 kg"), s.c); await asyncio.sleep(.1)
        assert len(mijoz(s)) == 1
    yur(f)


def test_xarita_tugmalari(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(mijoz="Kafe", manzil="Chilonzor")), dict(holat="zakaz_emas", javob="", zakaz=z()),
                       dict(holat="yangi_zakaz", javob="", zakaz=z(manzil="Sergeli"))]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert "yandex.uz/maps/?text" in str(guruh(s)[0].kwargs["reply_markup"])
        # Lokatsiya keyin kelsa, tugma navigatorga aylanadi
        await s.l.xabar(m(None, location=N(latitude=41.1, longitude=69.2)), s.c); await asyncio.sleep(.1)
        k = str(s.bot.edit_message_reply_markup.call_args.kwargs["reply_markup"])
        assert "navi.html#41.411187,69.190341~41.1,69.2" in k and "start-lat=41.411187&start-lon=69.190341&end-lat=41.1&end-lon=69.2&tariffClass=express" in k and "google" not in k and "lt:xotam:ha" in k
        # Keyingi zakazda boshqa manzil aytilsa, eski nuqta ishlatilmaydi
        ch = s.l.d["chatlar"][KALIT]; ch["lokatsiya_vaqt"] = "2020-01-01T00:00:00+05:00"; ch["zakaz"] = None
        await s.l.xabar(m("Sergeliga 20 kg"), s.c); await asyncio.sleep(.1)
        assert "Sergeli" in L.unquote(str(guruh(s)[-1].kwargs["reply_markup"])) and "41.1" not in str(guruh(s)[-1].kwargs["reply_markup"])
    yur(f)


@pytest.mark.parametrize("link", ["https://maps.google.com/?q=41.1,69.2", "https://www.google.com/maps/place/x/@41.1,69.2,17z",
                                  "https://yandex.uz/maps/?ll=69.2%2C41.1&z=17", "https://yandex.ru/navi/?rtext=~41.1,69.2"])
def test_linkdagi_nuqta(link):
    assert L.linkdagi_nuqta("mana " + link) == [41.1, 69.2]
    assert L.linkdagi_nuqta("5 kg 70/30, 2.5 kg") is None


def test_menejer_id_serverdan(tmp_path, monkeypatch):
    monkeypatch.setenv("MENEJER_ID", "5,6")
    assert L.Lichka(GURUH, ADMIN, "", "m", "k", str(tmp_path), ai=AI()).d["menejerlar"] == [5, 6]


def test_uzoq_nuqta_doimiy_manzilni_bosmaydi(s):
    asl, yaqin, uzoq = [40.91, 69.62], [40.912, 69.621], [41.3, 69.2]
    ch = {"karta": {}}
    for nuqta, kutilgan in ((asl, asl), (yaqin, yaqin), (uzoq, yaqin), (uzoq, yaqin)):
        s.l.doimiy_joy(ch, nuqta); assert ch["karta"]["lokatsiya"] == kutilgan
    ch["boshqa_joy"]["kun"] = "2020-01-01"; s.l.doimiy_joy(ch, uzoq)
    assert ch["karta"]["lokatsiya"] == uzoq and "boshqa_joy" not in ch
    ch["sorov"] = {"vaqt": L.hozir().isoformat(), "soni": 1}; s.l.doimiy_joy(ch, asl)
    assert ch["karta"]["lokatsiya"] == asl


def test_filial_lokatsiyalari(s):
    async def f():
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Original hot dog"}, "5": {"nomi": "Alanga"}, "6": {"nomi": "Alanga 2-filial"}}
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(manzil="Ibn Sino, Sergeli", mahsulotlar=[{"nomi": "Kotlet", "miqdor": "5 ta"}]))]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        savol = N(message_id=500)
        async def bot_ga(matn=None, **k):
            x = m(matn, kim=ADMIN, chat=N(id=ADMIN), reply_text=AsyncMock(return_value=savol), **{"reply_to_message": None, **k})
            assert await s.l.filial(x, s.bot)
            return x
        await bot_ga(location=N(latitude=41.3, longitude=69.1)); await bot_ga(location=N(latitude=41.2, longitude=69.2))
        s.ai.navbat = [dict(nuqtalar=[]), dict(nuqtalar=[dict(raqam=1, mijoz_id=str(MIJOZ), filial="Ibn sino"), dict(raqam=2, mijoz_id="6", filial="")])]
        x = await bot_ga("nimadir")
        assert "topa olmadim" in x.reply_text.call_args.args[0]
        x = await bot_ga("birinchisi original, ibn sino, keyingisi alanga 2")
        assert "Saqladim" in x.reply_text.call_args.args[0]
        k = str(s.bot.edit_message_reply_markup.call_args.kwargs["reply_markup"])
        assert "🧭 Ibn sino" in k and "~41.3,69.1" in k and "lt:menejer:ha" in k
        assert s.l.d["kartalar"]["6"]["lokatsiya"] == [41.2, 69.2]
        assert not await s.l.filial(m("salom", kim=ADMIN, chat=N(id=ADMIN), reply_to_message=None), s.bot)
        # Mijozning o'zi filialini aytsa ham saqlanadi, o'ylab topilgan nuqta esa yo'q
        s.ai.navbat = [dict(holat="zakaz_emas", javob="", zakaz=z(), filiallar=[dict(nomi="Sergeli", nuqta="41.5,69.5"), dict(nomi="Xayol", nuqta="1.0,2.0")])]
        await s.l.xabar(m(None, location=N(latitude=41.5, longitude=69.5)), s.c); await s.l.xabar(m("bu sergeli"), s.c); await asyncio.sleep(.1)
        assert s.l.d["kartalar"][str(MIJOZ)]["filiallar"] == {"Ibn sino": [41.3, 69.1], "Sergeli": [41.5, 69.5]}
    yur(f)


def test_yangi_mijoz_belgisi(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert "Izoh: Yangi mijoz" in guruh(s)[0].args[1] and "Mijoz turi: yangi" in str(s.ai.sorov[0])
        await s.l.xabar(m("yana 20 kg"), s.c); await asyncio.sleep(.1)
        assert "yangi mijoz" not in guruh(s)[1].args[1]
        s.l.d["kartalar"] = {"901": {"eski": True}}; s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(kim=901, chat=N(id=901, full_name="Vali", username=None)), s.c); await asyncio.sleep(.1)
        assert "yangi mijoz" not in guruh(s)[2].args[1] and "Mijoz turi: doimiy" in str(s.ai.sorov[2])
    yur(f)


def test_kunduzi_menejerni_kutadi(s, monkeypatch):
    monkeypatch.setattr(L, "KECHIK_SOAT", (0, 24)); monkeypatch.setattr(L, "KECHIK", 0.2)
    menejer = lambda matn: s.l.guruh_eslab(N(text=matn, caption=None, message_id=len(matn), from_user=N(is_bot=False), is_topic_message=False))
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Qabul", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.12)
        assert mijoz(s) and not guruh(s)  # mijozga darrov javob, guruhga hali yo'q
        await asyncio.sleep(.25)
        assert len(guruh(s)) == 1  # menejer tashlamadi, bot tashladi
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(raqam=1, aniq=True, farq="", toliq=True)]
        await s.l.xabar(m("ertaga 20 kg"), s.c); await asyncio.sleep(.1); menejer("Yangi buyurtma: Ali 20 kg donar")
        await asyncio.sleep(.3)
        assert len(guruh(s)) == 2 and "tasdiqlash" in guruh(s)[1].args[1] and not s.l.d["chatlar"][KALIT]["kechik"]
        assert guruh(s)[1].kwargs["reply_to_message_id"] == len("Yangi buyurtma: Ali 20 kg donar")
        n = len(mijoz(s)); msg = s.l.d["chatlar"][KALIT]["guruh_msg"]; s.l.d["xotam"] = 8
        await bos(s, msg, "menejer:ha"); await bos(s, msg, "xotam:ha", 8, "Xotam")
        assert "tasdiqlandi" in mijoz(s)[n].args[1]
        # Kutish paytida o'zgargan zakaz oxirgi holatida bir marta tushadi, AI ishlamasa ham yo'qolmaydi
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()),
                       dict(holat="zakaz_ozgardi", javob="", zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "33 kg"}])), RuntimeError()]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08); await s.l.xabar(m("33 kg bo'lsin"), s.c); await asyncio.sleep(.4)
        assert len(guruh(s)) == 3 and "33 kg" in guruh(s)[2].args[1]
        # Kutish paytida bekor qilinsa, guruhga hech narsa tushmaydi
        s.l.d["guruh_matn"] = []
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="zakaz_bekor", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08); await s.l.xabar(m("kerakmas"), s.c); await asyncio.sleep(.4)
        assert len(guruh(s)) == 3
    yur(f)


def test_kutilayotgan_zakaz_qayta_yonganda_yoqolmaydi(s, monkeypatch):
    monkeypatch.setattr(L, "KECHIK", 0.05)
    async def f():
        s.l.d["chatlar"][KALIT] = {"tarix": [], "zakaz": z(), "zakaz_vaqt": L.hozir().isoformat(), "ism": "Ali", "chat_id": MIJOZ, "conn": "c",
                                   "kechik": {"boshi": "2026-01-01T12:00:00+05:00", "ozgardi": False}}
        monkeypatch.setattr(L, "max", lambda a, b: 0.01, raising=False)
        await s.l.davom(N(bot=s.bot)); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1
    yur(f)


def test_kutish_ichida_ikki_zakaz_ham_tushadi(s, monkeypatch):
    monkeypatch.setattr(L, "KECHIK_SOAT", (0, 24)); monkeypatch.setattr(L, "KECHIK", 0.2)
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()),
                       dict(holat="yangi_zakaz", javob="", zakaz=z(mahsulotlar=[{"nomi": "Lahm", "miqdor": "7 kg"}]))]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1); await s.l.xabar(m("alohida: lahm 7 kg"), s.c); await asyncio.sleep(.13)
        assert len(guruh(s)) == 1 and "20 kg" in guruh(s)[0].args[1]
        await asyncio.sleep(.25)
        assert len(guruh(s)) == 2 and "7 kg" in guruh(s)[1].args[1]
    yur(f)


def test_menejer_zakaziga_tugma_va_qayta(s):
    async def f():
        s.l.d["kartalar"] = {"5": {"nomi": "Moskva shaurma", "lokatsiya": [41.2, 69.3]}}
        x = N(text="Yangi buyurtma:\nMijoz: Moskva shaurma\nTel: 1", caption=None, message_id=77, from_user=N(is_bot=False), chat=N(id=GURUH, type="supergroup"),
              is_topic_message=True, message_thread_id=9, reply_to_message=None)
        u = N(business_connection=None, business_message=None, edited_business_message=None, message=x, my_chat_member=None, edited_message=None, deleted_business_messages=None)
        await s.l.update(u, s.c)
        k = guruh(s)[0].kwargs
        assert k["reply_to_message_id"] == 77 and k["message_thread_id"] == 9 and "~41.2,69.3" in str(k["reply_markup"]) and "lt:xotam:ha" in str(k["reply_markup"])
        x.text = "Bugun yig'ilish bor, hamma kelsin"; await s.l.update(u, s.c)
        assert len(guruh(s)) == 1
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        eski = s.l.d["chatlar"][KALIT]["guruh_msg"]; await bos(s, eski, "menejer:ha")
        await s.l.qayta(N(effective_message=N(chat=N(id=GURUH), reply_to_message=N(message_id=eski), message_id=99, text="/qayta")), s.c)
        yangi = s.l.d["chatlar"][KALIT]["guruh_msg"]
        assert yangi != eski and "Bunyod" in str(guruh(s)[-1].kwargs["reply_markup"]) and s.bot.delete_message.call_args_list[0].args == (GURUH, eski)
        assert str(eski) not in s.l.d["tasdiq"] and s.l.d["tasdiq"][str(yangi)]["menejer"]["ha"]
    yur(f)


def test_menejer_nusxasi_savol_va_tikla(s):
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        eski = s.l.d["chatlar"][KALIT]["guruh_msg"]; await bos(s, eski, "menejer:ha")
        x = N(text="Yangi buyurtma:\nMijoz: Ali\nDonar 20 kg", caption=None, message_id=77, from_user=N(is_bot=False), chat=N(id=GURUH, type="supergroup"),
              is_topic_message=True, message_thread_id=9, reply_to_message=None)
        def u(**k):
            return N(**{**dict(business_connection=None, business_message=None, edited_business_message=None, message=None, my_chat_member=None,
                               edited_message=None, deleted_business_messages=None), **k})
        s.ai.navbat = [dict(raqam=1, aniq=True, farq="", toliq=True)]
        await s.l.update(u(message=x), s.c)
        yangi = s.l.d["chatlar"][KALIT]["guruh_msg"]
        assert yangi != eski and str(eski) not in s.l.d["tasdiq"] and s.l.d["tasdiq"][str(yangi)]["menejer"]["ha"]
        a = s.bot.edit_message_text.call_args
        assert a.kwargs["message_id"] == eski and "menejer tashladi" in a.args[0]  # guruhda bitta to'liq zakaz qoladi
        n = len(guruh(s)); await s.l.update(u(edited_message=x), s.c)
        assert len(guruh(s)) == n and s.l.d["guruh_matn"][-1]["tugma"] == yangi  # tahrirda tugma yo'qolmaydi
        s.bot.edit_message_reply_markup.side_effect = BadRequest("Message is not modified")
        await s.l.tikla(N(effective_user=N(id=s.l.admin_id)), s.c); assert s.l.d["chatlar"][KALIT]["guruh_msg"] == yangi
        s.bot.edit_message_reply_markup.side_effect = BadRequest("Message to edit not found")
        await s.l.tikla(N(effective_user=N(id=s.l.admin_id)), s.c)
        q = s.l.d["chatlar"][KALIT]["guruh_msg"]; assert q != yangi and s.l.d["tasdiq"][str(q)]["menejer"]["ha"]
        s.ai.navbat = [dict(holat="savol", javob="Savolingizni yetkazdim", zakaz=z())]
        await s.l.xabar(m(matn="Bugun keladimi"), s.c); await asyncio.sleep(.1)
        assert any("❓ Savol" in str(a.args) and "Bugun keladimi" in str(a.args) for a in guruh(s))
    yur(f)


def test_bolim_ochirilsa_zakaz_yoqolmaydi(s):
    async def f():
        asl = s.bot.send_message.side_effect
        async def yubor(*a, **k):
            if k.get("message_thread_id"):
                raise BadRequest("Message thread not found")
            return await asl(*a, **k) if asyncio.iscoroutinefunction(asl) else asl(*a, **k)
        s.bot.send_message.side_effect = yubor
        s.l.mavzu_id = 5
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        assert s.l.d["chatlar"][KALIT]["guruh_msg"] and any("bo'lim guruhdan" in str(a.args) for a in s.bot.send_message.call_args_list)
    yur(f)


def test_faqat_menejer_tasdiqlaydi(s, monkeypatch):
    monkeypatch.setattr(L, "YANGI_ROLLAR", ["menejer"])
    async def f():
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(), s.c); await asyncio.sleep(.1)
        k = str(guruh(s)[0].kwargs["reply_markup"])
        assert "lt:menejer:ha" in k and "xotam" not in k
        await bos(s, s.l.d["chatlar"][KALIT]["guruh_msg"], "menejer:ha")
        assert "tasdiqlandi" in mijoz(s)[-1].args[1]
        s.l.d["tasdiq"]["500"] = {"kalit": KALIT, "joy": None}  # eski zakazda ikkala qator qoladi
        assert "lt:xotam:ha" in str(s.l.tugma(500))
    yur(f)


def zakaz(ch=None, **k):
    return {"ism": "B", "username": "b", "asl": "ertaga 100 ta", "zakaz_vaqt": "2026-12-23T03:55:00+05:00",
            "karta": {"nomi": "Test Kafe", "manzil": "Keles", "telefon": "901112233"}, **(ch or {}),
            "zakaz": z(**{**dict(yetkazish="24.12 09:00", jami=0, shubha=False,
                                 mahsulotlar=[{"nomi": "Kotlet 120gr", "miqdor": "100 ta", "narx": 10200, "soni": 100}]), **k})}


def test_guruh_matni():
    asl = L.zakaz_matni(zakaz(yetkazish="24.12 10:00-14:00", izoh="bo'yi kaltaroq bo'lsin", shubha=True))
    assert asl == ("🟢 CHIQISH SANASI: 24.12 (payshanba)\n📄 Yangi buyurtma\n\nMijoz: Test Kafe (B)\n\nKotlet 120gr 100 ta\n\nBuyurtma sanasi: 23.12\n\n"
                   "Jami to'lov:\nTelefon: 901112233\nManzil: Keles\n\nIzoh: bo'yi kaltaroq bo'lsin")  # narxi kelishilmagan: jami bo'sh, mijozning gapi yo'q
    for a, b in (("", ""), ("24.12 10:00 dan", " 24.12"), ("24.12 14:00-19:00", " 24.12 tushdan keyin"), ("24.12 09:00", " 24.12 09:00"), ("24.12, Yandex orqali", " 24.12, Yandex orqali"), ("26.12 09:00 Yunusobod, 10:00 dan Sergeli", " 26.12 09:00 Yunusobod, 10:00 dan Sergeli")):
        assert L.zakaz_matni(zakaz(yetkazish=a)).split("\n")[0].split("SANASI:")[1].replace(" (payshanba)", "").replace(" (shanba)", "") == b
    assert "Jami to'lov: 950.000 so'm\n" in L.zakaz_matni(zakaz(jami=950000))
    assert "Jami to'lov: 1.020.000 so'm\n" in L.zakaz_matni(zakaz({"karta": {"nomi": "T", "manzil": "K", "narxlar": {"kotlet 120 gr": 10200}}}))
    nom = lambda k, ism, **y: L.mijoz_nomi(zakaz({"karta": k, "ism": ism}, **y))
    assert [nom({"nomi": "Fast Way"}, "Fast way Chilonzor"), nom({"nomi": "Dots"}, "Ali", mijoz="Eco Mood"), nom({}, "Ali"), nom({"nomi": "Tarmoq", "filiallar": {"A": [1, 2]}}, "Ali", mijoz="Tarmoq A")] == [
        "Fast Way", "Dots, Eco Mood (Ali)", "Ali", "Tarmoq A"]
    assert nom({"nomi": "BekNaZaR (Bardankol)"}, "BekNaZaR Kalsho") == "BekNaZaR (Bardankol)"
    assert "\nDonar 5 kg\n" in L.zakaz_matni(zakaz(mahsulotlar=[{"nomi": "Donar (nisbati aytilmagan)", "miqdor": "5 kg", "narx": 0, "soni": 0}]))


def test_taxmin_faqat_2_1_ga(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch); s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Giro"}}
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(shubha=True, noaniq="nisbati aytilmagan, 70/30 deb yozdim"))]
        await s.l.xabar(m("akajon 20 kg donar bervoring"), s.c); await asyncio.sleep(.1)
        assert "akajon" not in guruh(s)[0].args[1] and "aytilmagan" not in guruh(s)[0].args[1]
        x, = [q for q in ichkida(s) if "tekshirib" in q]
        assert "Giro" in x and "akajon" in x and "nisbati aytilmagan" in x and "tg://user?id=" in x and not s.l.d["topshiriqlar"]
    yur(f)


def test_noaniq_zakaz_ogohlantirishi_aniqlangach_ochadi(s):
    async def f():
        s.l.masul = {"har_muammo": [(5, "Bunyod")]}; s.l.d["menejerlar"] = [5]; s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Giro"}}
        noaniq = z(mahsulotlar=[{"nomi": "?", "miqdor": "5 kg"}], izoh="mahsulot aytilmagan")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=noaniq)]
        await s.l.xabar(m("5 kg"), s.c); await asyncio.sleep(.1)
        msg = s.l.d["chatlar"][KALIT]["guruh_msg"]
        (belgi,) = s.l.d["ortiqcha"][str(msg)]
        def javob(matn, i):
            return N(chat=N(id=GURUH), from_user=N(id=5, first_name="Bunyod", is_bot=False), sender_chat=None, text=matn, caption=None, message_id=i,
                     reply_to_message=N(message_id=belgi), reply_text=AsyncMock())
        s.ai.navbat = [dict(tushunarli=False, zakaz=noaniq, narxlar=[]), dict(tushunarli=True, zakaz=z(), narxlar=[])]
        x = javob("mijozga yozdim", 501); await s.l.tahrirla(x, s.bot)
        assert not x.reply_text.called and not s.bot.delete_message.called
        s.bot.delete_message.side_effect = [True, L.TelegramError("huquq yo'q"), True]  # bittasi o'chmasa ham qolgani o'chadi
        x = javob("donar 20 kg", 502); await s.l.tahrirla(x, s.bot)
        assert [a.args[1] for a in s.bot.delete_message.call_args_list] == [belgi, 501, 502] and not x.reply_text.called
        assert "20 kg" in s.bot.edit_message_text.call_args.args[0] and not s.l.d["tahrir"]
    yur(f)


def test_menejer_tahrirlaydi(s, monkeypatch):
    monkeypatch.setattr(L, "YANGI_ROLLAR", ["menejer"])

    async def tugma(msg, kim):
        q = AsyncMock(); q.data = "lq"; q.message = N(chat=N(id=GURUH), message_id=msg, message_thread_id=3); q.from_user = N(id=kim, first_name="Bunyod <1>")
        await s.l.tahrir_sora(N(callback_query=q), s.c)
        return q

    def javob(matn, savol, kim=5):
        return N(chat=N(id=GURUH, type="supergroup"), from_user=N(id=kim, first_name="Bunyod", is_bot=False), sender_chat=None, text=matn, caption=None,
                 message_id=500, reply_to_message=N(message_id=savol), reply_text=AsyncMock(return_value=N(message_id=600)), is_topic_message=True, message_thread_id=3)

    async def yubor(x):
        with pytest.raises(L.ApplicationHandlerStop):
            await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, my_chat_member=None,
                               message=x, edited_message=None, deleted_business_messages=None), s.c)
        await asyncio.sleep(.05)

    async def f():
        s.l.d["menejerlar"] = [5]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg donar"), s.c); await asyncio.sleep(.1)
        g = guruh(s)[0]; msg = s.l.d["chatlar"][f"{EGA}:{MIJOZ}"]["guruh_msg"]
        assert g.kwargs["reply_markup"].inline_keyboard[-1][0].callback_data == "lq"
        await tugma(msg, 77)
        assert len(guruh(s)) == 1  # begona odam tahrirlay olmaydi
        await tugma(msg, 5)
        assert "Bunyod &lt;1&gt;" in guruh(s)[1].args[1]
        savol = int(next(iter(s.l.d["tahrir"])))
        x = javob("30 kg", savol, kim=77); await yubor(x)
        assert "faqat menejerlar" in x.reply_text.call_args.args[0] and len(s.ai.sorov) == 1
        yangi = z(mahsulotlar=[{"nomi": "Donar 70/30% go'sht", "miqdor": "30 kg", "narx": 98000, "soni": 30}], jami=0, shubha=False)
        s.ai.navbat = [dict(tushunarli=False, zakaz=yangi, narxlar=[]),
                       dict(tushunarli=True, zakaz=yangi, narxlar=[{"nomi": "Donar 70/30% go'sht", "narx": 98000}])]
        x = javob("rahmat hammaga", savol); await yubor(x)
        assert "Tushunmadim" in x.reply_text.call_args.args[0] and not s.bot.edit_message_text.called
        x = javob("30 kg, narxi 98 ming", savol); await yubor(x)
        matn = s.bot.edit_message_text.call_args
        assert "30 kg" in matn.args[0] and "Jami to'lov: 2.940.000 so'm\n" in matn.args[0] and "tahrirladi" not in matn.args[0]
        assert matn.kwargs["message_id"] == msg and not x.reply_text.called and not s.l.d["tahrir"]
        ochgan = [a.args[1] for a in s.bot.delete_message.call_args_list]
        assert savol in ochgan and ochgan.count(500) == 1 and msg not in ochgan and not s.l.d["ortiqcha"]
        assert not mijoz(s) and not s.l.d["guruh_matn"]  # mijozga xabar ketmaydi, gap qo'lda yozilgan zakaz deb olinmaydi
        assert s.l.d["kartalar"][str(MIJOZ)]["narxlar"] == {"Donar 70/30% go'sht": 98000}
        s.ai.navbat = [dict(holat="zakaz_emas", javob="", zakaz=z())]
        await s.l.xabar(m("rahmat"), s.c); await asyncio.sleep(.1)
        assert "Menejer tuzatishlari: 30 kg, narxi 98 ming" in str(s.ai.sorov[-1])
        await tugma(999, 5)  # eskirgan zakaz
        assert len(guruh(s)) == 2
    yur(f)


def buyruq(matn):
    return N(effective_message=N(text=matn, chat=N(id=ADMIN), from_user=N(id=ADMIN), reply_text=AsyncMock()))


def test_pauzada_zakaz_adminga_keladi(s, monkeypatch):
    monkeypatch.setattr(L, "YANGI_ROLLAR", ["menejer"])

    async def f():
        s.l.d["menejerlar"] = [5]
        await s.l.guruh_pauza(buyruq("/guruh"), s.c)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg donar"), s.c); await asyncio.sleep(.1)
        assert not guruh(s)
        i = s.l.d["chatlar"][KALIT]["guruh_msg"]
        assert s.bot.send_message.call_args_list[0].args[0] == ADMIN
        q = AsyncMock(); q.data = "lq"; q.message = N(chat=N(id=ADMIN), message_id=i, message_thread_id=None); q.from_user = N(id=ADMIN, first_name="Lochin")
        await s.l.tahrir_sora(N(callback_query=q), s.c)
        savol = int(next(iter(s.l.d["tahrir"])))
        x = N(chat=N(id=ADMIN, type="private"), from_user=N(id=ADMIN, first_name="Lochin", is_bot=False), sender_chat=None, text="30 kg", caption=None,
              message_id=60, reply_to_message=N(message_id=savol), reply_text=AsyncMock(), location=None)
        s.ai.navbat = [dict(tushunarli=True, zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg", "narx": 0, "soni": 0}]), narxlar=[])]
        with pytest.raises(L.ApplicationHandlerStop):
            await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, my_chat_member=None, message=x,
                               edited_message=None, deleted_business_messages=None), s.c)
        await asyncio.sleep(.05)
        assert s.bot.edit_message_text.call_args.kwargs["chat_id"] == ADMIN and "30 kg" in s.bot.edit_message_text.call_args.args[0]
        q.data = "lt:menejer:ha"; await s.l.tasdiq(N(callback_query=q), s.c)
        assert "tasdiqlandi" in mijoz(s)[-1].args[1]
        await s.l.guruh_pauza(buyruq("/guruh"), s.c)
        s.ai.navbat = [dict(holat="zakaz_ozgardi", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg bo'lsin"), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1 and guruh(s)[0].kwargs["reply_to_message_id"] is None
    yur(f)


def test_mijoz_narxi_va_narxsiz(s):
    async def f():
        await s.l.narx(buyruq("/narxsiz Max Way"), s.c)
        u = buyruq("/narx Ali; Donar 50/50; 93 000"); await s.l.narx(u, s.c)
        assert "Yoki" not in u.effective_message.reply_text.call_args.args[0] and not s.l.d["narx_royxati"]  # nomi juda qisqa
        await s.l.narx(buyruq("/narx Darxan Burger; Donar 50/50; 93 000"), s.c)
        ch = zakaz({"karta": {"nomi": "MaxWay Chilonzor"}}); s.l.narx_tayyorla(ch)
        assert "Jami to'lov:\n" in L.zakaz_matni(ch)  # narxsiz mijozda bo'sh
        ch = zakaz({"karta": {"nomi": "Darxan burger"}}, mahsulotlar=[{"nomi": "Donar 50/50 go'sht", "miqdor": "10 kg", "narx": 93000, "soni": 10}])
        s.l.narx_tayyorla(ch)
        assert ch["karta"]["narxlar"] == {"Donar 50/50": 93000} and "Jami to'lov: 930.000 so'm" in L.zakaz_matni(ch)
        await s.l.narx(buyruq("/narx =D-burger; strips; 73 000"), s.c)
        for nom, narxlar in (("Gold burger", {}), ("D-Burger", {"strips": 73000})):
            ch = zakaz({"karta": {"nomi": nom}}, mijoz=nom); s.l.narx_tayyorla(ch)
            assert ch["karta"].get("narxlar", {}) == narxlar
        await s.l.narx(buyruq("/narxsiz maxway"), s.c)
        assert not s.l.d["narxsiz"]
    yur(f)


def test_video_ovozi_va_kadri_elevenlabs(s, monkeypatch):
    async def f():
        sorov = []

        def javob(r):
            sorov.append(r)
            return L.httpx.Response(429) if len(sorov) == 1 else L.httpx.Response(200, json={"text": "ertaga 10 kilo donar"})
        asl = L.httpx.AsyncClient
        monkeypatch.setattr(L.httpx, "AsyncClient", lambda **k: asl(transport=L.httpx.MockTransport(javob), **k))
        uxla = asyncio.sleep
        monkeypatch.setattr(L.asyncio, "sleep", lambda t: uxla(min(t, .1)))
        s.l.eleven = "k"
        kadr = AsyncMock(file_id="Fk", file_unique_id="k"); kadr.file_size = 10; kadr.mime_type = None; kadr.get_file.return_value.download_as_bytearray.return_value = bytearray(b"k")
        v = AsyncMock(); v.file_size, v.thumbnail = 100, kadr; v.get_file.return_value.download_as_bytearray.return_value = bytearray(b"VIDEO")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m(None, video=v), s.c); await uxla(.1)
        t = sorov[1].content.decode()
        assert len(sorov) == 2 and "scribe_v3" in t and "VIDEO" in t and t.count('name="keyterms"') == len(L.OVOZ_SOZLARI)
        c = s.ai.sorov[0]["messages"][1]["content"]
        assert c[0]["image_url"]["url"].startswith("data:image/jpeg") and "(videodagi xabar) ertaga 10 kilo donar" in c[-1]["text"]
        assert "videodagi" not in guruh(s)[0].args[1]
        v.file_size = L.FAYL_CHEKI + 1
        assert await s.l.ovoz(m(None, video=v), s.c) == L.OVOZSIZ and len(sorov) == 2
    yur(f)


def test_xodim_ovozni_botga_tashlasa_matni_chiqadi(s):
    async def f():
        v = AsyncMock(); v.file_size = 100; v.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        for kim, soni in ((ADMIN, 1), (MIJOZ, 0)):
            x = m(None, voice=v, reply_to_message=None, reply_text=AsyncMock(), photo=None, document=None)
            x.chat = N(id=kim, type="private")
            u = N(business_connection=None, business_message=None, edited_business_message=None, my_chat_member=None, message=x,
                  edited_message=None, deleted_business_messages=None)
            try:
                await s.l.update(u, s.c)
            except L.ApplicationHandlerStop:
                pass
            await asyncio.sleep(.05)
            assert x.reply_text.call_count == soni
            if soni:
                assert "yigirma kilo" in x.reply_text.call_args.args[0] and not guruh(s) and not s.l.d["chatlar"]
    yur(f)


def test_admin_sinov_mijozi_bolib_yozadi(s):
    async def f():
        s.l.xodim[ADMIN] = True
        x = m("20 kg donar", kim=ADMIN); x.chat = N(id=ADMIN, full_name="Lochin", username=None)
        await s.l.xabar(x, s.c)
        assert not s.l.d["chatlar"]
        await s.l.sinov_mijozi(buyruq("/sinovmijoz"), s.c)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Qaysi kunga?", zakaz=z())]
        await s.l.xabar(x, s.c); await asyncio.sleep(.1)
        assert [a for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN and a.kwargs.get("business_connection_id") and "Qaysi kunga?" in a.args[1]]
        await s.l.sinov_mijozi(buyruq("/sinovmijoz"), s.c)
        assert not s.l.d["sinov_mijoz"]
    yur(f)


def test_ovozga_ovozli_javob(s):
    async def f():
        v = AsyncMock(); v.file_size = 100; v.get_file.return_value.download_as_bytearray.return_value = bytearray(b"x")
        s.l.eleven, s.l.ayt, s.l.eleven_eshit = "k", AsyncMock(return_value=b"OGG"), AsyncMock(return_value="ellik kilo donar")

        async def yoz(x):
            s.ai.navbat = [dict(holat="zakaz_emas", javob="Qaysi kunga?", ovozli_javob="Qaysi kunga kerak?", zakaz=z())]
            await s.l.xabar(x, s.c); await asyncio.sleep(.1)
        await yoz(m(None, voice=v))  # ruxsat yo'q: oddiy matn
        assert not s.bot.send_voice.called and len(mijoz(s)) == 1
        s.l.d["ovoz_hammaga"] = True
        await yoz(m(None, voice=v))
        a = s.bot.send_voice.call_args
        assert a.args == (MIJOZ, b"OGG") and a.kwargs["caption"].startswith("Qaysi kunga?") and a.kwargs["business_connection_id"] == "c"
        assert len(mijoz(s)) == 1 and s.l.ayt.call_args.args == ("Qaysi kunga kerak?", s.l.ovozlar[0][1])
        await yoz(m("salom"))  # matnga matn
        assert s.bot.send_voice.call_count == 1 and len(mijoz(s)) == 2
        s.l.ayt.side_effect = RuntimeError("balans")
        await yoz(m(None, voice=v))
        assert s.bot.send_voice.call_count == 1 and len(mijoz(s)) == 3
    yur(f)


def test_mijozga_doim_bitta_ovoz(s):
    s.l.ovozlar, s.l.d["ovozlar"] = [("Fatxulla", "f"), ("Bunyod", "b")], {"1": "Fatxulla", "2": "Fatxulla", "3": "Bunyod"}
    assert s.l.ovozi({"chat_id": 1}) == "f"
    assert [s.l.ovozi({"chat_id": i}) for i in (4, 5, 6, 4)] == ["b", "f", "b", "b"]  # yangisi mijozi kam ovozga, keyin o'zgarmaydi
    assert s.l.ovozi({"chat_id": 1, "karta": {"ovoz": "Bunyod"}}) == "b" and s.l.d["ovozlar"]["1"] == "Bunyod"


def test_matnga_bazida_ovoz_va_lokatsiya_sorash(s):
    async def f():
        s.l.eleven, s.l.ayt, s.l.d["ovoz_hammaga"] = "k", AsyncMock(return_value=b"OGG"), True
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Kafe", "telefon": "998"}}

        async def yoz(javob, holat="zakaz_emas"):
            s.ai.navbat = [dict(holat=holat, javob=javob, ovozli_javob="Salom", zakaz=z())]
            await s.l.xabar(m("salom"), s.c); await asyncio.sleep(.1)
            return s.ai.sorov[-1]["messages"][1]["content"][-1]["text"]
        x = [await yoz("Salom!") for _ in range(4)]
        assert s.bot.send_voice.call_count == 1 and "Ovozli javob: kerak emas" in x[0] and "Ovozli javob: kerak\n" in x[3]
        assert "So'ralsin: lokatsiya\n" in x[0]
        assert "So'ralsin" in await yoz("Qabul qildik. Lokatsiyangizni yuborsangiz", "yangi_zakaz")
        assert "So'ralsin" not in await yoz("Rahmat") and s.l.d["chatlar"][KALIT]["sorov"]["soni"] == 1
        s.l.d["chatlar"][KALIT].pop("sorov"); s.l.d["chatlar"][KALIT]["karta"]["lokatsiya"] = [41.2, 69.2]
        assert "So'ralsin" not in await yoz("Rahmat")
    yur(f)


def test_chek_xarajat_guruhiga_tushadi(s):
    async def f():
        s.l.xarajat_id, s.l.xarajat_mavzu = -7, 2
        s.bot.send_photo.return_value = N(message_id=500)
        def rasm(uid):
            p = AsyncMock(); p.file_size, p.mime_type, p.file_id, p.file_unique_id = 10, None, "F" + uid, uid
            p.get_file.return_value.download_as_bytearray.return_value = bytearray(b"r"); return p
        chek = dict(raqam=1, summa=2500000, sana="24.12 14:30", izoh="")
        for uid in ("a", "a"):  # bitta chek ikki marta kelsa ham bir marta tushadi
            s.ai.navbat = [dict(holat="zakaz_emas", javob="Rahmat, chek buxgalteriyaga yuborildi", cheklar=[chek, dict(chek, raqam=5)], zakaz=z(mahsulotlar=[]))]
            await s.l.xabar(m(None, photo=[rasm(uid)]), s.c); await asyncio.sleep(.1)
        assert s.bot.send_photo.call_count == 1 and s.bot.send_photo.call_args.args == (-7, "Fa") and s.bot.send_photo.call_args.kwargs["message_thread_id"] == 2
        assert s.bot.send_photo.call_args.kwargs["caption"] == L.KAFESIZ + "\n👤 Ali @ali\n💰 2 500 000 so'm · 24.12 14:30"
        # kafesini faqat sotuvchi javob qilib yozadi, savol yoki boshqa odamning gapi nom bo'lmaydi
        s.l.sotuvchilar = {"5": "Bunyod"}
        for gap, kim in (("Dots kafe", 6), ("kim bu", 5), ("Dots kafe", 5)):
            assert not s.bot.edit_message_caption.called
            await s.l.ichki_guruh(ichki(gap, kim=kim, chat=N(id=-7), migrate_to_chat_id=None, reply_to_message=N(message_id=500)), s.c)
        assert s.bot.edit_message_caption.call_args.kwargs["caption"].startswith("🏪 Dots kafe\n👤 Ali @ali\n💰")
        assert s.l.d["kartalar"][str(MIJOZ)]["nomi"] == "Dots kafe"
        q = AsyncMock(); q.message = N(chat=N(id=-7), message_id=500); q.from_user = N(id=6, first_name="Komil")
        n = len(mijoz(s))
        s.l.d["cheklar"]["-7:500"]["shubha"] = "natija kutilmoqda"
        await s.l.chek_tushdi(N(callback_query=q), s.c)
        assert len(mijoz(s)) == n and q.answer.call_args.kwargs["show_alert"]
        for _ in range(2):
            await s.l.chek_tushdi(N(callback_query=q), s.c)
        assert len(mijoz(s)) == n + 1 and "qabul qilindi" in mijoz(s)[-1].args[1]
        # menejer qo'lda tashlagan chekni bot takrorlamaydi, sinov mijoziniki guruhga tushmaydi
        await s.l.ichki_guruh(N(chat=N(id=-7), migrate_to_chat_id=None, photo=[rasm("b")], document=None), s.c)
        for uid in ("b", "d"):
            s.l.d["sinov_mijoz"] = [MIJOZ] if uid == "d" else []
            s.ai.navbat = [dict(holat="zakaz_emas", javob="", cheklar=[chek], zakaz=z(mahsulotlar=[]))]
            await s.l.xabar(m(None, photo=[rasm(uid)]), s.c); await asyncio.sleep(.1)
        assert s.bot.send_photo.call_count == 2 and s.bot.send_photo.call_args.args == (ADMIN, "Fd") and s.bot.send_photo.call_args.kwargs["message_thread_id"] is None
    yur(f)


def test_prays_rasmi(s):
    async def f():
        async def sora(matn="narxlarni tashlang"):
            s.ai.navbat = [dict(holat="zakaz_emas", javob="Umumiy prays shu. [[PRAYS]]", zakaz=z(mahsulotlar=[]))]
            await s.l.xabar(m(matn), s.c); await asyncio.sleep(.1)
        await sora()  # rasm hali yo'q: belgi mijozga ko'rinmaydi
        assert "Prays rasmi: yoq" in str(s.ai.sorov[0]) and not s.bot.send_photo.called and "PRAYS" not in mijoz(s)[0].args[1]
        r = AsyncMock(); r.get_file.return_value.download_as_bytearray.return_value = bytearray(b"rasm")
        assert not await s.l.prays_ol(N(photo=[r], caption="salom")) and await s.l.prays_ol(N(photo=[r], caption="Prays", reply_text=AsyncMock()))
        n = len(mijoz(s)); await sora()
        a = s.bot.send_photo.call_args
        assert "Prays rasmi: bor" in str(s.ai.sorov[1]) and a.args == (MIJOZ, b"rasm") and a.kwargs["caption"].startswith("Umumiy prays shu.") and len(mijoz(s)) == n
        assert "[prays rasmi yuborildi]" in str(s.l.d["chatlar"])
        s.l.d["narxsiz"] = ["=Ali"]; await sora()  # tarmoqlarga prays ketmaydi
        assert "Prays rasmi: yoq" in str(s.ai.sorov[2]) and s.bot.send_photo.call_count == 1
    yur(f)


def test_rekvizit_faqat_admin_yozgani(s):
    async def f():
        await s.l.rekvizit(buyruq("/rekvizit 1111 2222 Ali"), s.c)
        s.ai.navbat = [dict(holat="zakaz_emas", javob="Mana: [[REKVIZIT]]", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m("qayerga tolay"), s.c); await asyncio.sleep(.1)
        assert "Mana: 1111 2222 Ali" in mijoz(s)[0].args[1] and "Rekvizit: bor" in str(s.ai.sorov[0]) and "1111" not in str(s.ai.sorov[0])
        assert "1111" not in str(s.l.d["chatlar"])
    yur(f)


def test_topshiriq_sotuvchilar_guruhida(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -8, {"5": "Bunyod"}
        gap = "Bunyod ertaga 10 da Dotsga tel qil"
        sorov = agent(s, [("topshiriq", dict(kimga="5", matn="Dots <filialiga> qo'ng'iroq", muddat="25.12 10:00"))], "-")
        await s.l.ichki_guruh(ichki(gap), s.c)  # sotuvchilarning o'zaro gapi AI'ga bormaydi
        assert not sorov
        x = ichki(gap, kim=ADMIN); await s.l.ichki_guruh(x, s.c)
        assert "Botga aytilgan: ehtimol" in str(sorov[0]) and not x.reply_text.called
        a = s.bot.send_message.call_args
        assert a.args[0] == -8 and "tg://user?id=5" in a.args[1] and "&lt;filialiga&gt;" in a.args[1] and "⏰ 25.12 10:00" in a.args[1]
        (k, _), = s.l.d["topshiriqlar"].items()
        q = AsyncMock(); q.message = N(chat=N(id=-8), message_id=int(k.split(":")[1])); q.from_user = N(id=6, first_name="Vali")
        await s.l.topshiriq_bajarildi(N(callback_query=q), s.c); assert s.l.d["topshiriqlar"]
        q.from_user = N(id=5, first_name="Bunyod")
        await s.l.topshiriq_bajarildi(N(callback_query=q), s.c); assert not s.l.d["topshiriqlar"]
        s.l.claude, s.ai.navbat = None, [dict(holat="savol", javob="Yetkazdim", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m("qarzim qancha"), s.c); await asyncio.sleep(.1)
        assert any(a.args[0] == -8 and "❓ Savol" in a.args[1] for a in s.bot.send_message.call_args_list) and not guruh(s)
    yur(f)


def test_shikoyat_muammolar_bolimiga(s):
    async def f():
        s.l.masul = {"mahsulot": [["61", "Xotam aka"]], "yetkazish": [["62", "Vali"], ["63", "Gani"]], "har_muammo": [["65", "Bunyod"]], "topshiriq": [["66", "Fatxulla"]]}
        assert await s.l.xodimmi(62, s.bot) and not await s.l.xodimmi(64, s.bot)
        s.l.muammo_id, s.l.topshiriq_id, s.l.d["pauza"] = 1100, -8, True
        p = AsyncMock(); p.file_size, p.mime_type, p.file_id, p.file_unique_id = 10, None, "R", "u"
        p.get_file.return_value.download_as_bytearray.return_value = bytearray(b"r")
        for sinov in (False, True):
            s.l.d["sinov_mijoz"] = [MIJOZ] if sinov else []
            s.ai.navbat = [dict(holat="shikoyat", mazmun="Donar hidlangan", muammo_turi=["mahsulot"] if not sinov else ["mahsulot", "yetkazish"], javob="Uzr", zakaz=z(mahsulotlar=[]))]
            await s.l.xabar(m(None, caption="go'sht hidlangan", photo=[p]), s.c); await asyncio.sleep(.1)
            a = [x for x in s.bot.send_message.call_args_list if "❗ Muammo" in x.args[1]][-1]
            kutilgan = (ADMIN, None) if sinov else (GURUH, 1100)
            assert (a.args[0], a.kwargs["message_thread_id"]) == kutilgan and "Donar hidlangan" in a.args[1] and "go'sht hidlangan" in a.args[1].replace("&#x27;", "'")
            assert "tg://user?id=65" in a.args[1] and "tg://user?id=66" not in a.args[1]
            assert "tg://user?id=61" in a.args[1] and ("tg://user?id=63" in a.args[1]) == sinov
            f = s.bot.send_photo.call_args
            assert f.args == (kutilgan[0], "R") and f.kwargs["message_thread_id"] == kutilgan[1]
        s.ai.navbat = [dict(holat="savol", javob="Yetkazdim", zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m("qachon keladi"), s.c); await asyncio.sleep(.1)
        assert any("❓ Savol" in a.args[1] and "tg://user?id=66" in a.args[1] and "id=65" not in a.args[1] for a in s.bot.send_message.call_args_list)
    yur(f)


def test_oldingi_zakaz_aiga_boradi(s):
    def javob(nomi, holat="yangi_zakaz"):
        return {"holat": holat, "javob": "", "mazmun": "", "zakaz": z(mahsulotlar=[{"nomi": nomi, "miqdor": "5 kg"}])}

    async def f():
        s.ai.navbat = [javob("Achchiq strips"), javob("Donar 50/50"), javob("Donar 60/40")]
        ch = None
        for i in range(3):
            await s.l.xabar(m(f"zakaz {i}"), s.c)
            await asyncio.sleep(0.15)
            ch = s.l.d["chatlar"][KALIT]
            if i == 0:
                ch["zakaz_vaqt"] = "2026-01-01T10:00:00+05:00"  # eskirgan zakaz endi joriy emas, oldingi
        savollar = [str(k["messages"][1]) for k in s.ai.sorov]
        assert "Oldingi zakaz: yoq" in savollar[0]
        assert "Joriy zakaz: yoq" in savollar[1] and "Achchiq strips" in savollar[1].split("Oldingi zakaz: ")[1]
        assert "Achchiq strips" in savollar[2].split("Oldingi zakaz: ")[1]
        assert ch["oldingi"]["mahsulotlar"][0]["nomi"] == "Donar 50/50"
    yur(f)


def test_andozali_mijoz_pauzada_ham_guruhga(s):
    async def f():
        s.l.d["pauza"], s.l.d["mavzular"] = True, {"tarmoq": 77}
        ch = dict(chat_id=-7, conn=None, ism="Tarmoq", guruh=True, tarix=[], asl="Minor 2 karobka", zakaz_vaqt="2026-12-24T16:07:00+05:00",
                  karta=dict(nomi="Tarmoq", guruhga=True, narxsiz=True, odatiy_vaqt="09:00-11:30", filiallar={"Minor": [41.3, 69.2], "Xadra": [41.4, 69.3]},
                             andoza={"Minor": "Tarmoq-4 Minor filiali\n@minor", "Xadra": "Tarmoq-1 Xadra"}),
                  zakaz=z(mijoz="Tarmoq Minor", yetkazish="25.12 09:00-11:30", mahsulotlar=[{"nomi": "Tovuq donar", "miqdor": "2 ta karobka"}]))
        s.l.d["chatlar"]["g:-7:60"] = ch
        await s.l._guruhga("g:-7:60", ch, s.bot, False)
        a = guruh(s)[0]
        assert a.args[1] == "🔵 CHIQISH SANASI: 25.12 (juma)\n📄 Yangi buyurtma №1\n\nTarmoq-4 Minor filiali\n@minor\nTovuq donar 2 ta karobka" and a.kwargs["message_thread_id"] == 77
        tugmalar = a.kwargs["reply_markup"].inline_keyboard
        assert len(tugmalar) == 1 and [x.text for x in tugmalar[0]] == ["🧭 Yandex Navigator"] and "41.3,69.2" in tugmalar[0][0].url
        ch["zakaz"]["yetkazish"] = "26.12 15:00"
        assert L.zakaz_matni(ch).startswith("🟣 CHIQISH SANASI: 26.12 (shanba) 15:00\n")
        assert s.l.chiqish({"karta": {}}) == ADMIN  # boshqalar pauzada
    yur(f)


def test_guruhda_faqat_ruxsat_berilgan_javob(s):
    async def f():
        tayyor = "Xo'p, hozir aniqlashtirib, qachon yetkazib berishimizni aytamiz."
        def ber(uid, matn):
            s.l.d["chatlar"][f"g:-7:{uid}"] = dict(chat_id=-7, conn=None, ism="Tarmoq", guruh=True, zakaz=None, kutmoqda=True, yangi_mijoz=False,
                karta=dict(nomi="Tarmoq", tayyor_javob=tayyor), tarix=[dict(kim="mijoz", matn=matn, nom="Vali", vaqt="2026-12-24T13:00:00+05:00")])
            return s.l.ishla(f"g:-7:{uid}", s.bot)
        def tarmoq(): return [a for a in s.bot.send_message.call_args_list if a.args[0] == -7]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Zakaz yuborildi", zakaz=z())]
        await ber(60, "2 karobka")
        assert not tarmoq()
        s.ai.navbat = [dict(holat="yangi_zakaz", javob=tayyor, zakaz=z())]
        await ber(61, "2 karobka bugun olib keling")
        assert tayyor in tarmoq()[0].args[1] and "⚡ Vaqtini ayting" in str(s.bot.send_message.call_args_list)
    yur(f)


def test_guruhda_zakazga_chiroyli_javob(s):
    async def f():
        x = AsyncMock(); x.text = "/ism Donarbek"; x.chat = N(id=ADMIN)
        await s.l.ism(N(effective_message=x), s.c)
        ertaga = (L.hozir() + L.timedelta(days=1)).strftime("%d.%m")
        k = dict(nomi="Tarmoq", javob_beradi=True, odatiy_vaqt="09:00-11:30", andoza={"Minor": "Tarmoq-4 Minor"})
        def ber(uid, matn):
            s.l.d["chatlar"][f"g:-7:{uid}"] = dict(chat_id=-7, conn=None, ism="Tarmoq", guruh=True, zakaz=None, kutmoqda=True, yangi_mijoz=False,
                karta=dict(k), tarix=[dict(kim="mijoz", matn=matn, nom="Vali", vaqt="2026-12-24T13:00:00+05:00")])
            return s.l.ishla(f"g:-7:{uid}", s.bot)
        def tarmoq(): return [a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == -7]
        zz = z(mijoz="Tarmoq Minor", yetkazish=ertaga + " 09:00-11:30", mahsulotlar=[{"nomi": "Tovuq donar", "miqdor": "2 ta karobka"}])
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="AI gapi", zakaz=dict(zz)) for _ in range(2)] + [
            dict(holat="yangi_zakaz", javob="", zakaz={**zz, "mijoz": ""}), dict(holat="zakaz_emas", javob="Salom", zakaz=z(mahsulotlar=[]))]
        await ber(60, "Minor 2 karobka")
        assert "qabul qilindi ✅" in tarmoq()[0] and "🚚 Ertaga, " in tarmoq()[0] and "soat 11:30 gacha" in tarmoq()[0]
        assert "AI gapi" not in tarmoq()[0] and tarmoq()[0].endswith("🤖 Donarbek")
        k["yopiq"] = [ertaga]
        await ber(61, "Minor 2 karobka")
        assert "yetkazib beramiz" not in tarmoq()[1] and "aniqlashtirib" in tarmoq()[1]
        await ber(62, "2 karobka")
        assert "qabul qilindi" not in tarmoq()[2]
        await ber(63, "salom hammaga")
        assert len(tarmoq()) == 3
    yur(f)


def test_mijoz_shabloni_ozgarishsiz_tushadi(s):
    async def f():
        s.l.d["mavzular"] = {"tarmoq": 58}
        k = dict(nomi="Tarmoq", asl_matn=True, andoza={"Novza": "Novza"}, filiallar={"Novza": [41.29, 69.22]})
        s.l.d["chatlar"]["g:-7:60"] = ch = dict(chat_id=-7, conn=None, ism="GURUH", guruh=True, zakaz=None, kutmoqda=True, yangi_mijoz=False, karta=k, tarix=[])
        def yoz(matn, vaqt):
            ch["tarix"].append(dict(kim="mijoz", matn=matn, nom="Vali", vaqt=vaqt)); ch["kutmoqda"] = True
            return s.l.ishla("g:-7:60", s.bot)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(mijoz="Tarmoq Novza")), dict(holat="yangi_zakaz", javob="", zakaz=z(mijoz="Tarmoq Novza")),
                       dict(holat="zakaz_ozgardi", javob="", zakaz=z(mijoz="Tarmoq Novza", izoh="6 kg")), dict(holat="zakaz_bekor", javob="", zakaz=z(mahsulotlar=[]))]
        await yoz("Додо 6 Новза\nДонар 4 кг", "2026-12-24T10:00:00+05:00")
        await yoz("Додо 6 Новза\nДонар 5 кг", "2026-12-24T10:10:00+05:00")
        a = guruh(s)
        assert [x.args[1].split("\n\n", 1)[1] for x in a] == ["Додо 6 Новза\nДонар 4 кг", "Додо 6 Новза\nДонар 5 кг"] and a[1].kwargs["message_thread_id"] == 58
        assert [x.text for q in a[1].kwargs["reply_markup"].inline_keyboard for x in q] == ["🧭 Yandex Navigator"]
        await yoz("(xabarini tuzatdi) Додо 6 Новза\nДонар 6 кг", "2026-12-24T10:20:00+05:00")
        assert s.bot.edit_message_text.call_args.args[0].split("\n\n", 1)[1] == "Додо 6 Новза\nДонар 6 кг"
        await yoz("Заказ отменил", "2026-12-24T10:30:00+05:00")
        assert guruh(s)[-1].args[1] == "❌ Tarmoq Novza zakazni bekor qildi"
        assert not [x for x in s.bot.send_message.call_args_list if x.args[0] == -7]
    yur(f)


def test_ai_puli_tugasa_adminga_bir_marta(s):
    async def f():
        s.ai.navbat = [RuntimeError("Your credit balance is too low")] * 2
        await s.l.xabar(m("20 kg donar"), s.c); await asyncio.sleep(.08)
        await s.l.xabar(m("30 kg donar"), s.c); await asyncio.sleep(.08)
        a = [x for x in s.bot.send_message.call_args_list if x.args[0] == ADMIN and "puli tugadi" in x.args[1]]
        assert len(a) == 1 and len(guruh(s)) == 2
    yur(f)


def test_ruscha_qabul_javobi():
    ertaga = L.hozir() + L.timedelta(days=1)
    k = dict(andoza={"Novza": "x"}, faqat_kun=True, yopiq=[], ru={"Dodo 6 Novza": "Додо 6 Новза", "Mitbol": "Митболы"})
    zz = dict(z(mijoz="Dodo 6 Novza", yetkazish=ertaga.strftime("%d.%m") + " 10:00-14:00", mahsulotlar=[{"nomi": "Mitbol", "miqdor": "40 kg"}]))
    x = L.qabul_matni(dict(zakaz=zz, karta=k, asl="Здравствуйте Додо 6 Новза Митболы 40кг"), "yangi_zakaz")
    assert "Ваш заказ принят ✅" in x and "📍 Додо 6 Новза" in x and "▫️ Митболы: 40 кг" in x and "Доставим завтра, " in x and "14:00" not in x
    assert "qabul qilindi" in L.qabul_matni(dict(zakaz=zz, karta=k, asl="Dodo 6 Novza mitbol 40 kg"), "yangi_zakaz")
    k["yopiq"] = [ertaga.strftime("%d.%m")]
    assert "уточним" in L.qabul_matni(dict(zakaz=zz, karta=k, asl="Додо 6 Новза"), "yangi_zakaz")
    zz["yetkazish"] = (L.hozir() - L.timedelta(days=3)).strftime("%d.%m")
    assert "Доставим" not in L.qabul_matni(dict(zakaz=zz, karta=dict(k, yopiq=[]), asl="Додо 6 Новза"), "yangi_zakaz")
    print(x)


def test_noaniq_zakaz_sotuvchilarga_topshiriq(s):
    async def f():
        s.l.topshiriq_id = -55
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Yuborildi", zakaz=z(shubha=True, izoh="5 yoki 50 kg", mahsulotlar=[{"nomi": "Donar", "miqdor": ""}])),
                       dict(holat="yangi_zakaz", javob="Yuborildi", zakaz=z(shubha=True, izoh="Donar nisbati aytilmagan")), RuntimeError("x")]
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Bek"}, yangi_mijoz=False)
        def top(): return [a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        await s.l.xabar(m("5 kilo"), s.c); await asyncio.sleep(.08)
        assert len(top()) == 1 and "Zakazni aniqlashtiring" in top()[0] and "5 yoki 50 kg" in top()[0]
        await s.l.xabar(m("20 kg donar"), s.c); await asyncio.sleep(.08)
        assert len(top()) == 2 and "tekshirib" in top()[1] and len(s.l.d["topshiriqlar"]) == 1  # taxmin topshiriq emas, faqat ma'lumot
        await s.l.xabar(m("salom"), s.c); await asyncio.sleep(.08)
        assert len(top()) == 3
    yur(f)


def test_guruhdagi_zakaz_lichkada_takrorlansa(s):
    async def f():
        s.l.topshiriq_id = -55
        uid = KALIT.split(":")[1]
        s.l.d["chatlar"]["g:-77:" + uid] = dict(tarix=[], zakaz=z(), zakaz_vaqt=L.hozir().isoformat(), guruh=True, chat_id=-77,
                                                karta={"nomi": "Dodo", "javob_beradi": True})
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z(izoh="to'liq yetkazing")),
                       dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "777 kg"}]))]
        await s.l.xabar(m("shu zakaz, to'liq yetkazing"), s.c); await asyncio.sleep(.08)
        joylar = [a.args[0] for a in s.bot.send_message.call_args_list]
        assert joylar.count(-55) == 1 and s.l.guruh_id not in joylar
        ch = s.l.d["chatlar"][KALIT]
        assert not ch["yangi_mijoz"] and ch["karta"]["nomi"] == "Dodo"
        assert any("guruhda qabul qilingan" in str(a) for a in s.bot.send_message.call_args_list)
        s.ai.navbat.insert(0, dict(holat="zakaz_bekor", javob="Xo'p", zakaz=z()))
        await s.l.xabar(m("bekor qiling"), s.c); await asyncio.sleep(.08)
        joylar = [a.args[0] for a in s.bot.send_message.call_args_list]
        assert joylar.count(-55) == 2 and s.l.guruh_id not in joylar  # guruhdagi zakazni odam bekor qiladi
        await s.l.xabar(m("yana 777 kg"), s.c); await asyncio.sleep(.08)
        assert s.l.guruh_id in [a.args[0] for a in s.bot.send_message.call_args_list]
    yur(f)


def test_tarmoq_muammosi_sos(s):
    async def f():
        s.l.muammo_id, s.l.d["pauza"] = 1100, True
        uid = KALIT.split(":")[1]
        s.l.d["chatlar"]["g:-77:" + uid] = dict(tarix=[], zakaz=z(mijoz="Dodo 5 Lisunova"), zakaz_vaqt=L.hozir().isoformat(), guruh=True, chat_id=-77,
                                                karta={"nomi": "Dodo Pizza", "javob_beradi": True})
        s.ai.navbat = [dict(holat="shikoyat", mazmun="Kam keldi", mijoz_gapi="kam <keldi>", muammo_turi=["yetkazish"], javob="Uzr", zakaz=z(mahsulotlar=[]))] + [
            dict(holat=h, mazmun="Kam keldi", mijoz_gapi="kam keldi", muammo_turi=["yetkazish"], javob="Uzr", zakaz=z(izoh=h)) for h in ("yangi_zakaz", "zakaz_ozgardi")]
        def soslar(): return [a for a in s.bot.send_message.call_args_list if "SOS! DODO PIZZA" in a.args[1]]
        for i, soni in enumerate((1, 2, 2)):
            await s.l.xabar(m(f"kam keldi {i}"), s.c); await asyncio.sleep(.08)
            assert len(soslar()) == soni
        a = soslar()[0]
        assert a.args[0] == GURUH and a.kwargs["message_thread_id"] == 1100 and a.args[1].startswith("<b>🆘") and "kam &lt;keldi&gt;" in a.args[1]
        assert "Dodo 5 Lisunova" in a.args[1]
        # Oddiy mijoz muammosi avvalgidek
        s.l.d["chatlar"].pop("g:-77:" + uid)
        assert not s.l.sos(s.l.d["chatlar"][KALIT], {"mazmun": "x"})
    yur(f)


def test_muammoli_zakazda_menejerlar_belgilanadi(s):
    async def f():
        s.l.topshiriq_id, s.l.masul = -55, {"har_muammo": [["5", "Bunyod"], ["6", "Fatxulla"]]}
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Bek"}, yangi_mijoz=False)
        toza, noaniq = z(), z(mahsulotlar=[{"nomi": "", "miqdor": "10 ta"}], izoh="nima 10 ta")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=toza), dict(holat="yangi_zakaz", javob="Rahmat", zakaz=noaniq),
                       dict(holat="yangi_zakaz", javob="Rahmat", mazmun="Oldingi donar kam kelgan", muammo_turi=["yetkazish"], zakaz=z(izoh="kam")), RuntimeError("x")]
        def belgi(): return [a for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        for i in range(4):
            await s.l.xabar(m(f"zakaz {i}"), s.c); await asyncio.sleep(.08)
            assert len(belgi()) == i
        assert "nima 10 ta" in belgi()[0].args[1] and "kam kelgan" in belgi()[1].args[1]
        assert "t.me/c/" in belgi()[0].args[1] and "o'qiy olmadi" in belgi()[2].args[1].replace("&#x27;", "'")
        assert len(guruh(s)) == 3 and not any("⚠️ " in a.args[1][:3] for a in guruh(s))  # zakazlar bo'limida faqat zakazlar
        # Pauzada va sinov mijozida guruhga hech narsa chiqmaydi
        s.bot.send_message.reset_mock(); s.l.d["sinov_mijoz"] = [MIJOZ]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=noaniq)]
        await s.l.xabar(m("sinov"), s.c); await asyncio.sleep(.08)
        assert not [a for a in s.bot.send_message.call_args_list if a.args[0] == GURUH]
    yur(f)


def test_zakazlar_bolimida_faqat_zakaz(s):
    """Yetkazuvchilarni chalg'itmaslik: otkaz, bekor va o'zgargan zakaz bo'limdan o'chadi, gapi 2+1 ga boradi."""
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -55, {"5": "Bunyod"}
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Bek"}, yangi_mijoz=False)
        def ichkari(): return [a.args[1].replace("&#x27;", "'") for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        def ochgan(): return [a.args[1] for a in s.bot.delete_message.call_args_list if a.args[0] == GURUH]
        ch = lambda: s.l.d["chatlar"][KALIT]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08)
        i = ch()["guruh_msg"]
        q = AsyncMock(); q.data = "lt:menejer:yoq"; q.message = N(chat=N(id=GURUH), message_id=i, message_thread_id=3, text="x"); q.from_user = N(id=5, first_name="Fatxulla")
        await s.l.tasdiq(N(callback_query=q), s.c)
        assert "Fatxulla zakazni otkaz qildi" in ichkari()[-1] and ochgan() == [i] and not ch()["zakaz"] and len(guruh(s)) == 1
        # Adashilgan bo'lsa 2+1 dagi tugma bilan qaytadi, faqat bir marta
        tugma = s.bot.send_message.call_args_list[-1].kwargs["reply_markup"].inline_keyboard[1][0].callback_data
        q = AsyncMock(); q.data, q.message = tugma, N(chat=N(id=-55), message_id=1, text="x")
        q.from_user = N(id=77, first_name="Begona"); await s.l.qaytar(N(callback_query=q), s.c); assert len(guruh(s)) == 1
        q.from_user = N(id=5, first_name="Bunyod"); await s.l.qaytar(N(callback_query=q), s.c); await s.l.qaytar(N(callback_query=q), s.c)
        assert len(guruh(s)) == 2 and ch()["zakaz"] and ch()["guruh_msg"] != i
        # Tasdiqlangan zakaz o'zgarsa: joyida tahrirlanadi, tagiga nima o'zgargani yoziladi, yangi zakaz bo'lib tushmaydi
        i, n = ch()["guruh_msg"], len(guruh(s)); await bos(s, i, "menejer:ha")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg"}])), dict(holat="zakaz_bekor", javob="", zakaz=z())]
        ch()["zakaz_vaqt"] = (__import__("lichka").hozir() - __import__("datetime").timedelta(hours=20)).isoformat()  # 18 soatdan eski bo'lsa ham
        await s.l.xabar(m("(xabarini tuzatdi) 30 kg"), s.c); await asyncio.sleep(.08)
        izoh = guruh(s)[-1]
        assert ch()["guruh_msg"] == i and len(guruh(s)) == n + 1 and izoh.kwargs["reply_to_message_id"] == i and "→ Donar 30 kg" in izoh.args[1]
        assert "30 kg" in s.bot.edit_message_text.call_args.args[0] and "qayta tasdiqlang" in ichkari()[-1] and "menejer" not in s.l.d["tasdiq"][str(i)]
        ch()["zakaz_vaqt"] = __import__("lichka").hozir().isoformat()
        i, n = ch()["guruh_msg"], len(guruh(s))
        await s.l.xabar(m("bekor"), s.c); await asyncio.sleep(.08)
        assert i in ochgan() and "bekor qildi" in ichkari()[-1] and len(guruh(s)) == n and not ch()["zakaz"]
    yur(f)


def test_menejer_yozgan_zakazga_faqat_yol_tugmasi(s, monkeypatch):
    monkeypatch.setattr(L, "YANGI_ROLLAR", ["menejer"])
    async def f():
        s.l.topshiriq_id = -55
        x = {"id": 700, "matn": "BUYURTMA\nMijoz: Bek\n10 kg", "mavzu": 9}
        await s.l.tugma_tashla(x, s.bot); assert not guruh(s) and "tugma" not in x  # lokatsiyasi yo'q: ortiqcha xabar chiqmaydi
        x["matn"] += "\nhttps://maps.google.com/?q=41.3,69.2"
        await s.l.tugma_tashla(x, s.bot)
        assert "yo'l" in guruh(s)[0].args[1] and "Tasdiq" not in str(guruh(s)[0].kwargs["reply_markup"]) and "Tasdiq" not in str(s.l.tugma(x["tugma"]))
        # Mijozi ma'lum bo'lsa tasdiq tugmasi bor, bosilgach faqat yo'l qoladi
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=z(), karta={"nomi": "Bek"}, chat_id=MIJOZ, conn="c", ism="Ali")
        await s.l.tugma_tashla(x, s.bot, KALIT); i = x["tugma"]
        assert "Tasdiq" in str(guruh(s)[1].kwargs["reply_markup"])
        q = AsyncMock(); q.data = "lt:menejer:ha"; q.message = N(chat=N(id=GURUH), message_id=i, message_thread_id=9, text="👆 Bek: tasdiqlash"); q.from_user = N(id=5, first_name="B")
        await s.l.tasdiq(N(callback_query=q), s.c)
        assert q.edit_message_text.call_args.args[0] == "👆 Bek: yo'l" and "asdiq" not in str(q.edit_message_text.call_args.kwargs["reply_markup"]) and "tasdiqlandi" in mijoz(s)[0].args[1]
    yur(f)


def test_doimiy_mijozning_odatiy_kuni(s):
    from datetime import datetime
    for vaqt, kun in (("24T23:00", "25"), ("25T02:00", "25"), ("25T09:59", "25"), ("25T10:00", "26"), ("31T15:00", "01.01")):
        assert L.odatiy_kun(datetime.fromisoformat("2026-12-" + vaqt)) == (kun if "." in kun else kun + ".12") + " 10:00 dan"

    async def f():
        for yangi, karta, bor in ((False, {"nomi": "Bek"}, True), (False, {"nomi": "Max Way", "odatiy_vaqt": "09:00-11:30"}, False), (True, {}, False)):
            s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta=karta, yangi_mijoz=yangi)
            s.ai.navbat = [dict(holat="zakaz_emas", javob="", zakaz=z(mahsulotlar=[]))]
            await s.l.xabar(m("10 kg donar"), s.c); await asyncio.sleep(.08)
            assert ("Kun aytilmasa: " in str(s.ai.sorov[-1]["messages"][-1] if isinstance(s.ai.sorov[-1], dict) else s.ai.sorov[-1])) == bor
    yur(f)


def test_pauzadagi_zakaz_keyin_ozgarsa(s):
    async def f():
        s.l.topshiriq_id, s.l.d["pauza"] = -55, True
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Bek"}, yangi_mijoz=False)
        yangi = z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg"}])
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Rahmat", zakaz=z()), dict(holat="zakaz_ozgardi", javob="Xo'p", zakaz=yangi),
                       dict(holat="zakaz_bekor", javob="Xo'p", zakaz=yangi)]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08)
        s.l.d["pauza"] = False
        await s.l.xabar(m("30 kg qiling"), s.c); await asyncio.sleep(.08)
        x = [a for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        assert len(x) == 1 and "guruhdagisini tuzating" in x[0].args[1].replace("&#x27;", "'") and not guruh(s)
        await s.l.xabar(m("bekor"), s.c); await asyncio.sleep(.08)
        x = [a.args[1].replace("&#x27;", "'") for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        assert "bekor qildi, guruhdagisini o'chiring" in x[-1] and not guruh(s)  # uni menejer qo'lda ko'chirgan
    yur(f)


def test_guruhda_dubl_zakaz_bolmaydi(s):
    mid = iter(range(500, 600))
    async def menejer(matn, javob=None, mavzu=9, tekshir=None):
        i = next(mid)
        x = N(text=matn, caption=None, message_id=i, from_user=N(is_bot=False), chat=N(id=GURUH, type="supergroup"), is_topic_message=True,
              message_thread_id=mavzu, reply_to_message=javob)
        if tekshir:
            s.ai.navbat.insert(0, tekshir)
        await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, message=x, my_chat_member=None,
                           edited_message=None, deleted_business_messages=None), s.c)
        return i

    async def f():
        s.l.mavzu_id, s.l.masul = 9, {"har_muammo": [["5", "Bunyod"]]}
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Bek"}, yangi_mijoz=False)
        def tola(): return [a for a in guruh(s) if "\n📄 Yangi" in a.args[1]]
        def belgi(): return [a.args[1] for a in guruh(s) if "id=5" in a.args[1]]
        # Menejer oldin yozgan: bot tashlamaydi, miqdor farqini aytadi
        i = await menejer("Bek 5 kg donar")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(raqam=1, aniq=True, farq="Mijoz 1 kg yozgan, menejer 5 kg yozgan", toliq=True)]
        await s.l.xabar(m("1 kg"), s.c); await asyncio.sleep(.1)
        assert not tola() and "5 kg yozgan" in belgi()[0] and guruh(s)[-1].kwargs["reply_to_message_id"] == i
        # O'sha mijozning keyingi zakazi oldingisining nusxasi deb olinmaydi (AI dan so'ralmaydi ham)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("yana 20 kg"), s.c); await asyncio.sleep(.1)
        assert len(tola()) == 1
        eski = s.l.d["chatlar"][KALIT]["guruh_msg"]
        # Bot tashlaganidan keyin menejer ham yozdi: izoh va boshqa bo'lim tegmaydi, nusxada bot o'zinikini qisqartiradi
        await menejer("bu 20 kg emas", javob=N(message_id=eski)); await menejer("Bek 20 kg", mavzu=10)
        assert s.l.d["chatlar"][KALIT]["guruh_msg"] == eski
        await menejer("Bek 20 kg donar", tekshir=dict(raqam=1, aniq=False, farq="", toliq=True))
        assert f"/{eski}" in belgi()[-1] and s.l.d["chatlar"][KALIT]["guruh_msg"] == eski
        k = s.bot.edit_message_text.call_count
        await menejer("Bek 20 kg donar", tekshir=dict(raqam=1, aniq=True, farq="", toliq=True))
        assert s.bot.edit_message_text.call_count == k and s.l.d["chatlar"][KALIT]["guruh_msg"] == eski  # shablonsiz: bot zakazi qoladi
        await menejer("📄 BUYURTMA MA'LUMOTI\n👤 Mijoz nomi: Bek\n20 kg donar", tekshir=dict(raqam=1, aniq=True, farq="", toliq=True))
        assert s.bot.edit_message_text.call_args.kwargs["message_id"] == eski and s.l.d["chatlar"][KALIT]["guruh_msg"] != eski
        # Menejer bir qismini yozmagan: bot zakazi to'liq holida va tugmasi bilan qoladi
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]; s.l.d["guruh_matn"] = []
        await s.l.xabar(m("3 filial"), s.c); await asyncio.sleep(.1)
        qoldi, n = s.l.d["chatlar"][KALIT]["guruh_msg"], s.bot.edit_message_text.call_count
        await menejer("yunusobod 100ta", tekshir=dict(raqam=1, aniq=True, toliq=False, farq="Sergeli 200 ta yozilmagan"))
        assert s.bot.edit_message_text.call_count == n and s.l.d["chatlar"][KALIT]["guruh_msg"] == qoldi and "Sergeli" in belgi()[-1]
        # Nomi boshqacha, faqat miqdori mos: zakaz yo'qolmaydi, lekin ogohlantiradi
        await menejer("Kafe 555: 300 kg")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(raqam=1, aniq=False, farq="", toliq=True)]
        await s.l.xabar(m("300 kg"), s.c); await asyncio.sleep(.1)
        assert len(tola()) == 3 and "Ehtimol" in belgi()[-1]
    yur(f)


def test_2_1_guruhida_botga_buyruq(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar, s.l.muammo_id = -8, {"5": "Bunyod"}, 1100
        s.l.d["chatlar"][KALIT] = dict(tarix=[dict(kim="mijoz", matn="qachon keladi", vaqt=L.hozir().isoformat())], zakaz=z(), zakaz_vaqt=L.hozir().isoformat(),
                                       guruh_msg=None, karta={"nomi": "Bek kafe"}, ism="Ali", chat_id=MIJOZ, conn="c")
        async def yoz(matn, *javob, **k):
            sorov = agent(s, *javob); x = ichki(matn, **k)
            await s.l.ichki_guruh(x, s.c)
            s.natija = str(sorov[1]["messages"][-1]["content"]) if len(sorov) > 1 else ""  # birinchi asbob nima qaytardi
            yoz.sorov = sorov
            return x.reply_text.call_args.args[0] if x.reply_text.call_args else None
        async def asbob(nom, /, kim=ADMIN, **y):
            sorov = agent(s, [(nom, y)], "bo'ldi")
            await s.l.ichki_guruh(ichki("Donarbek qil", kim=kim), s.c)
            return next(b["content"] for q in reversed(sorov) if q["tools"] for b in q["messages"][-1]["content"] if b["type"] == "tool_result")
        # O'zaro gap va begona odam AI'ga bormaydi, "-" javobi guruhga chiqmaydi
        assert await yoz("Bek kafega yozib qo'y") is None and await yoz("Donarbek zakazni o'chir", kim=77) is None and not yoz.sorov
        assert await yoz("Bugun havo yaxshi-ku", "-", kim=ADMIN) is None and yoz.sorov
        # Bir necha qadam: topadi, o'qiydi, javob beradi. Oldingi gaplar va mijoz ko'rinadi
        assert await yoz("Donarbek, Bek kafe nima deyapti", [("mijoz_qidir", dict(soz="bek"))], [("suhbat", dict(mijoz=KALIT))], "Qachon kelishini so'rayapti") == "Qachon kelishini so'rayapti"
        assert f"[{KALIT}] Bek kafe" in s.natija and "qachon keladi" in str(yoz.sorov[2]["messages"][-1]) and "Bugun havo" in str(yoz.sorov[0]["messages"])
        # Bot javobidan keyingi gap ismsiz ham botga bo'lishi mumkin
        assert await yoz("unga nima deymiz", "Ertaga deng") == "Ertaga deng"
        # Mijozga xabar faqat tugma bosilganda ketadi
        assert "Hali yuborilmadi" in await asbob("mijozga_yoz", mijozlar=[KALIT], matn="Ertaga 11:00 da boradi") and not mijoz(s)
        assert "xato" in await asbob("mijozga_yoz", mijozlar=[KALIT, "yoq"], matn="x") and len(s.l.d["xatlar"]) == 1
        (mid, _), = s.l.d["xatlar"].items()
        q = AsyncMock(); q.message, q.data = N(chat=N(id=-8), message_id=int(mid)), "lxat:ha"
        q.from_user = N(id=77, first_name="Begona"); await s.l.xat(N(callback_query=q), s.c); assert not mijoz(s)
        q.from_user = N(id=5, first_name="Bunyod"); await s.l.xat(N(callback_query=q), s.c); await s.l.xat(N(callback_query=q), s.c)
        assert len(mijoz(s)) == 1 and "11:00" in mijoz(s)[0].args[1] and "yuborildi" in q.edit_message_text.call_args.args[0]
        s.l.d["xatlar"]["7"] = {"kalit": KALIT, "matn": "eski"}; q.message.message_id = 7  # yangilanishdan oldingi yozuv
        await s.l.xat(N(callback_query=q), s.c); assert len(mijoz(s)) == 2
        # Zakaz: tahrir, yangi, bekor
        t = dict(tushunarli=True, narxlar=[], zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg", "narx": 0, "soni": 30}], jami=0))
        s.ai.navbat = [t, t, t]
        assert "o'zgartirildi. Donar 30 kg" in await asbob("zakaz_tahrir", mijoz=KALIT, matn="30 kg")
        # Pauza paytidagi zakaz guruhda menejerniki: bot "bajardim" demaydi
        i = str(s.l.d["chatlar"][KALIT]["guruh_msg"]); s.l.d["tasdiq"][i]["chat"] = ADMIN
        assert "o'zingiz tuzating" in await asbob("zakaz_tahrir", mijoz=KALIT, matn="30 kg")
        s.l.d["tasdiq"][i]["chat"] = GURUH
        # Qo'lda yozilgan, kuni yo'q zakaz: sotuvchi 2+1 da kunini aytsa, joyida sana va raqam qo'yiladi
        s.l.d["tasdiq"]["950"] = {"chat": GURUH, "qolda": "Kafe 5 kg", "kalit": None, "rollar": ["menejer"], "tahrir": True, "vaqt": L.hozir().isoformat()}
        assert "#950 (chiqish: matniga qarang): Kafe 5 kg" in await asbob("zakazlar", kun=2)
        s.ai.navbat.insert(0, dict(tushunarli=True, bekor=False, matn="Kafe 5 kg", sana="30.12")); n = len(guruh(s))
        assert "joyida tuzatildi" in await asbob("qolda_tahrir", raqam=950, matn="30 da chiqadi") and len(guruh(s)) == n
        assert "CHIQISH SANASI: 30.12" in s.bot.edit_message_text.call_args.args[0] and s.bot.edit_message_text.call_args.kwargs["message_id"] == 950
        assert "yo'q" in await asbob("qolda_tahrir", raqam=951, matn="x")
        n = len(guruh(s)); assert "tashlandi" in await asbob("zakaz_yangi", mijoz=KALIT, matn="30 kg") and len(guruh(s)) == n + 1
        assert "Donar 30 kg" in await asbob("zakazlar", kun=1) and "bekor" in await asbob("zakaz_bekor", mijoz=KALIT)
        assert "topilmadi" in await asbob("zakaz_bekor", mijoz=KALIT) and "id yo'q" in await asbob("zakaz_bekor", mijoz="9:9")
        # Uchalasi teng: sotuvchi ham narx, qoida, karta, e'lon qo'yadi, rahbarga xabar boradi
        n = len([a for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN])
        assert "93 000" in await asbob("narx_qoy", kim=5, nom="Bek kafe", mahsulot="Donar", narx=93000) and s.l.d["narx_royxati"]["Bek kafe"] == {"Donar": 93000}
        await asbob("qoida_qosh", kim=5, matn="Q"); await asbob("elon", kim=5, matn="1-yanvar yopiq"); await asbob("jim", kim=5, mijoz=KALIT, jim=True)
        await asbob("karta", kim=5, mijoz=KALIT, telefon="998", lokatsiya="https://maps.google.com/?q=41.3,69.2")
        ch = s.l.d["chatlar"][KALIT]
        assert s.l.d["saboqlar"][0]["tuzatish"] == "Q" and s.l.d["yangilik"] and ch["jim"] and ch["karta"]["telefon"] == "998" and ch["karta"]["lokatsiya"] == [41.3, 69.2]
        assert len([a for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN]) == n + 5
        await asbob("qoida_ochir", raqam=1); assert not s.l.d["saboqlar"]
        # Qarz: ERP nusxasidan, vaqti bilan
        assert "yuklanmagan" in await asbob("qarz")
        with open(os.path.join(s.papka, "qarz.json"), "w") as fayl:
            json.dump({"vaqt": "25.12 12:15", "mijozlar": [dict(nomi=n, tur=t, qarz=q, avans=0, sotuv=9000, tolov=0) for n, t, q in (
                ("Bek Kafe Yunusobod", "Sotuv bo'limi", 5000), ("Otabek", "Xaridor", 7000), ("Ishchi", "Xodim", 9))]}, fayl)
        assert "2 ta mijoz qarzdor, jami 12 000" in (q := await asbob("qarz")) and "25.12 12:15" in q and "Ishchi" not in q
        assert "qarz 5 000" in (q := await asbob("qarz", nom="bek kafe")) and q.index("Bek Kafe") < q.index("Otabek")
        # Odamni chaqirish, topshiriqni yopish, faqat o'z xabarini o'chirish
        await asbob("chaqir", odam="5", matn="Lochin aka chaqiryapti"); assert "tg://user?id=5" in s.bot.send_message.call_args.args[1]
        assert "sotuvchi id yo'q" in await asbob("topshiriq", matn="x", kimga="99")
        await asbob("topshiriq", matn="tel qil", kimga="5"); i = int(next(iter(s.l.d["topshiriqlar"])).split(":")[1])
        assert await asbob("topshiriq_yop", raqam=i, izoh="bekor qilindi") == "Yopildi" and not s.l.d["topshiriqlar"]
        s.bot.delete_message.reset_mock()
        assert "mening xabarim emas" in await asbob("xabarimni_ochir", raqam=70) and not s.bot.delete_message.called
        assert await asbob("xabarimni_ochir", raqam=i) == "O'chirildi" and s.bot.delete_message.call_args.args == (-8, i)
        assert "Yozildi" in await asbob("guruhga_yoz", bolim="muammolar", matn="x") and s.bot.send_message.call_args.kwargs["message_thread_id"] == 1100
        # Eslatma
        assert "Qachon" in await asbob("eslatma", matn="tel", muddat="")
        v = L.hozir() + L.timedelta(days=1)
        assert "eslataman" in await asbob("eslatma", matn="tel", muddat=v.strftime("%d.%m %H:%M")) and len(s.l.d["eslatmalar"]) == 1
        s.l.d["eslatmalar"][0]["vaqt"] = L.hozir().isoformat(); s.l.eslatmani_kut(s.l.d["eslatmalar"][0], s.bot); await asyncio.sleep(.05)
        assert not s.l.d["eslatmalar"] and "Eslatma: tel" in s.bot.send_message.call_args.args[1]
        # Xato: jim qolmaydi, nima qilib ulgurganini aytadi
        assert "⚠️" in await yoz("Donarbek salom", RuntimeError("x"))
        assert "elon" in await yoz("Donarbek e'lon", [("elon", dict(matn="A"))], RuntimeError("x"))
        assert "bajarilmadi" in await asbob("elon") and "⚠️" in await yoz("Donarbek", *[[("narxlar", {})]] * 12)
        s.l.d["buyruq_soni"]["soni"] = 999; assert "chegarasi" in await yoz("Donarbek salom", "x")
    yur(f)


def test_2_1_guruhida_lokatsiya(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -8, {"5": "Bunyod"}
        s.l.d["kartalar"] = {"44": {"nomi": "Kivi"}}
        joy = dict(location=N(latitude=41.3, longitude=69.2), forward_origin=N())
        sorov = agent(s)  # topshiriq yo'q, suhbat ham yo'q: jim, lekin nuqta eslab qolinadi
        await s.l.ichki_guruh(ichki(None, **joy), s.c)
        assert not sorov and "?q=41.3,69.2" in s.l.d["ichki_tarix"][-1]["matn"]
        s.l.d["topshiriqlar"]["-8:9"] = {"ish": "Lokatsiyasini tashlang: Kivi, Usoma"}
        link = "https://maps.google.com/?q=41.3,69.2"
        sorov = agent(s, "Bu qaysi mijozniki?", [("mijoz_qidir", {"soz": "kivi"})], [("karta", {"mijoz": "karta:44", "lokatsiya": link})],
                      [("karta", {"mijoz": "nom:Usoma aka", "lokatsiya": link}), ("karta", {"mijoz": "karta:45", "lokatsiya": link})], "Saqladim")
        x = ichki(None, **joy); await s.l.ichki_guruh(x, s.c)
        assert "qaysi" in x.reply_text.call_args.args[0]
        x = ichki("Kivi"); await s.l.ichki_guruh(x, s.c)
        assert x.reply_text.call_args.args[0] == "Saqladim" and s.l.d["kartalar"] == {"44": {"nomi": "Kivi", "lokatsiya": [41.3, 69.2]}}
        assert s.l.d["nomli"]["usomaaka"]["lokatsiya"] == [41.3, 69.2] and "karta:44" in str(sorov[2]["messages"]) and "id yo'q" in str(sorov[-1]["messages"])
    yur(f)


def test_2_1_guruhida_ovoz_va_rasm(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -8, {"5": "Bunyod"}
        for matn in ("Donorbek zakaz nechta", "Anorbek zakaz nechta", "Донарбек, zakaz nechta"):
            assert L.BOTGA.search(matn)
        # Ovozda ismi eshitilmasa ham AI o'zi hal qiladi
        s.l.ovoz = AsyncMock(return_value="(ovozli xabar) bugun nechta zakaz bor"); sorov = agent(s, "3 ta")
        x = ichki(None, voice=N()); await s.l.ichki_guruh(x, s.c)
        assert x.reply_text.call_args.args[0] == "3 ta" and "ehtimol" in str(sorov[0]["messages"])
        s.l.ovoz.return_value = L.OVOZSIZ; x = ichki(None, voice=N()); await s.l.ichki_guruh(x, s.c)
        assert "yozib yuboring" in x.reply_text.call_args.args[0] and len(sorov) == 1
        # Rasm va javob berilgan xabardagi rasm birga boradi
        def rasm(b):
            p = AsyncMock(); p.file_size, p.mime_type, p.file_id, p.file_unique_id = 10, None, "R", "u"
            p.get_file.return_value.download_as_bytearray.return_value = bytearray(b); return [p]
        sorov = agent(s, "Ko'rdim")
        await s.l.ichki_guruh(ichki(None, caption="Donarbek bu nima", photo=rasm(b"x"), reply_to_message=ichki(None, photo=rasm(b"y"))), s.c)
        assert [b["type"] for b in sorov[0]["messages"][0]["content"]] == ["text", "image", "text", "image", "text"] and not s.l.rasm
    yur(f)


def test_qolda_yozilgan_zakaz_bitta_xabarda(s, monkeypatch):
    import qolda as Q
    monkeypatch.setattr(Q, "QOLDA_KUTISH", .06); monkeypatch.setattr(Q, "QOLDA_TEZ", .02)
    s.l.topshiriq_id, s.l.sotuvchilar, s.l.mavzu_id = -55, {"5": "Bunyod"}, 9
    s.l.d["kartalar"] = {"77": {"nomi": "Moskva shaurma"}, "88": {"nomi": "Dots", "lokatsiya": [41.1, 69.1]}}
    mid = iter(range(700, 800))
    async def yoz(matn=None, geo=None, javob=None, mavzu=9, tahrir=None, kim=EGA):
        i = tahrir or next(mid)
        x = N(text=matn, caption=None, message_id=i, from_user=N(id=kim, is_bot=False, first_name="Bunyod"), chat=N(id=GURUH, type="supergroup"), is_topic_message=True,
              message_thread_id=mavzu, reply_to_message=javob and N(message_id=javob), location=geo and N(latitude=geo[0], longitude=geo[1]))
        await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, message=None if tahrir else x, my_chat_member=None,
                           edited_message=x if tahrir else None, deleted_business_messages=None), s.c)
        return i
    def ochgan(): return [a.args[1] for a in s.bot.delete_message.call_args_list]
    def yol(a): return "Navigator" in str(a.kwargs["reply_markup"])

    async def f():
        # Ketma-ket: zakaz, lokatsiya, zakaz, lokatsiya. Har biri o'z tugmasi bilan, izoh va tuzatish ham ichida
        a = await yoz("Moskva shaurma\nTovuq donar 1 ta 5 kg"); g1 = await yoz(geo=(41.31, 69.21))
        b = await yoz("Yangi kafe\n10 kg donr"); await yoz("Yangi kafe\n10 kg donar", tahrir=b); r = await yoz("Sergeli", javob=b); g2 = await yoz(geo=(41.42, 69.42))
        await asyncio.sleep(.1)
        x = guruh(s)
        assert [q.args[1].split("\n\n", 1)[1] for q in x] == ["Moskva shaurma\nTovuq donar 1 ta 5 kg", "Yangi kafe\n10 kg donar\nSergeli"] and all(q.kwargs["message_thread_id"] == 9 for q in x)
        assert "41.31" in str(x[0].kwargs["reply_markup"]) and "41.42" in str(x[1].kwargs["reply_markup"]) and "asdiq" not in str(x[0].kwargs["reply_markup"])
        assert sorted(ochgan()) == [a, g1, b, r, g2] and s.l.d["kartalar"]["77"]["lokatsiya"] == [41.31, 69.21]
        # Gap, sana va boshqa bo'limga tegilmaydi
        for gap, mavzu in (("Ok", 9), ("26.12.2026", 9), ("Dodo 20 kg", 10)):
            await yoz(gap, mavzu=mavzu)
        await yoz(geo=(1, 1), kim=66); await asyncio.sleep(.1)
        assert len(guruh(s)) == 2 and len(ochgan()) == 5
        # Bazadagi joy, keyin kelgan lokatsiya va kim yozgani
        await yoz("Dots\n5 kg", kim=5); await yoz("Nomsiz 3 kg", kim=5); await asyncio.sleep(.1)
        x = guruh(s)[2:]
        assert yol(x[0]) and not yol(x[1]) and x[1].args[1].split("\n\n", 1)[1] == "Nomsiz 3 kg\n✍️ Bunyod"
        g = await yoz(geo=(41.5, 69.5), kim=5)  # joyi noma'lum yagona zakazga
        assert "41.5" in str(s.bot.edit_message_reply_markup.call_args) and ochgan()[-1] == g and not s.bot.send_location.called
        # Uchta zakaz, keyin lokatsiya: taxmin qilinmaydi, 2+1 da so'raladi
        for i in range(3):
            await yoz(f"Kafe{i} {i + 2} kg")
        n = len(ochgan()); g = await yoz(geo=(41.6, 69.6)); await asyncio.sleep(.8)
        t = s.bot.send_location.call_args.kwargs["reply_markup"].inline_keyboard
        assert s.bot.send_location.call_args.args == (-55, 41.6, 69.6) and [q[0].text for q in t] == ["📍 Kafe0 2 kg", "📍 Kafe1 3 kg", "📍 Kafe2 4 kg", "Hech biriniki emas"] and g not in ochgan()
        q = AsyncMock(); q.data, q.message = t[1][0].callback_data, N(chat=N(id=-55), message_id=1)
        q.from_user = N(id=99); await s.l.qolda_geo_tanla(N(callback_query=q), s.c); assert g not in ochgan()
        q.from_user = N(id=5); await s.l.qolda_geo_tanla(N(callback_query=q), s.c)
        i = int(t[1][0].callback_data.split(":")[2])
        assert ochgan()[-1] == g and s.l.d["tasdiq"][str(i)]["joy"] == {"nuqta": [41.6, 69.6]} and len(ochgan()) == n + 4
        # ✏️ faqat aytilgan joyni o'zgartiradi, bekor qilsa o'chadi
        s.l.d["menejerlar"] = [5]
        q = AsyncMock(); q.message, q.from_user = N(chat=N(id=GURUH), message_id=i, message_thread_id=9), N(id=5, first_name="Bunyod")
        for javob in (dict(tushunarli=True, bekor=False, matn="Kafe1 7 kg"), dict(tushunarli=True, bekor=True, matn="")):
            await s.l.tahrir_sora(N(callback_query=q), s.c); savol = int(next(reversed(s.l.d["tahrir"])))
            s.ai.navbat = [javob]; w = ichki("7 kg", chat=N(id=GURUH), sender_chat=None, reply_to_message=N(message_id=savol)); await s.l.tahrirla(w, s.bot)
        assert s.bot.edit_message_text.call_args.args[0].split("\n\n", 1)[1] == "Kafe1 7 kg" and i in ochgan()
        # Bekor qilingani 2+1 dan qaytadi
        tugma = s.bot.send_message.call_args.kwargs["reply_markup"].inline_keyboard[1][0].callback_data
        q = AsyncMock(); q.data, q.message, q.from_user = tugma, N(chat=N(id=-55), message_id=1, text="x"), N(id=5, first_name="Bunyod")
        await s.l.qaytar(N(callback_query=q), s.c)
        assert guruh(s)[-1].args[1].split("\n\n", 1)[1] == "Kafe1 7 kg" and "41.6" in str(guruh(s)[-1].kwargs["reply_markup"])
        # Joyi noma'lum zakazdan keyin bazadagi mijoz va uning lokatsiyasi: birinchisiga yopishmaydi
        s.bot.send_location.reset_mock(); s.l.d["tasdiq"] = {}
        await yoz("Nomsiz2 4 kg"); await yoz("Dots\n6 kg"); g = await yoz(geo=(41.1001, 69.1001)); await asyncio.sleep(.1)
        joy = {t["qolda"]: t["joy"] for t in s.l.d["tasdiq"].values()}
        assert joy == {"Nomsiz2 4 kg": None, "Dots\n6 kg": {"nuqta": [41.1001, 69.1001]}} and s.l.d["kartalar"]["88"]["lokatsiya"] == [41.1, 69.1]
        await yoz("Nomsiz3 4 kg"); await yoz("Dots\n7 kg"); g = await yoz(geo=(41.9, 69.9)); await asyncio.sleep(.3)
        assert s.bot.send_location.called and g not in ochgan()
        # Savol zakaz emas, davomi zakazga qo'shiladi
        await yoz("10 kg qachon chiqadi?"); await yoz("Bek 11 kg"); await yoz("Ertaga ertalab, orqa eshik"); await asyncio.sleep(.1)
        assert guruh(s)[-1].args[1].split("\n\n", 1)[1] == "Bek 11 kg\nErtaga ertalab, orqa eshik"
        # Mijoz o'zgartirsa, menejer yozgani ustidan yozilmaydi
        i = int(next(reversed(s.l.d["tasdiq"]))); s.l.d["tasdiq"][str(i)]["kalit"] = KALIT
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=z(), zakaz_vaqt=L.hozir().isoformat(), guruh_msg=i, karta={"nomi": "Bek"}, chat_id=MIJOZ, conn="c", ism="Ali")
        n = s.bot.edit_message_text.call_count
        await s.l.guruhga(KALIT, s.l.d["chatlar"][KALIT], s.bot, ozgardi=True)
        assert s.bot.edit_message_text.call_count == n and s.bot.send_message.call_args.args[0] == -55 and "orqa eshik" in s.l.d["tasdiq"][str(i)]["qolda"]
        # Xabar chiqmasa, menejer yozgani o'chmaydi
        s.bot.send_message.side_effect = L.TelegramError("x"); a = await yoz("Oxirgi 9 kg"); await asyncio.sleep(.1)
        assert a not in ochgan() and not s.l.kutayotgan
    yur(f)


def test_lokatsiya_2_1_dan_bazaga(s, monkeypatch):
    import qolda as Q
    monkeypatch.setattr(Q, "QOLDA_KUTISH", .02); monkeypatch.setattr(Q, "JOY_SORASH", .05)
    s.l.topshiriq_id, s.l.sotuvchilar, s.l.mavzu_id, s.l.kanal_id = -55, {"5": "Bunyod"}, 9, -77
    s.l.d["kanal_menyu"] = {"id": 20, "html": "📋 MENYU\n\n🏙 Toshkent\n📍 A\n\n🚚 Viloyatlar\n📍 B"}
    mid = iter(range(700, 800))
    async def yoz(matn):
        x = N(text=matn, caption=None, message_id=next(mid), from_user=N(id=EGA, is_bot=False, first_name="M"), chat=N(id=GURUH, type="supergroup"), is_topic_message=True,
              message_thread_id=9, reply_to_message=None, location=None)
        await s.l.qolda(x, s.bot); await asyncio.sleep(.15)
    def ga(chat): return [a for a in s.bot.send_message.call_args_list if a.args[0] == chat]
    def pin(a, b, **k): return ichki(None, chat=N(id=-55), location=N(latitude=a, longitude=b), **k)

    async def f():
        await yoz("Lola kafe\n5 kg donar")
        assert len(guruh(s)) == 1 and "Navigator" not in str(guruh(s)[0].kwargs["reply_markup"])  # zakaz kutmaydi
        savol = int(next(iter(s.l.d["topshiriqlar"])).split(":")[1])
        assert "Lola kafe: zakazi lokatsiyasiz" in ga(-55)[0].args[1]
        await s.l.ichki_guruh(pin(41.3, 69.25, reply_to_message=N(message_id=savol, from_user=N(id=1), text="x", caption=None)), s.c)
        assert "41.3" in str(s.bot.edit_message_reply_markup.call_args) and s.l.d["nomli"][L.sodda("Lola kafe")]["lokatsiya"] == [41.3, 69.25]
        assert ga(-77)[0].args[1] == "📍 Lola kafe" and "Navigator" in str(ga(-77)[0].kwargs["reply_markup"]) and not s.l.d["topshiriqlar"]
        menyu = s.l.d["kanal_menyu"]["html"].split("\n\n")
        assert "Lola kafe</a>" in menyu[1] and menyu[2].endswith("B")
        # Keyingi zakazda tugma darrov bor, qayta so'ralmaydi
        await yoz("Lola kafe Mirobod\n7 kg")
        assert "41.3" in str(guruh(s)[1].kwargs["reply_markup"]) and len(ga(-55)) == 1
        # Javobsiz tashlangan nuqta: kimniki ekani so'raladi. Nom emas, miqdor bo'lsa bazaga yozilmaydi
        await yoz("Gul kafe\n5 kg"); await yoz("10 kg donar")
        x = pin(39.6, 66.9); await s.l.ichki_guruh(x, s.c)
        t = x.reply_text.call_args.kwargs["reply_markup"].inline_keyboard
        assert [q[0].text for q in t] == ["Gul kafe", "10 kg donar", "Boshqa mijozniki"]
        q = AsyncMock(); q.data, q.message, q.from_user = t[0][0].callback_data, N(chat=N(id=-55), message_id=1), N(id=5, first_name="Bunyod")
        await s.l.ichki_joy_tanla(N(callback_query=q), s.c); await s.l.ichki_joy_tanla(N(callback_query=q), s.c)
        assert s.l.d["nomli"][L.sodda("Gul kafe")]["lokatsiya"] == [39.6, 66.9] and len(ga(-77)) == 2 and "Gul kafe" in s.l.d["kanal_menyu"]["html"].split("\n\n")[2]
        i = int(next(iter(s.l.d["topshiriqlar"])).split(":")[1])
        await s.l.ichki_guruh(pin(41.1, 69.2, reply_to_message=N(message_id=i, from_user=N(id=1), text="x", caption=None)), s.c)
        assert len(ga(-77)) == 2 and len(s.l.d["nomli"]) == 2 and "41.1" in str(s.bot.edit_message_reply_markup.call_args)
    yur(f)


def test_tarmoq_filiallari_hamkor_forwardidan(s, monkeypatch):
    monkeypatch.setattr(L, "KECHIK_SOAT", (0, 0))
    def fw(kim=77, **k):
        return m(k.pop("matn", None), forward_origin=N(sender_user=N(id=kim)), **k)
    def rasm(izoh):
        fayl = N(file_id="x", file_unique_id="x", file_size=10, get_file=AsyncMock(return_value=N(download_as_bytearray=AsyncMock(return_value=b"1"))))
        return dict(caption=izoh, photo=[fayl])
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -55, {"5": "Bunyod"}
        s.bot.get_chat_member.return_value = N(status="member")
        s.l.d["mavzular"] = {"tarmoq": 8122}
        fil = lambda n, soz, x: {"nomi": f"Tarmoq-{n}", "sozlar": soz, "telefon": f"+99890000000{n}", "lokatsiya": [41.3, 69 + x]}
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Hamkor", "faqat_zakaz": True, "qabul_javobi": "Qabul", "tarmoq": {
            "nomi": "Tarmoq", "kimdan": [77], "mahsulot": "Donar", "filiallar": [fil(1, ["ц1"], .1), fil(2, ["ц6", "ц5"], .2), fil(3, ["Юнусобод"], .3)]}}}
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Xo'p", zakaz=z(mijoz="Hamkor")) for _ in range(2)]
        await s.l.xabar(fw(**rasm("ц1")), s.c); await s.l.xabar(fw(**rasm("Юнусабад")), s.c); await asyncio.sleep(.2)
        g = guruh(s)
        assert len(g) == 2 and {x.args[1].split("\n")[3] for x in g} == {"Mijoz: Tarmoq-1", "Mijoz: Tarmoq-3"} and all(x.kwargs["message_thread_id"] == 8122 for x in g)
        assert "69.1" in str([x for x in g if "Tarmoq-1" in x.args[1]][0].kwargs["reply_markup"]) and not mijoz(s) and KALIT not in s.l.d["chatlar"]
        assert "bitta filiali" in str(s.ai.sorov[0]) and "DIQQAT: bu odam hamkor" not in str(s.ai.sorov[0])
        # Shu filialning ikkinchi jadvali eskisini almashtiradi
        s.ai.navbat = [dict(holat="zakaz_ozgardi", javob="", zakaz=z(yetkazish="02.01"))]
        await s.l.xabar(fw(**rasm("ц1")), s.c); await asyncio.sleep(.1)
        assert len([k for k in s.l.d["chatlar"] if "tarmoq1" in k]) == 1
        # Rahbar tasdiqlaguncha faqat uning o'ziga tushadi
        s.l.d["kartalar"][str(MIJOZ)]["tarmoq"]["sinov"] = True
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]; n = len(guruh(s))
        await s.l.xabar(fw(**rasm("ц6")), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == n and any("Tarmoq-2" in a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == ADMIN)
        s.l.d["kartalar"][str(MIJOZ)]["tarmoq"]["sinov"] = False
        # Notanish filial 2+1 ga, oddiy gap va egasiz rasm hech qayerga
        n = len(guruh(s))
        await s.l.xabar(fw(**rasm("Янги филиал")), s.c); await s.l.xabar(fw(matn="Ассалому алайкум"), s.c)
        await s.l.xabar(fw(kim=9, **rasm(None)), s.c); await asyncio.sleep(.1)
        savol = [a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == -55]
        assert len(savol) == 1 and "Янги филиал" in savol[0] and len(guruh(s)) == n
        await s.l.xabar(fw(matn="ц1 ни ертага ерталабга килсак боладими"), s.c)
        assert "yetkazish haqida yozdi: ц1 ни ертага" in [a.args[1] for a in s.bot.send_message.call_args_list if a.args[0] == -55][-1]
        # Matnli ro'yxat filiallarga bo'linadi, hamkorning o'z zakazi avvalgidek
        t = s.l.d["kartalar"][str(MIJOZ)]["tarmoq"]
        assert [(a["nomi"], b) for a, b in s.l.tarmoq_matni(t, "Донар мясо\n\nЦ6 - 50кг\nЮнусобод - 40кг")] == [("Tarmoq-2", "Донар мясо - 50кг"), ("Tarmoq-3", "Донар мясо - 40кг")]
        assert s.l.tarmoq_matni(t, "ц5\nДонар гушт - 50кг")[0][1] == "Донар гушт - 50кг" and s.l.tarmoq_matni(t, "ц1 - 5кг")[0][1] == "Donar - 5кг"
        assert s.l.filiali(t, "Юнусобод 2") is None and s.l.filiali(t, "ц2") is None and s.l.filiali(t, "Чимган") is None
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(fw(kim=9, matn="Tovuq 200 kg"), s.c); await asyncio.sleep(.1)
        assert "Hamkor" in guruh(s)[-1].args[1] and len(mijoz(s)) == 1
    yur(f)


def test_tarmoq_zakazlariga_bitta_javob(s, monkeypatch):
    monkeypatch.setattr(L, "TARMOQ_JAVOB", .25)
    async def f():
        s.bot.get_chat_member.return_value = N(status="member")
        s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Hamkor", "faqat_zakaz": True, "qabul_javobi": "Hamkor zakazi qabul", "tarmoq": {
            "nomi": "Tarmoq", "kimdan": [77], "mahsulot": "Donar", "qabul_javobi": "Tarmoq qabul qilindi: [filiallar]",
            "filiallar": [{"nomi": "Tarmoq-1 Ц1", "sozlar": ["ц1"]}, {"nomi": "Tarmoq-6 (ЖК)", "sozlar": ["ц6"]}]}}}
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Xo'p", zakaz=z()) for _ in range(2)]
        await s.l.xabar(m("ц1 - 5кг\nц6 - 7кг", forward_origin=N(sender_user=N(id=77))), s.c); await asyncio.sleep(.15)
        assert len(guruh(s)) == 2 and not mijoz(s)
        await asyncio.sleep(.35)
        assert len(mijoz(s)) == 1 and "Tarmoq qabul qilindi: ц1, ц6" in str(mijoz(s)[0])
        # Bot o'chib yonsa ham aytilmagan javob yo'qolmaydi, aytilgani takrorlanmaydi
        await s.l.davom(N(bot=s.bot)); await asyncio.sleep(.3); assert len(mijoz(s)) == 1
        s.l.d["chatlar"][KALIT + "-" + L.sodda("Tarmoq-1 Ц1")]["aytilmagan"] = True
        await s.l.davom(N(bot=s.bot)); await asyncio.sleep(.35); assert len(mijoz(s)) == 2
    yur(f)


def test_kuniga_bitta_salom(s):
    async def f():
        s.ai.navbat = [dict(holat="zakaz_emas", javob="Rahmat sizga", zakaz=z()), dict(holat="zakaz_emas", javob="Assalomu alaykum! Marhamat", zakaz=z())]
        await s.l.xabar(m("Assalomu alaykum"), s.c); await asyncio.sleep(.1)
        await s.l.xabar(m("yaxshi"), s.c); await asyncio.sleep(.1)
        q = [a.args[1] for a in mijoz(s)]
        assert q[0].startswith("Va alaykum assalom! Yaxshimisiz?\n\nRahmat sizga") and q[1].startswith("Marhamat") and all("🤖" in x for x in q)
        assert "Salom: kerak" in str(s.ai.sorov[0]) and "Salom: berilgan" in str(s.ai.sorov[1])
        # Ertasi kuni yana bitta
        ch = s.l.d["chatlar"][KALIT]
        for x in ch["tarix"]:
            x["vaqt"] = "2020" + x["vaqt"][4:]
        assert s.l.salomli(ch, "✅ Zakazingiz tasdiqlandi.").startswith("Assalomu alaykum! Yaxshimisiz?\n\n✅")
        assert s.l.salomli(ch, "Assalomu alaykum! Zakazingiz qabul qilindi ✅").count("alaykum") == 1 and s.l.salomli(ch, "Assalomu alaykum, Ali aka! Bor") == "Assalomu alaykum, Ali aka! Bor"
        assert s.l.salomli(ch, "Ali aka, zakaz qabul qilindi") == "Assalomu alaykum, Ali aka! Yaxshimisiz?\n\nZakaz qabul qilindi"
        assert s.l.salomli(ch, "Ваш заказ принят").startswith("Здравствуйте!")
    yur(f)


def rahbarli(s, monkeypatch, vaqt="2026-12-28T09:12:00+05:00"):
    """Dushanba: ikkala sotuvchi ishda. 5 Bunyod shanba, 6 Fatxulla yakshanba dam oladi."""
    from datetime import datetime
    soat = N(v=datetime.fromisoformat(vaqt))
    s.l.topshiriq_id, s.l.sotuvchilar, s.l.jadval, s.l.nusxa_id = -8, {"5": "Bunyod", "6": "Fatxulla"}, {"5": 5, "6": 6}, 77
    s.l.hozir = lambda: soat.v
    def qoy(v): soat.v = datetime.fromisoformat(v)
    return qoy


def ichkida(s): return [a.args[1].replace("&#x27;", "'") for a in s.bot.send_message.call_args_list if a.args[0] == -8]


def test_davomat_video_va_jadval(s, monkeypatch):
    async def f():
        qoy = rahbarli(s, monkeypatch); s.l.ovoz = AsyncMock(return_value="[video yubordi, ovozi yo'q, bu matn hisobot emas]")
        s.l.d["topshiriqlar"]["-8:1"] = dict(ish="Giro: lokatsiya", kimga="", masul="5", vaqt="2026-12-28T08:00:00+05:00")
        v = lambda uid, ism, **k: ichki(None, uid, ism, video_note=N(file_size=1), **k)
        assert await s.l.davomat_video(v(5, "Bunyod"), s.c) and await s.l.davomat_video(v(6, "Fatxulla"), s.c)
        a, b = ichkida(s)
        assert "keldingiz: 09:12 (12 daqiqa kech)" in a and "Giro" in a and "Giro" not in b
        qoy("2026-12-28T12:00:00+05:00")
        assert not await s.l.davomat_video(v(5, "Bunyod"), s.c)  # kun o'rtasidagi video oddiy gap
        assert not await s.l.davomat_video(v(9, "Begona"), s.c)
        qoy("2026-12-28T18:30:00+05:00")
        await s.l.davomat_video(v(5, "Bunyod"), s.c)
        assert "ketdingiz: 18:30. Bugun 8 soat 18 daqiqa" in ichkida(s)[-1] and "nima qildingiz" in ichkida(s)[-1]
        await s.l.rahbar_tik(s.bot)
        assert "Fatxulla" in ichkida(s)[-1] and "Bunyod" not in ichkida(s)[-1]  # faqat ketish videosi yo'q odam
        n = len(ichkida(s)); await s.l.rahbar_tik(s.bot)
        assert len(ichkida(s)) == n
        qoy("2026-12-28T19:01:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert "Fatxulla" in ichkida(s)[-1] and "jarima" in ichkida(s)[-1] and len(ichkida(s)) == n + 1
        qoy("2026-12-28T20:31:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert "Du 28.12  09:12 18:30 8:18 12\n" in ichkida(s)[-1] + "\n" or "Du 28.12  09:12 18:30 8:18 12</pre>" in ichkida(s)[-1]
        assert "Fatxulla</b>, tashlanmagan video: 1 ta" in ichkida(s)[-1] and "Du 28.12  09:12 —     " in ichkida(s)[-1]
        assert "Bunyod: 09:12 - 18:30, 8 soat 18 daqiqa, 12 daqiqa kech keldi, 30 daqiqa ko'p ishladi" in s.l.davomat_kuni(s.l.hozir())
        assert "Jami" in s.l.davomat_davri(s.l.hozir(), 1)
    yur(f)


def test_rahbar_kun_tartibi(s, monkeypatch):
    async def f():
        qoy = rahbarli(s, monkeypatch, "2026-12-27T09:25:00+05:00")  # yakshanba: Fatxulla dam oladi
        await s.l.rahbar_tik(s.bot)
        assert len(ichkida(s)) == 2 and "Fatxulla yakshanba kuni" in ichkida(s)[0] and "Bunyod" in ichkida(s)[1] and "Fatxulla" not in ichkida(s)[1]
        qoy("2026-12-28T09:45:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert [x for x in ichkida(s) if "shu haftaga rejangiz" in x]
        lochin, bunyod = ichki("", ADMIN, "Lochin"), ichki("", 5)
        assert "faqat Lochin" in s.l.rahbar_asbobi("dam_kuni", dict(kun="2026-12-31", odam="hamma", dam=True), bunyod)
        assert s.l.rahbar_asbobi("dam_kuni", dict(kun="2026-12-31", odam="hamma", dam=True), lochin) == "Bajarildi"
        n = len(ichkida(s)); qoy("2026-12-31T09:25:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert len(ichkida(s)) == n and not s.l.ishdagilar()
        s.l.rahbar_asbobi("reja_yoz", dict(tur="kunlik reja", matn="3 ta yangi mijoz"), bunyod)
        assert "3 ta yangi mijoz" in s.l.rahbar_holati()
    yur(f)


def test_topshiriq_mijoz_egasiga_tushadi(s, monkeypatch):
    async def f():
        qoy = rahbarli(s, monkeypatch)
        s.l.d["ovozlar"] = {"900": "Fatxulla"}
        ch = dict(chat_id=900, ism="Ali", karta={}, tarix=[])
        await s.l.sotuvga(s.bot, ch, "❓ Savol")
        assert 'id=6">Fatxulla' in ichkida(s)[-1] and s.bot.send_message.call_args_list[-1].args[0] == 77  # nusxa akkauntga
        qoy("2026-12-27T10:00:00+05:00"); await s.l.sotuvga(s.bot, ch, "❓ Savol")
        assert 'id=5">Bunyod' in ichkida(s)[-1]  # egasi damda
    yur(f)


def test_rahbar_nazorati(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch, "2026-12-28T15:31:00+05:00")
        s.l.d["davomat"]["2026-12-28"] = {"5": {"keldi": "09:00"}}
        s.ai.navbat = ["<<5>>, Giro nima bo'ldi?"]
        sorov = []
        async def create(**k):
            sorov.append(k); return N(stop_reason="end_turn", content=[N(type="text", text=s.ai.navbat.pop(0))])
        s.l.claude = N(beta=N(messages=N(create=create)))
        await s.l.rahbar_tik(s.bot); await s.l.rahbar_tik(s.bot)
        assert len(sorov) == 1 and ichkida(s)[-1] == '💼 <a href="tg://user?id=5">Bunyod</a>, Giro nima bo\'ldi?'
    yur(f)


def test_ketish_videosida_aytilgan_hisobot(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch, "2026-12-28T18:05:00+05:00")
        s.l.ovoz = AsyncMock(return_value="(videodagi xabar) Bugun oltita zakaz oldim, ikkita yangi mijoz bilan gaplashdim, uch million undirdim")
        await s.l.davomat_video(ichki(None, 5, "Bunyod", video_note=N(file_size=1)), s.c)
        assert "yozib oldim" in ichkida(s)[-1] and "uch million" in s.l.rejalar_matni()
    yur(f)


def yandexli(s, monkeypatch, vaqt="2026-12-28T11:00:00+05:00"):
    qoy = rahbarli(s, monkeypatch, vaqt)
    s.l.yandex_id, s.l.mavzu_id = 25, 9
    s.l.d["ovozlar"] = {str(MIJOZ): "Fatxulla"}
    s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Jet", "telefon": "+998 90 111 22 33"}, chat_id=MIJOZ, conn="c", ism="Ali")
    return qoy


HAV = "https://delivery.yandex.uz/route/#abc-1"
JET = "Jet\n+998901112233\nDonar 50/50 1ta 5kg\n475.000\nYandex qiberish kerak"


def test_yandex_bot_zakazi(s, monkeypatch):
    async def f():
        qoy = yandexli(s, monkeypatch); ch = s.l.d["chatlar"][KALIT]
        ch.update(zakaz=z(yetkazish="28.12"), zakaz_vaqt=L.hozir().isoformat())
        await s.l.guruhga(KALIT, ch, s.bot); eski = ch["guruh_msg"]
        assert guruh(s)[-1].kwargs["message_thread_id"] == 9 and not s.l.yandex_ochiq()
        ch["zakaz"] = z(yetkazish="28.12, Yandex orqali")  # keyin Yandex bo'ldi: bo'limi almashadi
        await s.l.guruhga(KALIT, ch, s.bot, ozgardi=True); i = str(ch["guruh_msg"])
        assert guruh(s)[-1].kwargs["message_thread_id"] == 25 and s.bot.delete_message.call_args.args[1] == eski and list(s.l.yandex_ochiq()) == [i]
        n = len(ichkida(s)); await s.l.yandex_tik(s.bot); assert len(ichkida(s)) == n  # hali vaqti emas
        qoy("2026-12-28T11:31:00+05:00"); await s.l.yandex_tik(s.bot); await s.l.yandex_tik(s.bot)
        assert len(ichkida(s)) == n + 1 and "Jet: Yandex zakazi chiqdimi" in ichkida(s)[-1] and "Fatxulla" in ichkida(s)[-1]
        x = N(text=HAV, caption=None, entities=None, message_id=500, message_thread_id=25, is_topic_message=True, reply_to_message=N(message_id=int(i)))
        assert await s.l.yandex_havola(x, s.bot) and await s.l.yandex_havola(x, s.bot)
        assert len(mijoz(s)) == 1 and HAV in mijoz(s)[0].args[1] and not s.l.yandex_ochiq()
        assert "Havola keldi" in s.bot.edit_message_text.call_args.args[0] and HAV in str(s.l.tugma(i))
        assert not [k for k, t in s.l.d["topshiriqlar"].items() if "chiqdimi" in t["ish"]]
    yur(f)


def test_yandex_qolda_zakaz(s, monkeypatch):
    mid = iter(range(700, 800))
    async def yoz(matn, javob=None):
        i = next(mid)
        x = N(text=matn, caption=None, entities=None, message_id=i, from_user=N(id=EGA, is_bot=False, first_name="B"), chat=N(id=GURUH, type="supergroup"), is_topic_message=True, video_note=None,
              message_thread_id=25, reply_to_message=javob and N(message_id=javob[0], text=javob[1]), location=None)
        await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, message=x, my_chat_member=None, edited_message=None, deleted_business_messages=None), s.c)
        return i

    async def f():
        qoy = yandexli(s, monkeypatch); s.l.menejer_zakazi = AsyncMock()
        for gap in ("5 kg yetmadi, tayyor emas", "Yandex chiqib ketdimi?", "Taksi\n+998907778899\nDonar 5kg\nO'zining taksisi"):
            await yoz(gap)
        a = await yoz(JET)
        assert list(s.l.yandex_ochiq()) == [str(a)] and not guruh(s) and not s.bot.delete_message.called  # sotuvchi xabariga tegilmaydi
        assert s.l.yandex_ochiq()[str(a)]["mijoz"] == KALIT and s.l.yandex_ochiq()[str(a)]["nom"] == "Jet"
        await yoz("Yanwdex qiberish kerak", javob=(600, "Giro\n+998907770000\nDonar 5kg")); assert "600" in s.l.yandex_ochiq()
        s.l.d["chatlar"]["77:5"] = {**s.l.d["chatlar"][KALIT], "chat_id": 5, "karta": {"nomi": "Elitefood", "telefon": "+998 90 000 00 00"}}
        assert s.l.yandex_mijozi("Elite food\n+998901112233\n5 kg") is None and s.l.yandex_mijozi("Mijoz nomi: Elite food\n5 kg") == "77:5"
        await yoz(HAV)  # javobsiz tashlandi: taxmin qilinmaydi
        assert not mijoz(s) and "qaysi zakazniki" in ichkida(s)[-1]
        tugma = s.bot.send_message.call_args.kwargs["reply_markup"].inline_keyboard[0][0]
        q = AsyncMock(); q.data = tugma.callback_data; q.from_user = N(id=5, first_name="Bunyod")
        await s.l.yandex_tanla(N(callback_query=q), s.c)
        assert tugma.text == "Jet" and HAV in mijoz(s)[0].args[1] and "yuborildi" in q.edit_message_text.call_args.args[0] and list(s.l.yandex_ochiq()) == ["600"]
        # Sotuvchi havolani lichkada o'zi yuborsa, zakaz yopiladi va mijozga takror ketmaydi. Qayta yozilgani bitta hisoblanadi
        await yoz(JET); b = await yoz(JET); assert list(s.l.yandex_ochiq()) == ["600", str(b)]
        await s.l.xabar(m(HAV + "2", kim=EGA, video_note=None), s.c)
        assert list(s.l.yandex_ochiq()) == ["600"] and len(mijoz(s)) == 1
        # Lichkasi topilmagan mijoz: havolani sotuvchi yuboradi
        await yoz(HAV + "3", javob=(600, "")); assert "topilmadi" in ichkida(s)[-1] and len(mijoz(s)) == 1 and not s.l.yandex_ochiq()
        # Kechqurungi ro'yxat, "Bajarildi" bosilgani kirmaydi
        await yoz(JET); qoy("2026-12-28T17:00:00+05:00"); await s.l.yandex_tik(s.bot)
        qoy("2026-12-28T18:16:00+05:00"); await s.l.yandex_tik(s.bot); assert "Havolasi kelmagan" in ichkida(s)[-1] and "Jet" in ichkida(s)[-1]
        s.l.d["topshiriqlar"].clear(); assert not s.l.yandex_ochiq()
    yur(f)


def test_yandex_muddati(s, monkeypatch):
    qoy = yandexli(s, monkeypatch, "2026-12-28T11:00:00+05:00")
    f = lambda x: f"{s.l.yandex_muddati(x):%d.%m %H:%M}"
    assert [f("x"), f("30.12 Yandex"), f("24.12"), f("50.50 30.70")] == ["28.12 11:30", "30.12 10:30", "28.12 11:30", "28.12 11:30"]
    qoy("2026-12-31T20:00:00+05:00"); assert [f("x"), f("02.01")] == ["01.01 09:30", "02.01 10:30"]
    qoy("2026-12-28T06:00:00+05:00"); assert f("x") == "28.12 09:30"


def test_tahrir_savoli_2_1_da(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch); s.l.d["menejerlar"] = [5]
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z())]
        await s.l.xabar(m("20 kg donar"), s.c); await asyncio.sleep(.1)
        i = s.l.d["chatlar"][KALIT]["guruh_msg"]; n = len(guruh(s))
        q = AsyncMock(); q.message = N(chat=N(id=GURUH), message_id=i, message_thread_id=3); q.from_user = N(id=5, first_name="Bunyod")
        await s.l.tahrir_sora(N(callback_query=q), s.c)
        assert len(guruh(s)) == n and "nima o'zgarsin" in ichkida(s)[-1] and "id=5" in ichkida(s)[-1]
        savol = int(next(iter(s.l.d["tahrir"]))); s.l.ovoz = AsyncMock(return_value="(ovozli xabar) o'ttiz kilo")
        for x in (ichki("30 kg", reply_to_message=N(message_id=savol)), ichki(None, voice=N(file_size=1), reply_to_message=N(message_id=savol))):
            s.l.tahrir_eslab(savol, KALIT, i, -8)
            s.ai.navbat = [dict(tushunarli=True, zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg", "narx": 0, "soni": 0}]), narxlar=[])]
            with pytest.raises(L.ApplicationHandlerStop):
                await s.l.update(N(business_connection=None, business_message=None, edited_business_message=None, my_chat_member=None, message=x, edited_message=None, deleted_business_messages=None), s.c)
            await asyncio.sleep(.05)
            a = s.bot.edit_message_text.call_args
            assert a.kwargs["chat_id"] == GURUH and a.kwargs["message_id"] == i and "30 kg" in a.args[0] and "Tahrirlandi" in x.reply_text.call_args.args[0]
        assert "ttiz kilo" in str(s.ai.sorov[-1]) and len(guruh(s)) == n and not s.bot.delete_message.called
    yur(f)


def test_kechqurun_ertangi_sotuvchi_belgilanadi(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch, "2026-12-26T17:00:00+05:00")  # shanba: Bunyod dam oladi
        assert s.l.javobgar() == "6"
        rahbarli(s, monkeypatch, "2026-12-26T22:30:00+05:00")  # ertaga yakshanba: Fatxulla dam oladi
        assert s.l.javobgar() == "5"
    yur(f)


def test_chiqish_sanasi_va_kunlik_raqam(s, monkeypatch):
    from datetime import datetime
    import sana as S
    hozir = datetime.fromisoformat("2026-12-28T11:00:00+05:00")  # dushanba
    for matn, kun in (("Bek 5 kg", "29.12"), ("Bek 5 kg bugun", "28.12"), ("Bek 5 kg\nErtaga", "29.12"), ("Bek 10.800 dan 5 kg\n31.12 ga", "31.12"), ("Bek 5 kg 30-dekabr", "30.12"),
                      ("Bek\nBuyurtma sanasi: 28.12\nYetkazib berish: 02.01\n5 kg", "02.01"), ("Bek 5 kg payshanba kuni", "31.12"), ("Bek 5 kg 30 sanaga", "30.12"), ("Bek 5 kg yandex", "28.12"),
                      ("Bek 5 kg\nYetkazib berish: 31.12\nYuk 30.12 da chiqariladi", "30.12")):
        assert S.matn_kuni(matn, hozir) == kun, matn
    assert L.yetkazish_kuni("29.12 (ertaga dedi)") == "29.12"
    assert S.chiqish_qatori("02.01 11:00", hozir) == "🟣 CHIQISH SANASI: 02.01 (shanba) 11:00" and S.ajrat("oddiy matn") == {}
    assert S.ajrat("🔴 CHIQISH SANASI: 28.12\nx")["entities"][0].length == 24

    async def f():
        rahbarli(s, monkeypatch, "2026-12-28T11:00:00+05:00"); s.l.d["raqamlar"] = {}
        def ch(n, kun): return s.l.d["chatlar"].setdefault(f"c:{n}", dict(chat_id=n, conn="c", tarix=[], ism=f"K{n}", karta={}, zakaz_vaqt=f"2026-12-28T10:0{n}:00+05:00", zakaz=z(yetkazish=kun)))
        for n, kun in ((1, "30.12"), (2, "30.12 09:00"), (3, "31.12"), (4, "30.12")):
            await s.l._guruhga(f"c:{n}", ch(n, kun), s.bot, False)
        assert [a.args[1].split("\n")[1][-2:] for a in guruh(s)] == ["№1", "№2", "№1", "№3"] and guruh(s)[0].kwargs["entities"][0].type == "blockquote"
        # Kuni o'zgarsa yangi kundagi raqamni oladi, bo'shagani keyingi zakazga beriladi, qolganlari o'zgarmaydi
        ch(2, "")["zakaz"]["yetkazish"] = "31.12"
        await s.l._guruhga("c:2", ch(2, ""), s.bot, True)
        assert s.bot.edit_message_text.call_args.args[0].startswith("🟢 CHIQISH SANASI: 31.12 (payshanba)\n📄 Yangi buyurtma №2\n")
        await s.l._guruhga("c:5", ch(5, "30.12"), s.bot, False)
        assert "№2" in guruh(s)[-1].args[1] and ch(4, "")["raqam"] == 3
    yur(f)


def test_bir_zakaz_ikki_marta_tashlanmaydi(s, monkeypatch):
    import qolda as Q
    monkeypatch.setattr(Q, "QOLDA_KUTISH", .02)
    async def f():
        qoy = rahbarli(s, monkeypatch, "2026-12-26T20:16:00+05:00"); monkeypatch.setattr(L, "hozir", lambda: s.l.hozir())
        s.l.mavzu_id = 9; s.l.d["kartalar"] = {str(MIJOZ): {"nomi": "Sariq bola pizza", "faqat_zakaz": True, "narxsiz": True, "asl_nom": True}}
        zz = lambda: z(yetkazish="28.12", izoh="", mahsulotlar=[dict(nomi="Tovuq", miqdor="300 kg"), dict(nomi="Donar", miqdor="50 kg")])
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=zz())]
        await s.l.xabar(m("Tovuq 300 kg\nDonar 50 kg"), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1 and guruh(s)[0].args[1] == "🔴 CHIQISH SANASI: 28.12 (dushanba)\n📄 Yangi buyurtma №1\n\nMijoz: Sariq bola pizza\n\nTovuq 300 kg\nDonar 50 kg"
        # 29 soatdan keyin suhbatdan yana o'qilsa ham, qo'lda yana tashlansa ham bitta qoladi
        qoy("2026-12-28T01:01:00+05:00")
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=zz())]
        await s.l.xabar(m("tashladingmi"), s.c); await asyncio.sleep(.1)
        assert len(guruh(s)) == 1
        async def qolda(matn, i):
            x = N(text=matn, caption=None, message_id=i, from_user=N(id=EGA, is_bot=False, first_name="A"), chat=N(id=GURUH, type="supergroup"), is_topic_message=True, message_thread_id=9, reply_to_message=None, location=None)
            await s.l.qolda(x, s.bot); await asyncio.sleep(.08)
        await qolda("Tovuq 300 kg\nDonar 50 kg\nSariq bola pizza", 900)
        assert len(guruh(s)) == 1 and s.bot.delete_message.call_args.args == (GURUH, 900) and "guruhda bor edi" in ichkida(s)[-1]
        # Miqdori boshqa bo'lsa bu yangi zakaz, nomi oxirgi qatordan olinadi
        s.ai.navbat = [dict(raqam=0, aniq=False, toliq=False, farq="")]
        await qolda("Tovuq 200 kg\nDonar 50 kg\nSariq bola pizza", 901)
        assert len(guruh(s)) == 2 and s.l.qolda_nomi("Tovuq 200 kg\nSariq bola pizza") == "Sariq bola pizza"
    yur(f)


def test_xodimga_ovozli_javob(s, monkeypatch):
    import xodim as X
    monkeypatch.setattr(X, "XODIM_KUTISH", .02)
    async def f():
        rahbarli(s, monkeypatch); s.bot.get_chat_member.return_value = N(status="member")
        s.l.eleven, s.l.ovozlar, s.l.ayt = "k", [("Fatxulla", "F"), ("Bunyod", "B")], AsyncMock(return_value=b"ogg")
        s.l.ovoz = AsyncMock(return_value="(ovozli xabar) Bunyod Giroga narx qo'y")
        await s.l.xabar(m("salom"), s.c); await asyncio.sleep(.05)
        assert not s.ai.sorov and KALIT not in s.l.d["chatlar"]  # yoqilmaguncha xodimga javob yo'q
        s.l.d["xodimga_javob"] = True
        s.ai.navbat = [dict(kerak=True, kimga="5", mazmun="Giroga narx qo'yilsin", javob="Assalomu alaykum, Ali! Xabaringizni hozir Bunyodga yetkazaman.")]
        await s.l.xabar(m(None, voice=N(file_id="V", file_size=1)), s.c); await asyncio.sleep(.08)
        assert "id=5" in ichkida(s)[-1] and "📨 Ali: Giroga narx qo'yilsin" in ichkida(s)[-1]
        a, b = s.bot.send_voice.call_args_list
        assert a.args[:2] == (-8, "V") and b.args[0] == MIJOZ and "Bunyodga yetkazaman" in b.kwargs["caption"] and s.l.ayt.call_args.args[1] == "F"
        assert KALIT not in s.l.d["chatlar"] and "Salom: kerak" in str(s.ai.sorov[-1])
        # Rahmatga javob yo'q; odam o'zi yozayotgan bo'lsa bot jim
        s.ai.navbat = [dict(kerak=False, kimga="", mazmun="", javob="")]; n = len(ichkida(s))
        await s.l.xabar(m("rahmat"), s.c); await asyncio.sleep(.05)
        await s.l.xabar(m("ha hozir", kim=EGA), s.c); await s.l.xabar(m("yaxshi, qachon"), s.c); await asyncio.sleep(.05)
        assert len(ichkida(s)) == n and s.bot.send_voice.call_count == 2 and len(s.ai.sorov) == 2
    yur(f)


def test_kelish_videosi_tekshiriladi(s, monkeypatch, tmp_path):
    import subprocess, video as V
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=6:s=240x240:r=10", str(tmp_path / "a.mp4")], check=True)
    fayl = N(download_as_bytearray=AsyncMock(return_value=(tmp_path / "a.mp4").read_bytes()))
    async def f():
        qoy = rahbarli(s, monkeypatch, "2026-12-28T09:02:00+05:00"); s.l.eleven = "k"
        s.l.eleven_eshit = AsyncMock(return_value="Bugun yigirma sakkizinchi dekabr")
        v = lambda uid, ism: ichki(None, uid, ism, video_note=N(file_size=1, get_file=AsyncMock(return_value=fayl)))
        n = lambda **k: s.ai.navbat.append({**dict(sana="28.12", vaqt="", ofis=True, korinadi="xona"), **k})
        kun = lambda: s.l.d["davomat"]["2026-12-28"]
        n(ofis=False); assert await s.l.davomat_video(v(5, "Bunyod"), s.c)
        assert "vaqt aytilmagan, ofis ko'rinmayapti" in ichkida(s)[-1] and "28-dekabr, dushanba, soat 09:02" in ichkida(s)[-1] and "keldi" not in kun()["5"]
        assert str(s.ai.sorov[-1]).count("data:image/jpeg") == 4 and "yigirma sakkizinchi" in str(s.ai.sorov[-1])
        assert "to'liq emas (09:02)" in s.l.davomat_kuni(s.l.hozir())
        # Qayta tashlaganda birinchi videosining vaqtini aytsa ham to'g'ri: aytilgan vaqt yoziladi
        qoy("2026-12-28T09:20:00+05:00"); n(vaqt="09:01"); await s.l.davomat_video(v(5, "Bunyod"), s.c)
        assert kun()["5"]["keldi"] == "09:01" and "keldingiz: 09:01" in ichkida(s)[-1]
        # Kech kelib, erta vaqtni aytsa yozilmaydi; sana noto'g'ri bo'lsa ham
        qoy("2026-12-28T09:45:00+05:00"); n(vaqt="09:00", sana="27.12"); await s.l.davomat_video(v(6, "Fatxulla"), s.c)
        assert "sana noto'g'ri aytilgan (27.12), 09:00 deb aytilgan, video esa 09:45 da keldi" in ichkida(s)[-1] and "keldi" not in kun()["6"]
        # ffmpeg o'rnatilmagan server: Telegramning o'z rasmi ko'riladi
        monkeypatch.setattr(V.shutil, "which", lambda x: None)
        x = v(6, "Fatxulla"); x.video_note.thumbnail = N(get_file=AsyncMock(return_value=N(download_as_bytearray=AsyncMock(return_value=b"jpg"))))
        n(vaqt="09:44", ofis=False); await s.l.davomat_video(x, s.c)
        assert "yozilmadi: ofis ko'rinmayapti." in ichkida(s)[-1] and str(s.ai.sorov[-1]).count("data:image/jpeg") == 1
        # Texnik xato sotuvchiga zarar qilmaydi
        s.l.eleven_eshit.side_effect = RuntimeError; await s.l.davomat_video(v(6, "Fatxulla"), s.c)
        assert kun()["6"]["keldi"] == "09:45"
    yur(f)


def test_qayta_yoqilganda_chek_yoqolmaydi(s):
    async def f():
        s.l.xarajat_id, s.l.xarajat_mavzu = -7, 2
        s.bot.send_photo.return_value = N(message_id=500)
        s.bot.get_file.return_value.download_as_bytearray.return_value = bytearray(b"r")
        def rasm(uid):
            p = AsyncMock(); p.file_size, p.mime_type, p.file_id, p.file_unique_id = 10, None, "F" + uid, uid
            p.get_file.return_value.download_as_bytearray.return_value = bytearray(b"r"); return p
        await s.l.xabar(m(None, photo=[rasm("a")]), s.c)
        s.l.rasm.clear(); s.l.asl_fayl.clear()  # bot shu payt qayta yoqildi
        s.ai.navbat = [dict(holat="zakaz_emas", javob="Rahmat", cheklar=[dict(raqam=i, summa=i * 1000, sana="", izoh="") for i in (1, 2)], zakaz=z(mahsulotlar=[]))]
        await s.l.xabar(m(None, photo=[rasm("b")]), s.c); await asyncio.sleep(.1)
        assert [a.args[1] for a in s.bot.send_photo.call_args_list] == ["Fa", "Fb"] and s.l.d["chatlar"][KALIT]["kutgan_rasm"] == []
        assert not s.l.rasm and "Fa" in str(s.bot.get_file.call_args_list)
        # Fayl botni ikki marta to'xtatgan bo'lsa, uchinchi safar ochilmaydi
        s.l.d["chatlar"][KALIT].update(kutmoqda=True, kutgan_rasm=[dict(id="Fz", tur="application/pdf", nom="z.pdf", katta=False, asl=None, urinish=2)])
        s.bot.get_file.reset_mock(); s.ai.navbat = [dict(holat="zakaz_emas", javob="", zakaz=z(mahsulotlar=[]))]
        await s.l.ishla(KALIT, s.bot)
        assert not s.bot.get_file.called and s.l.d["chatlar"][KALIT]["kutgan_rasm"] == []
    yur(f)


def test_chek_har_xil_faylda(s):
    import io, zipfile
    from base64 import b64decode
    from fayl import bloklar, fayl_url
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as zf:
        zf.writestr("word/document.xml", "<w:p><w:t>To'lov</w:t></w:p><w:p><w:t>2 500 000 so&apos;m</w:t></w:p>")
    docx = b.getvalue()
    ich = lambda u: b64decode(u.split("base64,")[1]).decode()
    assert fayl_url(b"%PDF-1.7", "application/octet-stream", "chek").startswith("data:application/pdf")  # turi noto'g'ri yozilgan PDF
    assert fayl_url(b"\xff\xd8\xffx", "application/octet-stream", "a.bin").startswith("data:image/jpeg")
    assert "To'lov\n2 500 000 so'm" in ich(fayl_url(docx, "x", "chek.docx"))
    assert "Summa: 5000" in ich(fayl_url(b"<html><style>a{}</style><b>Summa:</b> 5000</html>", "text/html", "chek.html"))
    for x in (b"\x00\x01heic", b"PKbuzuq", b""):
        assert "Fayl nomi: chek.heic\nIchini o'qib bo'lmadi" in ich(fayl_url(x, "image/heic", "chek.heic"))

    async def f():
        s.l.xarajat_id, s.l.xarajat_mavzu = -7, 2
        sorov = []
        async def sora(qoida, savol, sxema, rasmlar=()):
            sorov.append(bloklar(rasmlar))
            return dict(holat="zakaz_emas", javob="Rahmat", mazmun="", mijoz_gapi="", muammo_turi=[], ovozli_javob="", filiallar=[], zakaz=z(mahsulotlar=[]),
                        cheklar=[dict(raqam=i, summa=i, sana="", izoh="") for i in range(1, 5)])
        s.l.sora, s.l.claude = sora, N()
        s.bot.send_document.side_effect = [N(message_id=i) for i in range(500, 510)]
        for i, (nom, tur, ichi, hajm) in enumerate((("a.pdf", "application/pdf", b"%PDF", 9), ("b", None, b"%PDF", 9), ("c.docx", "x", docx, 9), ("katta.pdf", "x", b"%PDF", 9_000_000))):
            d = AsyncMock(file_id=f"F{i}", file_unique_id=f"u{i}", file_size=hajm, mime_type=tur, file_name=nom)
            d.get_file.return_value.download_as_bytearray.return_value = bytearray(ichi)
            await s.l.xabar(m(None, document=d), s.c)
        await asyncio.sleep(.1)
        assert [a.args[:2] for a in s.bot.send_document.call_args_list] == [(-7, f"F{i}") for i in range(4)]
        assert [x["type"] for x in sorov[-1]] == ["text", "document", "text", "document", "text", "text", "text", "text"] and "katta.pdf" in str(sorov[-1])
    yur(f)


def test_2_1_da_kelgan_chek_buxgalteriyaga_tushadi(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar, s.l.xarajat_id, s.l.xarajat_mavzu = -8, {"5": "Bunyod"}, -7, 2
        s.bot.send_document.side_effect = [N(message_id=i) for i in range(500, 510)]
        def pdf(i):
            d = AsyncMock(file_id=f"F{i}", file_unique_id=f"u{i}", file_size=9, mime_type="application/pdf", file_name="chek.pdf")
            d.get_file.return_value.download_as_bytearray.return_value = bytearray(b"%PDF"); return d
        async def yoz(gap, *asboblar, **k):
            navbat = iter([*[N(stop_reason="tool_use", container=None, usage=N(input_tokens=1, cache_read_input_tokens=0, output_tokens=1),
                              content=[N(type="tool_use", id="1", name="chek_tashla", input=x)]) for x in asboblar],
                           N(stop_reason="end_turn", container=None, usage=N(input_tokens=1, cache_read_input_tokens=0, output_tokens=1), content=[N(type="text", text="ok")])])
            sorov = []
            async def create(**q): sorov.append(str(q["messages"])); return next(navbat)
            s.l.claude = N(beta=N(messages=N(create=create)))
            await s.l.ichki_guruh(ichki(gap, **k), s.c); return sorov
        # Fayl oldin (uzatilgan), gap keyin
        await s.l.ichki_guruh(ichki(None, document=pdf(1), forward_origin=N()), s.c)
        q = await yoz("Donarbek buni buxgalteriyaga tashla", dict(raqam=1, kimdan="Oybek aka", summa=7000000, sana="28.12 12:32"))
        a = s.bot.send_document.call_args
        assert a.args == (-7, "F1") and a.kwargs["caption"] == "🏪 Oybek aka\n👤 Oybek aka\n💰 7 000 000 so'm · 28.12 12:32" and "application/pdf" in q[0] and "tashlandi" in q[1]
        assert not s.l.ichki_fayl
        # O'sha chekning boshqa nusxasi ikkinchi marta tushmaydi
        q = await yoz(None, dict(raqam=1, kimdan="Oybek aka", summa=7000000, sana="28.12 12:32"), caption="Donarbek chek", document=pdf(2))
        assert s.bot.send_document.call_count == 1 and "allaqachon bor" in q[1]
        s.l.ichki_fayl = []
        q = await yoz("Donarbek chekni tashla", dict(raqam=1, kimdan="Bek"), dict(raqam=1, kimdan=" "))
        assert "fayl yo'q" in q[1] and "kimdan ekani noma'lum" in q[2]
        # Suhbat paytida izohsiz tashlangan faylga keyingi gap tegishli
        await yoz(None, document=pdf(3)); await yoz("buni ham tashla", dict(raqam=1, kimdan="Bek"))
        assert s.bot.send_document.call_args.args == (-7, "F3")
        # 10 daqiqadan eski fayl keyingi buyruqqa qo'shilmaydi
        await yoz(None, document=pdf(4)); s.l.ichki_fayl = [(v - timedelta(minutes=11), kim, x) for v, kim, x in s.l.ichki_fayl]
        q = await yoz("Donarbek chekni tashla", dict(raqam=1, kimdan="Bek"))
        assert "fayl yo'q" in q[1] and "application/pdf" not in q[0]
    yur(f)


def test_umumiy_akkauntdan_kim_yozgani(s, monkeypatch):
    async def f():
        rahbarli(s, monkeypatch, "2026-12-28T15:40:00+05:00")  # 77: Meat House akkaunti
        async def bos(data, uid, tugmalar=None):
            q = AsyncMock(); q.data, q.from_user = data, N(id=uid, first_name="HALOL")
            q.message = N(chat=N(id=-8), message_id=1, reply_markup=tugmalar)
            await s.l.topshiriq_bajarildi(N(callback_query=q), s.c); return q
        def ish(kimga=""): s.l.d["topshiriqlar"]["-8:1"] = dict(ish="Giro", html="📌 Giro", kimga=kimga, masul="5", muddat="", vaqt="2026-12-28T08:00:00+05:00")
        ish()
        q = await bos("ltop", 77)
        t = q.edit_message_reply_markup.call_args.args[0].inline_keyboard[0]
        assert [(b.text, b.callback_data) for b in t] == [("✅ Bunyod bajardi", "ltop:5"), ("✅ Fatxulla bajardi", "ltop:6")] and "-8:1" in s.l.d["topshiriqlar"]
        q = await bos("ltop:6", 77)
        assert "✅ Fatxulla (Meat House akkauntidan), " in q.edit_message_text.call_args.args[0] and "-8:1" not in s.l.d["topshiriqlar"]
        ish("5"); q = await bos("ltop:6", 77)
        assert "Bunyodning topshirig'i" in q.answer.call_args.args[0] and "-8:1" in s.l.d["topshiriqlar"]
        ish(); q = await bos("ltop:5", 6)  # o'z akkauntidan bosgan: tugmadagi ism emas, akkaunt egasi
        assert "✅ HALOL, " in q.edit_message_text.call_args.args[0]
        # Matnli buyruq
        x = ichki("Donarbek Giro bo'ldi", kim=77); ish()
        assert "Undan Bunyod yoki Fatxulla yozadi" in s.l.holat_matni(x, "x", "", True)
        assert "Bunyod yoki Fatxulla?" in await s.l.asbob_ishlat("topshiriq_yop", dict(raqam=1, izoh="bajarildi"), x, s.bot) and "-8:1" in s.l.d["topshiriqlar"]
        assert await s.l.asbob_ishlat("topshiriq_yop", dict(raqam=1, izoh="bajarildi", kim="6"), x, s.bot) == "Yopildi"
        assert "(Fatxulla (Meat House akkauntidan))" in s.bot.edit_message_text.call_args.kwargs["text"]
        await s.l.asbob_ishlat("reja_yoz", dict(tur="kunlik reja", matn="3 mijoz", kim="5"), x, s.bot)
        assert "Bunyod, kunlik reja: 3 mijoz" in s.l.rejalar_matni() and s.l.buyuradimi(77) and not s.l.buyuradimi(78)
        rahbarli(s, monkeypatch, "2026-12-28T09:05:00+05:00")
        assert await s.l.davomat_video(ichki(None, 77, "HALOL", video_note=N(file_size=1)), s.c) and "o'z akkauntingizdan" in ichkida(s)[-1]
    yur(f)


def test_guruhga_bittadan(s):
    """Tarmoqning filiallari birdan kelsa ham guruhga navbat bilan yoziladi, birining xatosi navbatni to'xtatmaydi."""
    async def f():
        ichida, eng, n = 0, 0, 0
        async def yubor(*a, **k):
            nonlocal ichida, eng, n
            ichida += 1; n += 1; eng = max(eng, ichida); bu = n
            await asyncio.sleep(.01); ichida -= 1
            if bu == 2: raise L.TelegramError("x")
            return N(message_id=bu)
        s.bot.send_message = yubor
        r = await asyncio.gather(*(s.l.guruhga_yoz(s.bot, {"chat_id": 1, "karta": {}}, f"zakaz {i}") for i in range(5)), return_exceptions=True)
        assert eng == 1 and n == 5 and sum(isinstance(x, L.TelegramError) for x in r) == 1
    yur(f)


def test_video_qayta_soraladi_va_ertalabki_tekshiruv(s, monkeypatch):
    async def f():
        qoy = rahbarli(s, monkeypatch, "2026-12-29T07:01:00+05:00"); s.l.d["rahbar"]["tanishuv"] = True
        s.l.tekshiruvchi = {None: "6", 5: "5"}
        await s.l.rahbar_tik(s.bot); await s.l.rahbar_tik(s.bot)
        assert len(ichkida(s)) == 1 and "Fatxulla" in ichkida(s)[0] and "Yangi buyurtmalar" in ichkida(s)[0]
        s.l.d["raqamlar"] = {"29.12": {"a": 1, "b": 2}}
        s.l.d["chatlar"]["x"] = dict(zakaz={"yetkazish": "29.12", "noaniq": "miqdor"}, guruh_msg=15, ism="Ali", karta={"nomi": "Jet"})
        qoy("2026-12-29T08:00:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert "Bugun chiqadigan: 2 ta" in ichkida(s)[-1] and ">Jet</a>" in ichkida(s)[-1]
        for v in ("09:20", "10:00", "11:00", "12:00"):
            n = len(ichkida(s)); qoy(f"2026-12-29T{v}:00+05:00"); await s.l.rahbar_tik(s.bot)
            assert any("kelish videongiz yo'q" in y and "Bunyod" in y and "Fatxulla" in y and ("jarima" in y) == (v >= "11:00") for y in ichkida(s)[n:])
        for v in ("18:05", "18:30", "19:00", "20:00"):  # ertalab video tashlamagandan ham ketish videosi so'raladi
            n = len(ichkida(s)); qoy(f"2026-12-29T{v}:00+05:00"); await s.l.rahbar_tik(s.bot)
            assert len(ichkida(s)) == n + 1 and "ketayotganda" in ichkida(s)[-1]
        qoy("2026-12-29T20:30:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert "Keldi-ketdi jadvali" in ichkida(s)[-1]
        n = len(ichkida(s)); qoy("2027-01-02T07:00:00+05:00"); await s.l.rahbar_tik(s.bot)  # shanba
        assert "Bunyod" in ichkida(s)[-1] and len(ichkida(s)) == n + 1
        s.l.d["dam_kunlari"]["2027-01-04"] = ["6"]; qoy("2027-01-04T07:00:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert "Bunyod" in ichkida(s)[-1]
        n = len(ichkida(s)); s.l.d["dam_kunlari"]["2027-01-05"] = ["hamma"]; qoy("2027-01-05T07:00:00+05:00"); await s.l.rahbar_tik(s.bot)
        assert len(ichkida(s)) == n
        s.l.d["davomat"] = {"2026-12-31": {"5": {"keldi": "09:44", "ketdi": "18:10"}}, "2027-01-04": {"5": {"urinish": "09:30"}}}
        print(s.l.davomat_jadvali())
    yur(f)


def test_guruhsiz_mijoz_va_ochirilgan_zakaz(s):
    """Guruhsiz mijoz zakazi faqat 2+1 ga tushadi. Guruhdagisi o'chirilgan zakaz o'zgarsa, qayta tashlanmaydi."""
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar = -8, {"5": "Bunyod"}
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, karta={"nomi": "Komil"}, yangi_mijoz=False, guruhsiz=True)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="Qabul qilindi", zakaz=z())]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08)
        assert not guruh(s) and not mijoz(s) and "guruhga tashlamadim" in ichkida(s)[-1] and "20 kg" in ichkida(s)[-1]
        s.l.d["chatlar"][KALIT].update(guruhsiz=False, zakaz=None)
        s.ai.navbat = [dict(holat="yangi_zakaz", javob="", zakaz=z()), dict(holat="zakaz_ozgardi", javob="", zakaz=z(mahsulotlar=[{"nomi": "Donar", "miqdor": "30 kg"}]))]
        await s.l.xabar(m("20 kg"), s.c); await asyncio.sleep(.08)
        n = len(guruh(s)); s.bot.edit_message_text.side_effect = BadRequest("Message to edit not found")
        await s.l.xabar(m("30 kg"), s.c); await asyncio.sleep(.08)
        assert n == 1 and len(guruh(s)) == 1 and "guruhdagisi o'chirilgan" in ichkida(s)[-1]
    yur(f)


def test_ovozli_xabar_va_guruhsiz_asbobi(s):
    async def f():
        s.l.topshiriq_id, s.l.sotuvchilar, s.l.eleven, s.l.ayt = -8, {"5": "Bunyod"}, "k", AsyncMock(return_value=b"ogg")
        s.l.d["chatlar"][KALIT] = dict(tarix=[], zakaz=None, ism="Ali", chat_id=MIJOZ)
        ish = lambda nom, x: s.l.asbob_ishlat(nom, x, ichki("x"), s.bot)
        s.bot.send_voice.return_value = N(message_id=9100)
        assert "ketdi" in await ish("ovozli_xabar", {"matn": "Salom"})
        assert s.bot.send_voice.call_args.args[0] == -8 and s.bot.send_voice.call_args.kwargs["caption"] == "Salom"
        s.l.ayt.side_effect = RuntimeError("x")
        assert "ketmadi" in await ish("ovozli_xabar", {"matn": "Salom"}) and s.bot.send_voice.call_count == 1
        await ish("guruhsiz", {"mijoz": KALIT, "guruhsiz": True})
        assert s.l.d["chatlar"][KALIT]["guruhsiz"]
    yur(f)
