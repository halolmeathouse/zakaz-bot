import asyncio
import json,os,logging
from datetime import datetime,time,timedelta
from anthropic import Anthropic
from openai import OpenAI
from telegram import Update,KeyboardButton,ReplyKeyboardMarkup,ReplyKeyboardRemove,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder,CommandHandler,MessageHandler,ConversationHandler,CallbackQueryHandler,filters

from lichka import Lichka

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logida bot tokeni chiqadi

TOKEN=os.environ["TELEGRAM_TOKEN"]
GURUH_ID=int(os.environ.get("GURUH_ID","-1004434755515"))
OPENAI_KEY=os.environ.get("OPENAI_API_KEY")
CLAUDE=bool(os.environ.get("ANTHROPIC_API_KEY"))
AI_MODEL=os.environ.get("AI_MODEL") or ("claude-opus-5-6" if CLAUDE else "gpt-6-luna")
DATA_DIR=os.environ.get("DATA_DIR",".")
MIJOZLAR_FAYL=os.path.join(DATA_DIR,"mijozlar.json")
SUHBATLAR_FAYL=os.path.join(DATA_DIR,"suhbatlar.json")
ADMIN_ID=int(os.environ.get("ADMIN_ID") or 5302636793)  # Boshqaruvchining Telegram ID si

MIJOZ_TURI,YETKAZISH_SANA,YETKAZISH_VAQT,KAFE_NOMI,MIJOZ_NOMI,MANZIL,TELEFON,TOLOV,BUYURTMA=range(9)

KOMPANIYA_MALUMOT="""
Halol Meat House — HoReCa yo'nalishida faoliyat yurituvchi O'zbekistondagi yetakchi kompaniya.
Biz fastfood kafelari, restoranlar va umumiy ovqatlanish korxonalari uchun yuqori sifatli yarim tayyor go'sht mahsulotlarini ishlab chiqaramiz va yetkazib beramiz.
2022 yildan buyon faoliyat yuritamiz.

Manzil: Toshkent shahri, Shaykhantahur tumani, Beruniy ko'chasi, 3-uy
Fabrika: Toshkent viloyati, Toshkent tumani, Iroda ko'chasi, 5-uy

Xomashyo: Go'shtning asosiy qismi Belarus va Qozog'istondan, bir qismi Hindistondan import qilinadi.

Sertifikatlar:
- ISO 22000:2019 — Oziq-ovqat xavfsizligi menejment tizimi (AVVISO CERT, UZ.SMT.04.0027.00006237, amal qilish muddati: 25.12.2028)
- Halol sertifikat — World Halal Trust, XM-09-24-49UZ, amal qilish muddati: 27.09.2027

Hamkor mijozlar: Sariq Bola Pizza, Dodo Pizza, Mission Foods, Bon Kafe va ko'plab yirik fastfood tarmoqlari.

Mahsulotlar va narxlar (so'm/kg yoki dona):
1. Donar 100% go'sht — 120,000 so'm/kg
2. Donar 90/10% go'sht — 115,000 so'm/kg
3. Donar 80/20% go'sht — 110,000 so'm/kg
4. Donar 70/30% go'sht — 105,000 so'm/kg
5. Donar 60/40% go'sht — 100,000 so'm/kg
6. Donar 50/50% go'sht — 95,000 so'm/kg
7. Donar 70/30% qiyma — 90,000 so'm/kg
8. Donar 80/20% qiyma — 85,000 so'm/kg
9. Donar 90/10% qiyma — 80,000 so'm/kg
10. Donar 100% qiyma — 75,000 so'm/kg
11. Mol go'shtidan kotlet 100gr — 9,000 so'm/dona
12. Mol go'shtidan kotlet 120gr — 10,800 so'm/dona
13. Donar tovuq go'shtidan — 65,000 so'm/kg
14. Tovuq kotleti 100gr — 5,500 so'm/dona
15. Klassik naggets — 73,000 so'm/kg
16. Achchiq naggets — 73,000 so'm/kg
17. Klassik bayts — 78,000 so'm/kg
18. Achchiq bayts — 78,000 so'm/kg
19. Klassik strips — 73,000 so'm/kg
20. Achchiq strips — 73,000 so'm/kg
21. Tovuq qanotlari — 73,000 so'm/kg
22. To'g'ralgan tovuq go'shti — 75,000 so'm/kg
23. Pepperoni kolbasa — 85,000 so'm/kg
24. To'g'ralgan kotlet — 95,000 so'm/kg
25. Tushonka — 195,000 so'm/kg
26. Dudlangan mol go'shti — 195,000 so'm/kg
27. Klap sendvich — 85,000 so'm/kg
28. Tovuq go'shti file (pishgan) — 75,000 so'm/kg
29. Donar (pishgan) — 150,000 so'm/kg

Online do'kon: @Halolmeathousebot — mahsulot rasmlari va narxlari bilan tanishib, buyurtma berish mumkin.

Yetkazib berish:
- Toshkent bo'ylab bepul
- Barcha viloyatlarga mavjud
- Viloyatlarga 100 kg va yuqori buyurtmalar bepul
- 100 kg dan kam bo'lsa narx alohida kelishiladi

To'lov usullari:
- Shartnoma asosida naqd pul
- Bank kartasi
- Click: https://housemeat.uz/tolov

Telefon: +998 95 104 01 02, +998 95 172 01 02
Telegram: @meathousebuyurtma01, @meathousebuyurtma02

Savdo menejerlari: Bunyodbek Mardiqulov, Fathulla Abdusamatov
"""

