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
3. Botni sotuv guruhiga qo'shing, guruhda `/id` yozing, chiqqan raqamni `.env` dagi `GURUH_ID` ga qo'ying va `docker compose up -d` ni qayta bering.
4. Admin (`bot.py` dagi `ADMIN_ID`) botga `/start` yozadi.
5. Meat House akkauntida Telegram sozlamalaridan botni chatbot sifatida ulang va javob yozishga ruxsat bering. Adminga "Ruxsat berish" tugmasi keladi, bosing.

## Qanday ishlaydi
- Mijoz yozib bo'lgach 20 soniya kutadi (`LICHKA_KUTISH`), keyin zakazni bitta xabar qilib guruhga tashlaydi.
- Mijoz telefon yoki manzilni keyin yozsa, guruhdagi xabar yangilanadi. Menejer qabul qilib bo'lgan bo'lsa, "ZAKAZ O'ZGARDI" degan yangi xabar chiqadi.
- Menejer lichkada o'zi yozsa, bot 30 daqiqa jim turadi (`MENEJER_PAUZA`), zakaz esa guruhga tushaveradi.
- AI ishlamay qolsa, mijoz yozgani o'zgarishsiz guruhga boradi.
- Lichkadagi yozishmalar zakazni tushunish uchun OpenAI'ga yuboriladi.

Testlar: `pip install pytest && python -m pytest`
