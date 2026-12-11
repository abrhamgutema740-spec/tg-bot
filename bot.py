"""Telegram advertising bot. Python 3.8+, no extra libraries. Run: python bot.py"""
import json
import os
import time
import urllib.request
from datetime import date, timedelta

# ============ SETTINGS: change these ============
BOT_TOKEN = "PUT_BOT_TOKEN_HERE"      # from @BotFather
ADMIN_ID = 0                          # your numeric ID (send /id to the bot)
MY_USERNAME = "@your_username"
MY_PHONE = "09XXXXXXXX"
BANK_ACCOUNT = "CBE: 1000XXXXXXXXX (Account holder name)"
PACK_PRICE = "XXX ብር"
VIDEO_PRICE = "XXX ብር"
WAIT_MINUTES = 30                     # send your phone if not verified in this time
DAYS_TO_SHOW = 14
# ================================================

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

try:
    with open(DATA_FILE, encoding="utf-8") as f:
        db = json.load(f)
except FileNotFoundError:
    db = {"steps": {}, "orders": {}, "pack": None, "next": 1}


def save():
    with open(DATA_FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False)
    os.replace(DATA_FILE + ".tmp", DATA_FILE)


def api(method, **params):
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
        data=json.dumps(params).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["result"]


def send(chat, text, buttons=None):
    extra = {"reply_markup": {"inline_keyboard": buttons}} if buttons else {}
    return api("sendMessage", chat_id=chat, text=text, **extra)


def btn(text, data):
    return {"text": text, "callback_data": data}


def menu(chat):
    send(chat, "ሰላም! 👋 የማስታወቂያ ፍላጎትዎ ምንድን ነው?", [
        [btn("📦 PACK መግዛት", "pack")],
        [btn("🎬 ቪዲዮ ማሰራት", "video")],
        [btn("💬 ሌላ ፍላጎት", "other")],
    ])


def who(user):
    name = user.get("first_name", "")
    handle = "@" + user["username"] if user.get("username") else "username የለውም"
    return f"{name} ({handle}, ID: {user['id']})"


def on_message(msg):
    if msg["chat"]["type"] != "private":
        return
    chat, user, text = msg["chat"]["id"], msg["from"], msg.get("text", "")
    key = str(chat)
    step = db["steps"].get(key, {})

    if text == "/id":
        return send(chat, f"Your ID: {chat}")
    if text.startswith("/start") or text == "/cancel":
        db["steps"].pop(key, None)
        save()
        return menu(chat)

    if chat == ADMIN_ID:
        if text == "/setpack":
            db["steps"][key] = {"name": "setpack"}
            save()
            return send(chat, "PACK ፋይሉን (ወይም link) አሁን ይላኩ።")
        if step.get("name") == "setpack":
            db["pack"] = msg["message_id"]
            db["steps"].pop(key)
            save()
            return send(chat, "✅ PACK ተቀምጧል። ይህን መልእክት ከchat ውስጥ አያጥፉ።")

    if step.get("name") == "screenshot":
        is_image = "photo" in msg or msg.get("document", {}).get("mime_type", "").startswith("image/")
        if not is_image:
            return send(chat, "እባክዎ የክፍያውን screenshot (ፎቶ) ይላኩ። ለመሰረዝ /cancel")
        oid = str(db["next"])
        # forward first: if it fails, the customer can simply send it again
        api("forwardMessage", chat_id=ADMIN_ID, from_chat_id=chat, message_id=msg["message_id"])
        send(ADMIN_ID, f"💰 PACK ክፍያ #{oid}\n{who(user)}\nዋጋ: {PACK_PRICE}", [
            [btn("✅ ትክክል ነው, PACK ላክ", f"ok:{oid}"), btn("❌ ትክክል አይደለም", f"no:{oid}")]
        ])
        db["next"] += 1
        db["orders"][oid] = {"chat": chat, "time": time.time(), "status": "pending", "reminded": False}
        db["steps"].pop(key)
        save()
        return send(chat, "✅ screenshot ደርሶናል። ክፍያው እንደተረጋገጠ PACK ይላክልዎታል።")

    if step.get("name") == "contact":
        contact = msg.get("contact")
        if not contact or contact.get("user_id") != user["id"]:
            return send(chat, "እባክዎ ከታች ያለውን «ስልኬን ላክ» ቁልፍ ይጫኑ።")
        send_booking(chat, user, step["date"], contact["phone_number"])
        return

    menu(chat)