ai_client = Anthropic() if CLAUDE else OpenAI(api_key=OPENAI_KEY)

def ai_sora(qoida,savol,uzunlik):
    if CLAUDE:
        r=ai_client.beta.messages.create(model=AI_MODEL,max_tokens=4000,system=qoida,output_config={"effort":"low"},
            betas=["server-side-fallback-2026-07-01"],fallbacks="default",messages=[{"role":"user","content":savol}])
        if r.stop_reason!="end_turn":raise RuntimeError(r.stop_reason)
        return next(x.text for x in r.content if x.type=="text")
    r=ai_client.chat.completions.create(model=AI_MODEL,extra_body={"reasoning_effort":"none"},max_completion_tokens=uzunlik,
        messages=[{"role":"system","content":qoida},{"role":"user","content":savol}])
    return r.choices[0].message.content

def ml():
    if os.path.exists(MIJOZLAR_FAYL):
        with open(MIJOZLAR_FAYL,"r",encoding="utf-8") as f:return json.load(f)
    return {}

def ms(m):
    with open(MIJOZLAR_FAYL,"w",encoding="utf-8") as f:json.dump(m,f,ensure_ascii=False,indent=2)

def msa(uid,data):
    m=ml();u=str(uid)
    if u not in m:m[u]={}
    for k in["mijoz_nomi","manzil","telefon","chat_id","kafe_nomi","username"]:
        if k in data:m[u][k]=data[k]
    m[u]["oxirgi_zakaz"]=data
    if "buyurtmalar" not in m[u]:m[u]["buyurtmalar"]=[]
    m[u]["buyurtmalar"].append({"sana":datetime.now().strftime("%d.%m.%Y %H:%M"),"buyurtma":data.get("buyurtma","")})
    ms(m)

def mo(uid):return ml().get(str(uid),{})

def suhbat_saqlash(uid,username,savol,javob):
    s={}
    if os.path.exists(SUHBATLAR_FAYL):
        with open(SUHBATLAR_FAYL,"r",encoding="utf-8") as f:s=json.load(f)
    if str(uid) not in s:s[str(uid)]={"username":username,"suhbatlar":[]}
    s[str(uid)]["suhbatlar"].append({"vaqt":datetime.now().strftime("%d.%m.%Y %H:%M"),"savol":savol,"javob":javob})
    with open(SUHBATLAR_FAYL,"w",encoding="utf-8") as f:json.dump(s,f,ensure_ascii=False,indent=2)

