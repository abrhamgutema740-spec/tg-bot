"""Telegram advertising bot. Python 3.8+, no extra libraries. Run: python bot.py"""
import html
import json
import os
import re
import threading
import time
import urllib.request
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

# ============ SETTINGS: change these ============
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")       # set in Render > Environment
ADMIN_ID = int(os.environ.get("ADMIN_ID") or 0)   # your numeric ID (/id)
PACK_IDS = [int(x) for x in (os.environ.get("PACK_IDS") or os.environ.get("PACK_ID") or "").replace(" ", "").split(",") if x]
MY_USERNAME = "@Ab2169"
MY_PHONE = "0969170039"
BANK_ACCOUNT = "1000455354394 (Abrham Gutema)"
PACK_PRICE = "500 ብር"
VIDEO_PRICE = "1500 ብር"
WAIT_MINUTES = 30                     # send your phone if not verified in this time
DAYS_TO_SHOW = 14
# ================================================

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")

try:
    with open(DATA_FILE, encoding="utf-8") as f:
        db = json.load(f)
except FileNotFoundError:
    db = {"steps": {}, "orders": {}, "pack": None}

old_pack = db.get("pack")
db["pack"] = ([old_pack] if isinstance(old_pack, int) else old_pack) or PACK_IDS  # list of message ids


ADMIN_ID = ADMIN_ID or db.get("admin", 0)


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
    return api("sendMessage", chat_id=chat, text=text, parse_mode="HTML", **extra)


def btn(text, data, style=None):
    """style: "primary" (blue), "success" (green), "danger" (red) or None."""
    button = {"text": text, "callback_data": data}
    if style:
        button["style"] = style
    return button


BACK = [btn("⬅️ ወደ ዋናው ማውጫ", "menu")]
CONTACT_ME = [{"text": "💬 በቀጥታ ያነጋግሩን", "url": "https://t.me/" + MY_USERNAME.lstrip("@")}]
WEEKDAYS = ["ሰኞ", "ማክሰኞ", "ረቡዕ", "ሐሙስ", "ዓርብ", "ቅዳሜ", "እሑድ"]
LINE = "━━━━━━━━━━━━━━"


def day_button(d):
    return btn(f"📅 {WEEKDAYS[d.weekday()]} • {d.day}/{d.month}", "date:" + d.isoformat(), "primary")


def setup_look():
    """Command menu and the text shown before a customer presses Start."""
    try:
        api("setMyCommands", commands=[{"command": "start", "description": "🏠 ዋና ማውጫ"},
                                       {"command": "cancel", "description": "✖️ ሰርዝ"}])
        api("setMyDescription", description="✨ እንኳን ደህና መጡ!\n\n📦 PACK ይግዙ\n🎬 የቪዲዮ ማስታወቂያ ያሰሩ\n\nለመጀመር Start ይጫኑ 👇")
        api("setMyShortDescription", short_description="📦 PACK ሽያጭ እና 🎬 የቪዲዮ ማስታወቂያ")
    except Exception as e:
        print("Setup error:", e)


def menu(chat):
    send(chat, f"✨ <b>እንኳን ደህና መጡ!</b> ✨\n{LINE}\n\n"
               "የማስታወቂያ ፍላጎትዎ ምንድን ነው?\nከታች አንዱን ይምረጡ 👇", [
        [btn("🟢 📦 PACK መግዛት", "pack", "success")],
        [btn("🔵 🎬 ቪዲዮ ማሰራት", "video", "primary")],
        [btn("💬 ሌላ ፍላጎት", "other")],
    ])


def who(user):
    name = user.get("first_name", "")
    handle = "@" + user["username"] if user.get("username") else "username የለውም"
    return f"{html.escape(name)} ({handle}, ID: {user['id']})"


