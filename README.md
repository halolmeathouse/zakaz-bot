# zakaz-bot

Halol Meat House zakaz boti:
- Meat House akkaunti lichkasiga yozilgan zakazni o'qiydi, mijozga javob beradi va sotuv guruhiga tashlaydi (`lichka.py`).
- Botning o'zida `/zakaz` orqali zakaz oladi (`bot.py`).

## Ishga tushirish
1. @BotFather: `/newbot` (yoki mavjud bot), keyin bot sozlamalarida **Secretary Mode** ni yoqing.
2. Serverda:
   ```bash
   git clone https://github.com/halolmeathouse/zakaz-bot && cd zakaz-bot
   cp .env.example .env && nano .env
   docker compose up -d --build
   ```
3. Botni sotuv guruhiga qo'shing, "Yangi buyurtmalar" mavzusida `/id` yozing, chiqqan `GURUH_ID` va `MAVZU_ID` ni `.env` ga qo'ying va `docker compose up -d` ni qayta bering.
4. Admin (`bot.py` dagi `ADMIN_ID`) botga `/start` yozadi.
5. Meat House akkauntida Telegram sozlamalaridan botni chatbot sifatida ulang va javob yozishga ruxsat bering. Adminga "Ruxsat berish" tugmasi keladi, bosing.

## Yirik mijozlar guruhlari
1. @BotFather: `/setprivacy` → bot → **Disable**. Busiz bot guruhdagi xabarlarni ko'rmaydi.
2. Botni mijoz guruhiga qo'shing (privacy o'zgarishidan oldin qo'shilgan bo'lsa, chiqarib qayta qo'shing).
3. Adminga kelgan "✅ Ha" tugmasini bosing. Ruxsatsiz guruhlardagi xabarlarga bot tegmaydi.

Sotuv guruhi a'zolari xodim hisoblanadi, qolganlar mijoz. Har filial xodimining zakazi alohida yuritiladi. Mijoz guruhida bot jim turadi; `/guruhjavob` (admin, botning o'ziga) zakazga javob yozishni yoqadi.