def bugun():return datetime.now().strftime("%d.%m.%Y")
def ertaga():return (datetime.now()+timedelta(days=1)).strftime("%d.%m.%Y")

def qolip(data,user):
    un="@"+user.username if user.username else "username korsatilmagan"
    return("📋 YANGI BUYURTMA\n━━━━━━━━━━━━━━━━━━━━━━━━\n📅 Buyurtma sanasi: "+data["buyurtma_sana"]+"\n🚚 Yetkazib berish: "+data["yetkazish_sana"]+" | ⏰ "+data["yetkazish_vaqt"]+"\n━━━━━━━━━━━━━━━━━━━━━━━━\n🏪 Kafe nomi: "+data["kafe_nomi"]+"\n👤 Mijoz: "+data["mijoz_nomi"]+"\n📍 Manzil: "+data["manzil"]+"\n📞 Telefon: "+data["telefon"]+"\n━━━━━━━━━━━━━━━━━━━━━━━━\n🛒 Buyurtma tarkibi:\n"+data["buyurtma"]+"\n━━━━━━━━━━━━━━━━━━━━━━━━\n💳 Tolov turi: "+data["tolov"]+"\n━━━━━━━━━━━━━━━━━━━━━━━━\n🤖 Yuboruvchi: "+user.first_name+" ("+un+")")

async def niyat_aniqlash(matn):
    try:
        javob=await asyncio.to_thread(ai_sora,"Foydalanuvchi xabarini tahlil qiling. Agar u buyurtma bermoqchi, zakaz qoldirmoqchi, mahsulot sotib olmoqchi bo'lsa (masalan: 'buyurtma bermoqchiman', 'zakaz berish kk', 'menga goshtdan kerak', 'tovuq fille kerak edi', 'sotib olmoqchiman' va h.k.) — faqat 'HA' deb javob bering. Aks holda (oddiy savol, salomlashish, narx so'rash va h.k. bo'lsa) — faqat 'YOQ' deb javob bering. Boshqa hech narsa yozmang.",matn,16)
        return "HA" in javob.upper()
    except Exception as e:
        print(e)
        return False

async def ai_javob(savol):
    try:
        javob=await asyncio.to_thread(ai_sora,"Siz Halol Meat House kompaniyasining do'stona yordamchi botisiz. O'zbek tilida javob bering.\n\nKompaniya, mahsulotlar, narxlar, yetkazib berish yoki buyurtma haqida savol bo'lsa, quyidagi ma'lumotlardan foydalaning:\n\n"+KOMPANIYA_MALUMOT+"\n\nAgar savol kompaniyaga aloqasi bo'lmagan umumiy mavzuda bo'lsa (masalan ob-havo, umumiy bilim, maslahat va h.k.), erkin va tabiiy javob bering — bunday holatlarda menejerga yo'naltirish shart emas. Faqat kompaniyaning aniq narx yoki shartlari haqida so'ralib, javobi yuqoridagi ma'lumotlarda umuman bo'lmasa, savdo menejeri bilan bog'lanishni tavsiya qiling: +998 95 104 01 02.",savol,500)
        return javob
    except Exception as e:
        print(e)
        return "Hozircha javob berib bo'lmayapti. Iltimos, menejerimiz bilan bog'laning: +998 95 104 01 02"

async def start(u,c):
    user=u.effective_user;m=ml();uid=str(user.id)
    if uid not in m:m[uid]={}
    m[uid]["chat_id"]=u.effective_chat.id
    m[uid]["username"]="@"+user.username if user.username else user.first_name
    ms(m)
    klaviatura=ReplyKeyboardMarkup([["✅ Doimiy mijoz"],["🆕 Yangi mijoz"]],resize_keyboard=True,one_time_keyboard=True)
    await u.message.reply_text("👋 Assalomu alaykum!\n\nHalol Meat House botiga xush kelibsiz! 🥩\n\nSiz kimligingizni tanlang:",reply_markup=klaviatura)
    return MIJOZ_TURI