def on_message(msg):
    if msg["chat"]["type"] != "private":
        return
    chat, user, text = msg["chat"]["id"], msg["from"], msg.get("text", "")
    key = str(chat)
    step = db["steps"].get(key, {})

    global ADMIN_ID
    if user.get("username", "").lower() == MY_USERNAME.lstrip("@").lower() and ADMIN_ID != chat:
        ADMIN_ID = db["admin"] = chat
        save()
        send(chat, "✅ እርስዎ የbot አስተዳዳሪ ሆነዋል። PACK ለማስገባት /setpack ይላኩ።")

    if text == "/id":
        return send(chat, f"Your ID: {chat}")
    if text.startswith("/start") or text == "/cancel":
        db["steps"].pop(key, None)
        save()
        return menu(chat)

    if chat == ADMIN_ID:
        if text == "/setpack":
            db["steps"][key] = {"name": "setpack", "ids": []}
            save()
            return send(chat, "📦 አዲሱን PACK ፋይሎች ወይም ZIP folderዎችን አንድ በአንድ ይላኩ (link ወይም መልእክትም ይቻላል)።\n"
                              "ሲጨርሱ <b>/done</b> ይላኩ።\n\n⚠️ የድሮው PACK ይተካል።")
        if step.get("name") == "setpack":
            if text == "/done":
                if not step["ids"]:
                    return send(chat, "እስካሁን ምንም አልላኩም። ፋይል ይላኩ ወይም /cancel ይበሉ።")
                db["pack"] = step["ids"]
                db["steps"].pop(key)
                save()
                ids = ",".join(map(str, db["pack"]))
                return send(chat, f"✅ {len(db['pack'])} ንጥሎች ተቀምጠዋል። እነዚህን መልእክቶች ከchat አያጥፉ።\n\n"
                                  f"በRender Environment ላይ ያስገቡ:\nADMIN_ID = <code>{chat}</code>\nPACK_IDS = <code>{ids}</code>")
            step["ids"].append(msg["message_id"])
            save()
            return send(chat, f"✅ {len(step['ids'])} ደርሷል። ሌላ ይላኩ ወይም /done ይበሉ።")

    if step.get("name") == "screenshot":
        is_image = "photo" in msg or msg.get("document", {}).get("mime_type", "").startswith("image/")
        if not is_image:
            return send(chat, "እባክዎ የክፍያውን screenshot (ፎቶ) ይላኩ። ለመሰረዝ /cancel")
        oid = str(int(time.time()))
        # forward first: if it fails, the customer can simply send it again
        api("forwardMessage", chat_id=ADMIN_ID, from_chat_id=chat, message_id=msg["message_id"])
        send(ADMIN_ID, f"💰 PACK ክፍያ #{oid}\n{who(user)}\nዋጋ: {PACK_PRICE}", [
            [btn("🟢 ✅ PACK ላክ", f"ok:{oid}:{chat}", "success"), btn("🔴 ❌ ውድቅ", f"no:{oid}:{chat}", "danger")]
        ])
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
        account = re.sub(r"(\d{6,})", r"<code>\1</code>", html.escape(BANK_ACCOUNT))
        send(chat, f"📦 <b>PACK ግዢ</b>\n{LINE}\n\n💵 ዋጋ: <b>{PACK_PRICE}</b>\n\n"
                   f"🏦 Account (ለመቅዳት ይንኩት)\n{account}\n\n"
                   "📸 ከከፈሉ በኋላ <b>screenshot</b> እዚህ ይላኩ።", [BACK])
    elif data == "video":
        db["steps"].pop(key, None)
        save()
        days = [date.today() + timedelta(days=i) for i in range(1, DAYS_TO_SHOW + 1)]
        rows = [[day_button(d) for d in days[i:i + 2]] for i in range(0, len(days), 2)]
        send(chat, f"🎬 <b>የቪዲዮ ማስታወቂያ</b>\n{LINE}\n\n💵 ዋጋ: <b>{VIDEO_PRICE}</b>\n\n📅 ቀን ይምረጡ:", rows + [BACK])
    elif data == "other":
        db["steps"].pop(key, None)
        save()
        send(chat, f"💬 <b>ሌላ ፍላጎት አለዎት?</b>\n\nበቀጥታ ያነጋግሩን 👉 {MY_USERNAME}", [CONTACT_ME, BACK])
    elif data == "menu":
        db["steps"].pop(key, None)
        save()
        menu(chat)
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
                "keyboard": [[{"text": "📱 ስልኬን ላክ", "request_contact": True, "style": "success"}]],
                "resize_keyboard": True, "one_time_keyboard": True})
    elif data.startswith(("ok:", "no:")) and user["id"] == ADMIN_ID:
        action, oid, customer = data.split(":")
        # if the server restarted and lost data.json, rebuild the order from the button
        order = db["orders"].setdefault(oid, {"chat": int(customer), "time": time.time(),
                                              "status": "pending", "reminded": True})
        if order["status"] != "pending":
            return send(chat, f"#{oid} ቀድሞ ተስተናግዷል።")
        if action == "ok":
            if not db["pack"]:
                return send(chat, "PACK አልተቀመጠም። /setpack ብለው ይላኩና እንደገና ✅ ይጫኑ።")
            send(order["chat"], "✅ <b>ክፍያዎ ተረጋግጧል!</b> PACK እየተላከ ነው፣ ትንሽ ይጠብቁ ⏳")
            try:
                for mid in db["pack"]:
                    api("copyMessage", chat_id=order["chat"], from_chat_id=ADMIN_ID, message_id=mid)
            except Exception as e:
                return send(chat, f"⚠️ #{oid} PACK መላክ አልተሳካም: {html.escape(str(e))}\n✅ እንደገና ይጫኑ።")
            order["status"] = "sent"
            save()
            send(order["chat"], "🎉 ሁሉም ፋይሎች ተልከዋል። Download አድርገው ይጠቀሙ። እናመሰግናለን!")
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


class Health(BaseHTTPRequestHandler):
    """Tiny web page: Render web services must open a port."""

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        self.do_HEAD()
        self.wfile.write(b"Bot is running")

    def log_message(self, *args):
        pass


def main():
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN is not set")
    server = HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if not ADMIN_ID:
        print(f"Open your bot in Telegram from {MY_USERNAME} and press Start.")
    setup_look()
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