## Buyruqlar
- `/mijoz Do'kon nomi; manzil; telefon; doimiy izoh`: guruhda bot zakaziga reply qilib yoziladi. Bot mijozni eslab qoladi. Izoh masalan: `turini aytmasa, donar 30/70`.
- Har bir zakazda yo'l tugmalari bor: mijoz lokatsiya yuborgan bo'lsa Yandex Navigator va Yandex Go Dostavka fabrikadan (`FABRIKA`) mijozgacha tayyor yo'l ochadi (bot nuqtani keyingi zakazlar uchun eslab qoladi), bo'lmasa manzilni xaritadan qidiradi.
- Har bir zakaz tagida menejer "tasdiq" yoki "otkaz" bosadi. Tasdiqlansa, mijozga darrov xabar ketadi. Otkaz bo'lsa, mijozga menejer yozadi. (Xotam aka tasdig'i 2026-12-23 dan olib tashlangan, undan oldingi zakazlarda qoladi.)
- Zakaz tagidagi "✏️ Tahrirlash" tugmasini menejer bossa, bot nima o'zgarishini so'raydi. Oddiy gap bilan javob yozilsa ("30 kg, narxi 98 ming, ertaga 10:00"), zakaz o'sha xabarning o'zida yangilanadi. Aytilgan narx shu mijozning keyingi zakazlarida ham ishlatiladi. Mijozga xabar ketmaydi.
- Jami narx ro'yxat narxida hisoblanib "~" bilan yoziladi, kelishilgan narx bilinsa aniq chiqadi. Miqdor yoki narx noaniq bo'lsa "menejer yozadi".
- Menejer zakazni qo'lda shablonda ("Yangi buyurtma ... Mijoz: ...") yozsa, bot unga reply qilib tugmalarni o'zi qo'yadi.
- `/tikla` (admin yoki menejer): guruhda o'chib ketgan oxirgi 24 soatlik bot zakazlarini qaytaradi.
- `/qayta`: bot zakaziga reply. Zakaz yangidan tashlanadi, eskisi o'chadi.
- `/tugma`: qo'lda yozilgan zakazga reply. Bot uni tasdiq tugmalari bilan qayta tashlaydi. `/tugma 41.31,69.24` deb yozilsa, xarita tugmalari shu nuqtani ochadi.
- `/xotam`: admin Xotam akaning guruhdagi xabariga reply qiladi, shundan keyin uning tugmasini faqat u bosadi (yoki serverda `XOTAM_ID`).
- `/menejer`: admin menejerning xabariga reply qiladi. Serverda `MENEJER_ID=1,2` bilan ham beriladi. Hech kim qo'shilmasa, menejer tugmasini guruhdagi istalgan odam bosa oladi.
- `/yonalt Mijoz nomi`: kerakli mavzuning ichida yoziladi. Shu mijoz zakazlari o'sha mavzuga tushadi.
- Admin botga lokatsiya tashlab, kimniki ekanini oddiy gap bilan yozadi ("Original hot dog, Sergeli"), bot mijoz va filialni o'zi topib saqlaydi. Mijoz lichkada lokatsiya yuborib filialini aytsa ham saqlanadi. Zakazda filial nomi bo'lsa, har filialga alohida xarita tugmasi chiqadi.
- Admin botga `kartalar.json` yuborsa, doimiy mijozlar ro'yxati yuklanadi.
- `/ism Donarbek`: bot javoblari tagidagi ism (faqat admin).
- `/jim`: zakazga reply. Bu mijozga bot javob yozmaydi, zakazi tushaveradi. Qayta yozilsa, bekor bo'ladi.
- `/sinov matn`: admin botning o'ziga yozadi. Bot zakazni qanday tushunganini ko'rsatadi, guruhga hech narsa ketmaydi.
- Bot mijozga yozgan har bir javob adminga ham ovozsiz boradi. Admin o'sha xabarga reply qilib to'g'risini yozsa, bot eslab qoladi. `/saboqlar` ro'yxat, `/orgat matn` yangi qoida, `/ochir 3` o'chirish.
- `TOPSHIRIQ_ID` bor bo'lsa, zakazlar bo'limida faqat zakazlar turadi: otkaz, bekor, o'zgarish, noaniqlik va AI xatosi sotuvchilar guruhiga yoziladi, otkaz yoki bekor qilingan zakaz bo'limdan o'chadi (otkazni u yerdagi "↩️ Guruhga qaytarish" tugmasi qaytaradi).
- Menejer `MAVZU_ID` bo'limiga qo'lda zakaz yozsa (`qolda.py`), bot uni so'zma-so'z o'zi qayta tashlaydi, ketidan kelgan lokatsiyani yo'l tugmasiga aylantiradi va menejer xabarlarini o'chiradi (botga "xabarlarni o'chirish" huquqi kerak). Lokatsiya qaysi zakazniki ekani noaniq bo'lsa, sotuvchilar guruhida so'raydi.
- Lokatsiyasi yo'q zakaz ham darrov tushadi. 2 daqiqada lokatsiya kelmasa, bot uni sotuvchilar guruhida so'raydi: javob qilib tashlangan nuqta zakaz tugmasiga, mijoz bazasiga va `LOKATSIYA_KANAL` kanaliga tushadi, keyingi zakazlarda ishlatiladi.
- Prays: narx so'ragan mijozga bot `DATA_DIR/prays.jpg` rasmini yuboradi (`/narxsiz` mijozlar va guruhlarga emas). Almashtirish: admin botga rasmni "prays" deb yozib yuboradi.
- To'lov: mijoz chekni (rasm yoki PDF) yuborsa, bot uni kafe nomi, yuborgan odamning ismi, nickname'i va summasi bilan `XARAJAT_ID` guruhining `XARAJAT_MAVZU` bo'limiga tashlaydi. "✅ Pul tushdi" bosilsa, mijozga xabar boradi. Kafesi noma'lum chekka sotuvchi javob qilib nomini yozsa, bot eslab qoladi. Karta yoki hisob raqamini admin botga `/rekvizit ...` deb yozadi, AI uni ko'rmaydi.
- Sotuvchilar guruhi (`TOPSHIRIQ_ID`, `SOTUVCHILAR=id:ism,id:ism`): admin shu yerda yozgan yoki ovozda aytgan topshiriqni bot har kimga alohida "✅ Bajarildi" tugmasi bilan yozadi. Mijoz savoli ham shu yerga tushadi, shikoyati esa rasmlari bilan sotuv guruhidagi `MUAMMO_ID` mavzusiga (pauza paytida ham). `MUAMMO_MASUL="mahsulot=id:ism;yetkazish=id:ism,id:ism"`: turiga qarab kim belgilanadi, `har_muammo=` har qanday muammoda, `topshiriq=` sotuvchilar guruhidagi topshiriqda. `/topshiriqlar`: bajarilmaganlari. Shu guruhda admin va sotuvchilar botga teng huquqda istalgan ishni oddiy gap bilan buyuradi ("Donarbek, ...", ovozda yoki bot xabariga javob qilib, rasm bilan ham): Claude `yordamchi.py` dagi asboblar bilan qadamma-qadam bajaradi (suhbat o'qish, zakaz, narx, karta, qoida, e'lon, topshiriq, eslatma, internetdan qidirish). Mijozga xabar faqat "✅ Yuborish" bosilganda ketadi, sotuvchi narx yoki qoidani o'zgartirsa adminga xabar boradi. Asbobi yo'q ish adminning shaxsiy chatiga yoziladi. Buning uchun `ANTHROPIC_API_KEY` kerak.
- Kunlik hisobot (`hisobot.py`): bot papkasida ERP nusxasi (`qarz.json`, `sotuv.json`) bo'lsa, har kuni 11:00 dan keyin sotuvchilar guruhiga kechagi savdo, kim qachon olishi kerakligi (oxirgi 90 kunlik oraliq medianasi) va qarzdorlar chiqadi. Nusxa shu kuni yangilanmagan bo'lsa, admin ogohlantiriladi va hisobot yangilanishi bilan chiqadi.
- `/elon matn`: admin uchun, masalan bayramda ishlamaydigan kunlar. Bot javobda hisobga oladi.