async def mijoz_turi(u,c):
    tanlov=u.message.text
    if tanlov=="✅ Doimiy mijoz":
        mijoz=mo(u.effective_user.id)
        if mijoz.get("mijoz_nomi"):
            c.user_data["mijoz_nomi"]=mijoz["mijoz_nomi"]
            c.user_data["manzil"]=mijoz["manzil"]
            c.user_data["telefon"]=mijoz["telefon"]
            c.user_data["kafe_nomi"]=mijoz.get("kafe_nomi","")
        c.user_data["buyurtma_sana"]=bugun()
        await u.message.reply_text("👋 Assalomu alaykum!\n\nBuyurtmangizni rasmiylashtirish boshlandi.\n\n📅 Buyurtma sanasi: "+bugun()+" ✅\n\n🚚 Yetkazib berish sanasini kiriting:\n(Masalan: "+ertaga()+")",reply_markup=ReplyKeyboardRemove())
        return YETKAZISH_SANA
    elif tanlov=="🆕 Yangi mijoz":
        c.user_data["buyurtma_sana"]=bugun()
        await u.message.reply_text("👋 Xush kelibsiz!\n\n📋 Buyurtma jarayoni boshlandi!\n\n📅 Buyurtma sanasi: "+bugun()+" ✅\n\n🚚 Yetkazib berish sanasini kiriting:\n(Masalan: "+ertaga()+")",reply_markup=ReplyKeyboardRemove())
        return YETKAZISH_SANA
    else:
        klaviatura=ReplyKeyboardMarkup([["✅ Doimiy mijoz"],["🆕 Yangi mijoz"]],resize_keyboard=True,one_time_keyboard=True)
        await u.message.reply_text("Iltimos, quyidagi tugmalardan birini tanlang:",reply_markup=klaviatura)
        return MIJOZ_TURI

async def zb(u,c):
    mijoz=mo(u.effective_user.id);m=ml();uid=str(u.effective_user.id)
    if uid not in m:m[uid]={}
    m[uid]["chat_id"]=u.effective_chat.id;ms(m)
    if mijoz.get("mijoz_nomi"):
        c.user_data["mijoz_nomi"]=mijoz["mijoz_nomi"]
        c.user_data["manzil"]=mijoz["manzil"]
        c.user_data["telefon"]=mijoz["telefon"]
        c.user_data["kafe_nomi"]=mijoz.get("kafe_nomi","")
    c.user_data["buyurtma_sana"]=bugun()
    await u.message.reply_text("📋 Buyurtma jarayoni boshlandi!\n\n📅 Buyurtma sanasi: "+bugun()+" ✅\n\n🚚 Yetkazib berish sanasini kiriting:\n(Masalan: "+ertaga()+")")
    return YETKAZISH_SANA

async def ys(u,c):
    c.user_data["yetkazish_sana"]=u.message.text
    await u.message.reply_text("✅ Sana saqlandi!\n\n⏰ Yetkazib berish vaqtini kiriting:\n(Masalan: 10:00 yoki 14:30)")
    return YETKAZISH_VAQT

async def yv(u,c):
    c.user_data["yetkazish_vaqt"]=u.message.text
    if c.user_data.get("kafe_nomi"):
        if c.user_data.get("mijoz_nomi"):
            await ts(u);return TOLOV
        await u.message.reply_text("✅ Vaqt saqlandi!\n\n👤 Ism va familiyangizni kiriting:")
        return MIJOZ_NOMI
    await u.message.reply_text("✅ Vaqt saqlandi!\n\n🏪 Kafengiz nomini kiriting:")
    return KAFE_NOMI

async def kafe(u,c):
    c.user_data["kafe_nomi"]=u.message.text
    await u.message.reply_text("✅ Kafe nomi saqlandi!\n\n👤 Ism va familiyangizni kiriting:")
    return MIJOZ_NOMI

async def mn(u,c):
    c.user_data["mijoz_nomi"]=u.message.text
    await u.message.reply_text("✅ Rahmat, "+u.message.text+"!\n\n📍 Yetkazib berish manzilingizni kiriting:")
    return MANZIL