def send_booking(chat, user, day, phone=None):
    extra = f"\nስልክ: {phone}" if phone else ""
    send(ADMIN_ID, f"🎬 አዲስ የቪዲዮ ማስታወቂያ\n{who(user)}{extra}\nቀን: {day}\nዋጋ: {VIDEO_PRICE}")
    db["steps"].pop(str(chat), None)
    save()
    api("sendMessage", chat_id=chat, text=f"✅ ለ {day} ጥያቄዎ ተልኳል። በቅርቡ እናገኝዎታለን።",
        reply_markup={"remove_keyboard": True})


def on_button(q):
    chat, data, user = q["message"]["chat"]["id"], q["data"], q["from"]
    api("answerCallbackQuery", callback_query_id=q["id"])
    key = str(chat)

    if data == "pack":
        if not db["pack"]:
            return send(chat, f"PACK አሁን አልተዘጋጀም። እባክዎ {MY_USERNAME} ያነጋግሩ።")
        db["steps"][key] = {"name": "screenshot"}
        save()
        send(chat, f"📦 ዋጋ: {PACK_PRICE}\n🏦 {BANK_ACCOUNT}\n\nከከፈሉ በኋላ screenshot እዚህ ይላኩ።")
    elif data == "video":
        db["steps"].pop(key, None)
        save()
        days = [(date.today() + timedelta(days=i)).isoformat() for i in range(1, DAYS_TO_SHOW + 1)]
        rows = [[btn(d, "date:" + d) for d in days[i:i + 2]] for i in range(0, len(days), 2)]
        send(chat, f"🎬 የቪዲዮ ማስታወቂያ ዋጋ: {VIDEO_PRICE}\nቀን ይምረጡ:", rows)
    elif data == "other":
        db["steps"].pop(key, None)
        save()
        send(chat, f"እባክዎ በቀጥታ ያነጋግሩኝ 👉 {MY_USERNAME}")
    elif data.startswith("date:"):
        day = data[5:]
        if day <= date.today().isoformat():
            return send(chat, "ይህ ቀን አልፏል። /start ብለው እንደገና ይምረጡ።")
        if user.get("username"):
            send_booking(chat, user, day)
        else:
            db["steps"][key] = {"name": "contact", "date": day}
            save()
            api("sendMessage", chat_id=chat, text="username ስለሌለዎት ስልክዎን ይላኩ።", reply_markup={
                "keyboard": [[{"text": "📱 ስልኬን ላክ", "request_contact": True}]],
                "resize_keyboard": True, "one_time_keyboard": True})
    elif data.startswith(("ok:", "no:")) and user["id"] == ADMIN_ID:
        action, oid = data.split(":")
        order = db["orders"].get(oid)
        if not order or order["status"] != "pending":
            return send(chat, f"#{oid} ቀድሞ ተስተናግዷል።")
        if action == "ok":
            api("copyMessage", chat_id=order["chat"], from_chat_id=ADMIN_ID, message_id=db["pack"])
            order["status"] = "sent"
            save()
            send(order["chat"], "✅ ክፍያዎ ተረጋግጧል። PACK ከላይ ተልኳል። እናመሰግናለን!")
            send(chat, f"✅ #{oid} PACK ተልኳል።")
        else:
            order["status"] = "rejected"
            save()
            send(order["chat"], f"❌ ክፍያው አልተረጋገጠም። እባክዎ {MY_PHONE} ይደውሉ።")
            send(chat, f"#{oid} ውድቅ ተደርጓል።")


def check_waiting():
    for oid, o in db["orders"].items():
        if o["status"] == "pending" and not o["reminded"] and time.time() - o["time"] >= WAIT_MINUTES * 60:
            try:
                send(o["chat"], f"ማረጋገጫው ስለዘገየ ይቅርታ። እባክዎ በስልክ ያግኙኝ: {MY_PHONE}")
                o["reminded"] = True
                save()
            except Exception as e:
                print("Reminder error:", e)


def handle(update):
    if "message" in update:
        on_message(update["message"])
    elif "callback_query" in update:
        on_button(update["callback_query"])


def main():
    if BOT_TOKEN.startswith("PUT_") or not ADMIN_ID:
        print("Set BOT_TOKEN first. ADMIN_ID can stay 0 only until you get your ID with /id.")
        if BOT_TOKEN.startswith("PUT_"):
            return
    print("Bot is running...")
    offset = 0
    while True:
        try:
            check_waiting()
            for update in api("getUpdates", offset=offset, timeout=30):
                offset = update["update_id"] + 1
                try:
                    handle(update)
                except Exception as e:
                    print("Update error:", e)
        except Exception as e:
            print("Connection error:", e)
            time.sleep(5)


if __name__ == "__main__":
    main()