## Qanday ishlaydi
- Mijoz yozib bo'lgach 20 soniya kutadi (`LICHKA_KUTISH`), keyin zakazni bitta xabar qilib guruhga tashlaydi.
- Mijoz telefon yoki manzilni keyin yozsa, guruhdagi xabar yangilanadi. Tasdiq yoki otkaz bosilgan bo'lsa, "BUYURTMA O'ZGARDI" degan yangi xabar chiqadi.
- Menejer lichkada o'zi yozsa, bot 30 daqiqa jim turadi (`MENEJER_PAUZA`), zakaz esa guruhga tushaveradi.
- 11:00-17:00 da mijozga darrov javob beradi, lekin zakazni guruhga tashlashdan oldin 5 daqiqa kutadi (`KECHIK_SOAT=11-17`, `KECHIK_DAQIQA=5`). Shu vaqtda menejer zakazni o'zi yozgan bo'lsa, bot tashlamaydi.
- Yangi mijozdan shu zahoti telefon, lokatsiya va do'kon nomini so'raydi, guruhdagi izohga "YANGI MIJOZ" deb yozadi.
- AI ishlamay qolsa, mijoz yozgani o'zgarishsiz guruhga boradi.
- Lichkadagi yozishmalar zakazni tushunish uchun tanlangan AI xizmatiga (Anthropic yoki OpenAI), ovozi esa ElevenLabs'ga yuboriladi, 16 xonali karta raqamlari oldin yashiriladi. Sotuv guruhi a'zolari bilan yozishmalar o'qilmaydi, boshqa shaxsiy chatlarni ulash sozlamasida chiqarib qo'ying.

Testlar: `pip install pytest && python -m pytest`

## Ubuntu serverga o'rnatish
```
curl -fsSLO https://raw.githubusercontent.com/halolmeathouse/zakaz-bot/lichka-zakaz/ornatish.sh
GURUH_ID=... MAVZU_ID=... bash ornatish.sh
```
Bot tokeni va AI kalitini serverning o'zida so'raydi. Keyingi safar `bash ornatish.sh` botni yangilaydi, `journalctl -u zakaz-bot -n 50` esa jurnalini ko'rsatadi.

## AI kaliti

Bittasi yetadi: `ANTHROPIC_API_KEY` (Claude, standart model `claude-opus-5-6`) yoki `OPENAI_API_KEY` (`gpt-6-luna`). Ovozli va videoxabarlarni `ELEVENLABS_API_KEY` bo'lsa ElevenLabs (Scribe v3), bo'lmasa OpenAI eshitadi. Ikkalasi ham bo'lmasa, bot mijozdan yozib yuborishni so'raydi. Kalitni qo'shish: `bash ornatish.sh ovoz`. Videoning ovozi va bitta kadri o'qiladi. Admin yoki menejer ovozni botning o'ziga forward qilsa, bot matnini yozib beradi. `/sinovmijoz`: admin akkaunti lichkada mijoz bo'lib sinaydi. `/ovozlijavob`: ovoz yuborgan mijozlarga ovozli javob (matni tagida), boshida faqat sinov mijoziga; ovozni `OVOZ_ID` (bir nechta bo'lsa `Ism:id,Ism:id`: har mijozga doim bitta ovoz, yangisi mijozi kam ovozga tushadi, kartadagi `ovoz` ustun), uning barqarorligi va namunaga o'xshashligini `OVOZ_SOZLAMA` (masalan `0.5,0.95`), tezligini `OVOZ_TEG` (masalan `[quick pace]`) belgilaydi. Modelni `AI_MODEL` bilan almashtirish mumkin.

## Sotuv rahbari

`ISH_JADVALI="telegram_id:dam_kuni"` (0 dushanba ... 6 yakshanba) bo'lsa, bot sotuvchilar guruhida davomat (yumaloq video: kelgan va ketgan vaqt), kunlik jadval, reja so'rash va kunlik nazoratni olib boradi, har topshiriqqa egasini belgilaydi (`rahbar.py`). `TEKSHIRUVCHI="id,kun:id"`: har kuni 7:00, 8:00 va 9:00 da zakazlarni qayta tekshirishi so'raladigan odam. `NUSXA_ID`: mijoz savoli va shikoyat nusxasi boradigan akkaunt.

## Yandex zakazlari

`YANDEX_MAVZU` (sotuv guruhidagi Yandex bo'limi raqami) bo'lsa, Yandex orqali ketadigan zakaz shu bo'limga tushadi, sotuvchi u yerga qo'lda yozgan zakazga tegilmaydi, faqat kuzatiladi (`yandex.py`). Kuryer havolasi (`delivery.yandex.../route`) zakazga javob qilib tashlansa, mijozga yuboriladi; alohida tashlansa, qaysi zakazniki ekani sotuvchilar guruhida so'raladi. Yarim soatda havola kelmasa eslatma, 18:15 da qolganlari ro'yxati chiqadi.