async def mz(u,c):
    c.user_data["manzil"]=u.message.text
    t=KeyboardButton("📱 Telefon raqamimni yuborish",request_contact=True)
    await u.message.reply_text("✅ Manzil saqlandi!\n\n📞 Telefon raqamingizni yuboring:",reply_markup=ReplyKeyboardMarkup([[t]],resize_keyboard=True,one_time_keyboard=True))
    return TELEFON

async def tel(u,c):
    if u.message.contact:
        t=u.message.contact.phone_number
        if not t.startswith("+"):t="+"+t
    else:t=u.message.text
    c.user_data["telefon"]=t
    await ts(u);return TOLOV

async def ts(u):
    await u.message.reply_text("✅ Malumot saqlandi!\n\n💳 Tolov turini tanlang:",reply_markup=ReplyKeyboardMarkup([["💵 Naqd"],["📱 Click"],["📄 Shartnoma"]],resize_keyboard=True,one_time_keyboard=True))

async def tolov(u,c):
    t=u.message.text
    if t not in["💵 Naqd","📱 Click","📄 Shartnoma"]:
        await u.message.reply_text("⚠️ Quyidagi tugmalardan birini tanlang:",reply_markup=ReplyKeyboardMarkup([["💵 Naqd"],["📱 Click"],["📄 Shartnoma"]],resize_keyboard=True,one_time_keyboard=True))
        return TOLOV
    c.user_data["tolov"]=t
    await u.message.reply_text("✅ Tolov turi: "+t+"\n\n🛒 Buyurtma tarkibini kiriting:",reply_markup=ReplyKeyboardRemove())
    return BUYURTMA

async def buy(u,c):
    c.user_data["buyurtma"]=u.message.text;user=u.effective_user;data=c.user_data
    c.user_data["username"]="@"+user.username if user.username else user.first_name
    msa(user.id,dict(data,chat_id=u.effective_chat.id))
    x=qolip(data,user);tg=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Qabul qilindi",callback_data="qabul:"+str(u.effective_chat.id))]])
    try:
        await c.bot.send_message(chat_id=GURUH_ID,text=x,reply_markup=tg)
        await u.message.reply_text("🎉 Buyurtmangiz qabul qilindi!\n\nHurmatli "+data["mijoz_nomi"]+", buyurtmangiz yuborildi.\n\n📅 "+data["buyurtma_sana"]+"\n🚚 "+data["yetkazish_sana"]+" soat "+data["yetkazish_vaqt"]+"\n💳 "+data["tolov"]+"\n\nRahmat! 🙏")
    except Exception as e:
        print(e);await u.message.reply_text("Xatolik yuz berdi. Qayta urinib koring.")
    return ConversationHandler.END

async def qt(u,c):
    q=u.callback_query;await q.answer();cid=int(q.data.split(":")[1]);mn2=q.from_user.first_name
    await q.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ "+mn2+" qabul qildi",callback_data="done")]]))
    try:await c.bot.send_message(chat_id=cid,text="✅ Buyurtmangiz tasdiqlandi!\n\nMenejer: "+mn2+"\nBelgilangan vaqtda yetkazib beriladi. 🚚")
    except Exception as e:print(e)

async def ox(u,c):
    m=mo(u.effective_user.id);z=m.get("oxirgi_zakaz")
    if not z:await u.message.reply_text("Hali buyurtma bermagansiz.");return
    await u.message.reply_text("📋 Oxirgi buyurtma:\n📅 "+z.get("buyurtma_sana","-")+"\n🚚 "+z.get("yetkazish_sana","-")+" soat "+z.get("yetkazish_vaqt","-")+"\n🏪 "+z.get("kafe_nomi","-")+"\n💳 "+z.get("tolov","-")+"\n🛒 "+z.get("buyurtma","-"))

async def eslatma(c):
    m=ml()
    for uid,info in m.items():
        cid=info.get("chat_id");ism=info.get("mijoz_nomi","Hurmatli mijoz")
        if cid:
            try:await c.bot.send_message(chat_id=cid,text="🔔 Assalomu alaykum, "+ism+"!\n\nKechki buyurtma vaqti keldi. ⏰\n\nBuyurtma berish uchun /zakaz yozing. 📝")
            except Exception as e:print(e)

async def bekor(u,c):
    c.user_data.clear()
    await u.message.reply_text("❌ Buyurtma bekor qilindi.\n\nQayta boshlash uchun /start yozing.",reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

async def xabar(u,c):
    user=u.effective_user
    savol=u.message.text
    if await niyat_aniqlash(savol):
        mijoz=mo(user.id);m=ml();uid=str(user.id)
        if uid not in m:m[uid]={}
        m[uid]["chat_id"]=u.effective_chat.id;ms(m)
        if mijoz.get("mijoz_nomi"):
            c.user_data["mijoz_nomi"]=mijoz["mijoz_nomi"]
            c.user_data["manzil"]=mijoz["manzil"]
            c.user_data["telefon"]=mijoz["telefon"]
            c.user_data["kafe_nomi"]=mijoz.get("kafe_nomi","")
        c.user_data["buyurtma_sana"]=bugun()
        await u.message.reply_text("📋 Albatta! Buyurtma jarayoni boshlandi!\n\n📅 Buyurtma sanasi: "+bugun()+" ✅\n\n🚚 Yetkazib berish sanasini kiriting:\n(Masalan: "+ertaga()+")")
        return YETKAZISH_SANA
    javob=await ai_javob(savol)
    suhbat_saqlash(user.id,"@"+user.username if user.username else user.first_name,savol,javob)
    await u.message.reply_text(javob)

def main():
    lichka=Lichka(GURUH_ID,ADMIN_ID,KOMPANIYA_MALUMOT,AI_MODEL,OPENAI_KEY,DATA_DIR,mavzu_id=int(os.environ.get("MAVZU_ID") or 0) or None)
    # Standart 5 soniyada javob kelmasa xabar "ketmadi" deb qayta yuborilardi, aslida guruhga tushgan bo'lardi.
    app=ApplicationBuilder().token(TOKEN).read_timeout(40).write_timeout(20).connect_timeout(15).pool_timeout(30).post_init(lichka.davom).build()
    lichka.ula(app)
    conv=ConversationHandler(
        entry_points=[CommandHandler("start",start),CommandHandler("zakaz",zb),MessageHandler(filters.TEXT&~filters.COMMAND&filters.ChatType.PRIVATE,xabar)],
        states={
            MIJOZ_TURI:[MessageHandler(filters.TEXT&~filters.COMMAND,mijoz_turi)],
            YETKAZISH_SANA:[MessageHandler(filters.TEXT&~filters.COMMAND,ys)],
            YETKAZISH_VAQT:[MessageHandler(filters.TEXT&~filters.COMMAND,yv)],
            KAFE_NOMI:[MessageHandler(filters.TEXT&~filters.COMMAND,kafe)],
            MIJOZ_NOMI:[MessageHandler(filters.TEXT&~filters.COMMAND,mn)],
            MANZIL:[MessageHandler(filters.TEXT&~filters.COMMAND,mz)],
            TELEFON:[MessageHandler(filters.CONTACT,tel),MessageHandler(filters.TEXT&~filters.COMMAND,tel)],
            TOLOV:[MessageHandler(filters.TEXT&~filters.COMMAND,tolov)],
            BUYURTMA:[MessageHandler(filters.TEXT&~filters.COMMAND,buy)]
        },
        fallbacks=[CommandHandler("bekor",bekor)]
    )
    app.add_handler(conv)
    app.add_handler(CommandHandler("oxirgi",ox))
    app.add_handler(CallbackQueryHandler(qt,pattern="^qabul:"))
    app.job_queue.run_daily(eslatma,time=time(hour=20,minute=0),name="eslatma")
    print("Bot ishga tushdi!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__=="__main__":main()
