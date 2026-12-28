import streamlit as st
import streamlit.components.v1 as components
from groq import Groq
import base64, requests, urllib.parse, hashlib, re, random, time, json
from gtts import gTTS
from io import BytesIO
import speech_recognition as sr
from langdetect import detect
from datetime import datetime
import xml.etree.ElementTree as ET
try:
    from zoneinfo import ZoneInfo
except:
    ZoneInfo = None
try:
    from pydub import AudioSegment
    PYDUB_OK = True
except:
    PYDUB_OK = False
try:
    from streamlit_cookies_controller import CookieController
    cookies = CookieController()
except:
    cookies = None

st.set_page_config(page_title="RAM Bot v1.0", page_icon="🤖", layout="centered")
try:
    GROQ_KEY = st.secrets["GROQ_KEY"]
    client = Groq(api_key=GROQ_KEY)
except:
    st.error("🚨 الـ GROQ_KEY ماشي موجود. مشي للـ Settings > Secrets"); st.stop()
SUPABASE_URL = st.secrets.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "")
if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("🚨 زيد SUPABASE_URL و SUPABASE_KEY في Settings > Secrets"); st.stop()
recognizer = sr.Recognizer()

def sb_headers(token=None):
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {token or SUPABASE_KEY}", "Content-Type": "application/json"}
def valid_username(u):
    return re.fullmatch(r"[a-zA-Z0-9_]{3,20}", u.strip()) is not None
def auth_request(path, username, password):
    try:
        r = requests.post(f"{SUPABASE_URL}/auth/v1/{path}", headers=sb_headers(),
            json={"email": f"{username.strip().lower()}@rambot.app", "password": password}, timeout=10)
        data = r.json()
        if r.status_code >= 400:
            return None, data.get("msg") or data.get("message") or "وقع خطأ"
        return data, None
    except Exception as e:
        return None, str(e)
def remember_login(data, username=None):
    st.session_state.access_token = data["access_token"]
    st.session_state.user_id = data["user"]["id"]
    email = data["user"].get("email", "")
    st.session_state.username = username or email.split("@")[0]
    if data.get("refresh_token"):
        st.session_state.refresh_token = data["refresh_token"]
        try: st.query_params["rt"] = data["refresh_token"]
        except: pass
def restore_login():
    if st.session_state.get("user_id"): return
    rt = None
    try: rt = st.query_params.get("rt")
    except: pass
    if not rt and cookies:
        try: rt = cookies.get("rambot_rt")
        except: rt = None
    if not rt: return
    try:
        r = requests.post(f"{SUPABASE_URL}/auth/v1/token?grant_type=refresh_token",
                          headers=sb_headers(), json={"refresh_token": rt}, timeout=10)
        data = r.json()
        if r.status_code == 200 and data.get("access_token"):
            remember_login(data)
        else:
            try: del st.query_params["rt"]
            except: pass
            if cookies:
                try: cookies.remove("rambot_rt")
                except: pass
    except: pass
def login_memory_js():
    if not cookies:
        return
    if st.session_state.get("clear_login"):
        st.session_state.clear_login = False
        try: cookies.remove("rambot_rt")
        except: pass
        return
    rt = st.session_state.get("refresh_token")
    if st.session_state.get("user_id") and rt:
        try:
            if cookies.get("rambot_rt") != rt:
                cookies.set("rambot_rt", rt, max_age=60 * 60 * 24 * 365)
        except: pass
def load_conversations():
    if st.session_state.get("conv_cache") is not None:
        return st.session_state.conv_cache
    try:
        r = requests.get(f"{SUPABASE_URL}/rest/v1/conversations?select=id,title&order=created_at.desc",
                         headers=sb_headers(st.session_state.access_token), timeout=10)
        data = r.json() if r.status_code == 200 else []
    except:
        data = []
    st.session_state.conv_cache = data
    return data
def create_conversation(title):
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/conversations",
            headers={**sb_headers(st.session_state.access_token), "Prefer": "return=representation"},
            json={"user_id": st.session_state.user_id, "title": title[:60]}, timeout=10)
        data = r.json()
        st.session_state.conv_cache = None
        return data[0]["id"] if r.status_code in (200, 201) and data else None
    except: return None
def load_messages(cid):
    try:
        r = requests.get(f"{SUPABASE_URL}/rest/v1/messages?select=role,content&conversation_id=eq.{cid}&order=created_at.asc",
                         headers=sb_headers(st.session_state.access_token), timeout=10)
        return r.json() if r.status_code == 200 else []
    except: return []
def save_message(role, content):
    if not st.session_state.get("conversation_id"): return
    try:
        requests.post(f"{SUPABASE_URL}/rest/v1/messages",
            headers={**sb_headers(st.session_state.access_token), "Prefer": "return=minimal"},
            json={"conversation_id": st.session_state.conversation_id, "user_id": st.session_state.user_id,
                  "role": role, "content": str(content)[:8000]}, timeout=10)
    except: pass
def delete_conversation(cid):
    try:
        requests.delete(f"{SUPABASE_URL}/rest/v1/conversations?id=eq.{cid}",
                        headers=sb_headers(st.session_state.access_token), timeout=10)
    except: pass
    st.session_state.conv_cache = None
def load_profile():
    try:
        r = requests.get(f"{SUPABASE_URL}/rest/v1/profiles?select=plan,calls_used,calls_date&id=eq.{st.session_state.user_id}",
                         headers=sb_headers(st.session_state.access_token), timeout=10)
        data = r.json() if r.status_code == 200 else []
        return data[0] if data else {"plan": "free", "calls_used": 0, "calls_date": None}
    except:
        return {"plan": "free", "calls_used": 0, "calls_date": None}
def use_daily_call():
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/rpc/use_daily_call",
                          headers=sb_headers(st.session_state.access_token), json={}, timeout=10)
        return r.json() if r.status_code == 200 else None
    except:
        return None
def admin_set_plan(username, plan):
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/rpc/admin_set_plan",
            headers=sb_headers(st.session_state.access_token),
            json={"target_username": username, "new_plan": plan}, timeout=10)
        return r.status_code in (200, 204), r.text
    except Exception as e:
        return False, str(e)

# نهاية الجزء 1

for k, v in {"messages": [], "uploaded_image": None, "uploader_key": 0, "chat_key": 0,
             "last_image": None, "last_audio_hash": None, "last_topic": "",
             "user_id": None, "username": None, "access_token": None, "refresh_token": None,
             "clear_login": False, "show_pricing": False,
             "conversation_id": None, "auth_mode": None, "conv_cache": None,
             "show_plus": False, "show_mic": False, "show_call": False}.items():
    if k not in st.session_state: st.session_state[k] = v
restore_login()
login_memory_js()

st.markdown("""
<style>
.stApp {background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);}
.block-container {padding-bottom: 140px !important; padding-left:1rem !important; padding-right:1rem !important;}
.card {background:white; padding:2rem; border-radius:20px; box-shadow:0 10px 30px rgba(0,0,0,0.3); margin-bottom:1rem; text-align:center;}
.card h1 {color:#667eea; margin:0; font-size:2.2rem;}
.welcome {background:white; padding:2.5rem 2rem; border-radius:25px; box-shadow:0 15px 40px rgba(0,0,0,0.35); margin:1rem 0; text-align:center;}
.welcome .hello {font-size:3rem; margin:0;}
.welcome h2 {color:#667eea; font-size:2.4rem; margin:0.3rem 0;}
.welcome h3 {color:#764ba2; font-size:1.6rem; margin:0; letter-spacing:2px;}
.welcome p {color:#666;}
.section-title {color:white; font-size:1.5rem; font-weight:bold; margin-top:1rem;}
.footer {text-align:center; color:white; font-size:1.1rem; margin:1rem 0; font-weight:bold;}
div.stButton > button {border-radius:999px !important; font-size:1.1rem; font-weight:bold; padding:0.5rem 0.8rem;}
.st-key-chatbar, .st-key-chatbar * {box-sizing:border-box !important;}
.st-key-chatbar {position:fixed !important; bottom:56px !important; left:12px !important; right:12px !important;
  width:calc(100vw - 24px) !important; max-width:700px !important; margin:0 auto !important; z-index:999 !important;
  background:white !important; border-radius:999px !important; padding:4px 10px 4px 6px !important;
  box-shadow:0 4px 24px rgba(0,0,0,0.25) !important; overflow:hidden !important;}
.st-key-chatbar > div {width:100% !important;}
.st-key-chatbar [data-testid="stHorizontalBlock"] {display:flex !important; flex-wrap:nowrap !important;
  gap:0 !important; align-items:center !important; width:100% !important;}
.st-key-chatbar [data-testid="stHorizontalBlock"] > div {min-width:0 !important; width:34px !important;
  max-width:34px !important; flex:0 0 34px !important; padding:0 !important;}
.st-key-chatbar [data-testid="stHorizontalBlock"] > div:nth-child(3) {width:auto !important;
  max-width:none !important; flex:1 1 0 !important; min-width:0 !important;}
.st-key-chatbar div.stButton > button {width:34px !important; height:40px !important; min-height:40px !important;
  min-width:34px !important; border-radius:50% !important; padding:0 !important; font-size:1.2rem !important;
  line-height:1 !important; background:transparent !important; border:none !important; color:#111 !important;
  box-shadow:none !important;}
.st-key-chatbar [data-testid="stHorizontalBlock"] > div:first-child div.stButton > button {
  background:#1a73e8 !important; color:white !important; height:34px !important; min-height:34px !important;}
.st-key-chatbar [data-testid="stTextInput"], .st-key-chatbar [data-testid="stTextInput"] > div {
  width:100% !important; min-width:0 !important; background:transparent !important;}
.st-key-chatbar [data-testid="stTextInput"] input {border:none !important; background:transparent !important;
  box-shadow:none !important; height:40px !important; min-height:40px !important; padding:0 0.5rem !important;
  font-size:0.95rem; width:100% !important; color:#111 !important;}
.st-key-upgrade_top {position:fixed !important; top:7.2rem !important; right:1rem !important; z-index:1000 !important;}
.st-key-upgrade_top button {background:#e8f0fe !important; color:#1a73e8 !important;
  border:none !important; border-radius:999px !important; font-weight:bold !important;
  padding:0.45rem 1.1rem !important; box-shadow:0 2px 10px rgba(0,0,0,0.15) !important;}
</style>
""", unsafe_allow_html=True)
if not st.session_state.show_call:
    st.markdown('<div class="card"><h1>🤖 RAM Bot v1.0</h1><p><b>المطور:</b> رضا مالكي</p></div>', unsafe_allow_html=True)

if not st.session_state.user_id:
    st.markdown('<div class="welcome"><p class="hello">👋</p><h2>مرحبا بيك</h2><h3>HELLO</h3>'
                '<p>دخل لحسابك باش تكمل المحادثات ديالك، ولا صايب حساب جديد في ثواني ✨</p></div>',
                unsafe_allow_html=True)
    if st.session_state.auth_mode is None:
        if st.button("🔑 تسجيل الدخول", use_container_width=True, type="primary"):
            st.session_state.auth_mode = "login"; st.rerun()
        if st.button("✨ صايب حساب جديد", use_container_width=True):
            st.session_state.auth_mode = "signup"; st.rerun()
    else:
        is_login = st.session_state.auth_mode == "login"
        st.markdown(f'<p class="section-title">{"🔑 تسجيل الدخول" if is_login else "✨ صايب حساب جديد"}</p>', unsafe_allow_html=True)
        username = st.text_input("👤 اسم المستخدم", placeholder="مثلا: reda_2026")
        password = st.text_input("🔒 كلمة السر", type="password", placeholder="6 حروف على الأقل")
        if st.button("دخل 🚀" if is_login else "صايب الحساب 🚀", use_container_width=True, type="primary"):
            if not valid_username(username):
                st.error("❌ اسم المستخدم: حروف إنجليزية وأرقام و _ فقط، من 3 حتى 20")
            elif len(password) < 6:
                st.error("❌ كلمة السر خاصها 6 حروف على الأقل")
            else:
                data, err = auth_request("token?grant_type=password" if is_login else "signup", username, password)
                if err:
                    st.error("❌ اسم المستخدم ولا كلمة السر غلط" if is_login else
                             "❌ هاد اسم المستخدم مأخوذ" if "already" in err.lower() else f"❌ {err}")
                elif data.get("access_token"):
                    remember_login(data, username.strip().lower())
                    st.session_state.auth_mode = None; st.rerun()
                else:
                    st.success("✅ تصايب الحساب، دابا دخل من تسجيل الدخول")
                    st.session_state.auth_mode = "login"
        if st.button("⬅️ رجوع", use_container_width=True):
            st.session_state.auth_mode = None; st.rerun()
    st.stop()

if not st.session_state.show_call:
    if st.button("ترقية", icon=":material/star:", key="upgrade_top"):
        st.session_state.show_pricing = True; st.rerun()
    with st.sidebar:
        profile = load_profile()
        plan = profile.get("plan", "free")
        badge = {"vip": "👑 VIP", "pro": "⭐ PRO"}.get(plan, "FREE")
        limit = {"vip": 60, "pro": 30}.get(plan, 5)
        used = profile.get("calls_used", 0) if str(profile.get("calls_date")) == str(datetime.now().date()) else 0
        st.write(f"👤 **{st.session_state.username}** · {badge}")
        st.caption(f"📞 مكالمات اليوم: {used} / {limit}")
        if st.session_state.username == "redamalki2":
            st.divider()
            st.subheader("لوحة التحكم 👑")
            admin_user = st.text_input("اسم المستخدم", key="admin_user")
            admin_plan = st.selectbox("الخطة", ["pro", "vip", "free"], key="admin_plan")
            if st.button("تفعيل ✅", use_container_width=True):
                ok, msg = admin_set_plan(admin_user.strip(), admin_plan)
                if ok: st.success("تم التفعيل ✅")
                else: st.error(msg)
        if st.button("➕ محادثة جديدة", use_container_width=True):
            st.session_state.messages = []; st.session_state.conversation_id = None; st.session_state.last_topic = ""; st.rerun()
        st.divider()
        for conv in load_conversations():
            if st.button(f"💬 {conv['title']}", key=f"conv_{conv['id']}", use_container_width=True):
                st.session_state.conversation_id = conv["id"]
                st.session_state.messages = load_messages(conv["id"]); st.rerun()
        st.divider()
        if st.session_state.conversation_id and st.button("🗑️ مسح هاد المحادثة", use_container_width=True):
            delete_conversation(st.session_state.conversation_id)
            st.session_state.messages = []; st.session_state.conversation_id = None; st.rerun()
        if st.button("🚪 خروج", use_container_width=True):
            for k in ["user_id", "username", "access_token", "refresh_token", "conversation_id"]:
                st.session_state[k] = None
            st.session_state.messages = []; st.session_state.conv_cache = None
            st.session_state.clear_login = True
            try: st.query_params.clear()
            except: pass
            st.rerun()

# نهاية الجزء 2
if st.session_state.get("show_pricing") and not st.session_state.show_call:
    st.markdown("""
    <style>
    .stApp {background:#f7f7f8 !important;}
    .go-page {background:white; border-radius:28px; padding:2rem 1.4rem; text-align:center;
      box-shadow:0 10px 30px rgba(0,0,0,0.12); color:#111; direction:rtl;}
    .go-page h2 {font-size:2rem; margin:0.2rem 0; color:#111;}
    .go-page .sub {color:#666; font-size:1.05rem;}
    .go-table {width:100%; border:1px solid #e5e5e5; border-radius:18px;
      border-collapse:separate; border-spacing:0; overflow:hidden; margin:1.2rem 0;}
    .go-table td, .go-table th {padding:0.8rem 0.5rem; border-bottom:1px solid #eee; font-size:0.95rem;}
    .go-table th {color:#666; font-weight:bold;}
    .go-table .pro {color:#1a73e8; font-weight:bold;}
    .go-table .feat {text-align:right; font-weight:bold;}
    </style>
    <div class="go-page">
      <svg width="96" height="96" viewBox="0 0 100 100">
        <defs><linearGradient id="ramg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#7ec8ff"/><stop offset="0.5" stop-color="#667eea"/>
          <stop offset="1" stop-color="#764ba2"/></linearGradient></defs>
        <polygon points="50,2 61,35 98,35 68,57 79,91 50,70 21,91 32,57 2,35 39,35" fill="url(#ramg)"/>
        <text x="50" y="60" text-anchor="middle" font-size="30" font-weight="bold" fill="white">R</text>
      </svg>
      <h2>احصل على<br>RAM Bot PRO</h2>
      <p class="sub">مكالمات أكثر، ومزايا أكبر كل يوم</p>
      <table class="go-table">
        <tr><th class="feat">الميزات</th><th>مجاني</th><th class="pro">PRO</th><th class="pro">VIP</th></tr>
        <tr><td class="feat">المحادثة الأساسية</td><td>✓</td><td class="pro">✓</td><td class="pro">✓</td></tr>
        <tr><td class="feat">مكالمات في اليوم</td><td>5</td><td class="pro">30</td><td class="pro">60</td></tr>
        <tr><td class="feat">توليد الصور</td><td>✓</td><td class="pro">✓</td><td class="pro">✓</td></tr>
        <tr><td class="feat">شارة خاصة</td><td>—</td><td class="pro">PRO</td><td class="pro">VIP</td></tr>
        <tr><td class="feat">الثمن</td><td>0 درهم</td><td class="pro">20 درهم/شهر</td><td class="pro">50 درهم/شهر</td></tr>
      </table>
      <p class="sub">الخلاص بـ Cash Plus ولا Wafacash، وصيفط الوصل في واتساب باش تتفعل ليك الخطة</p>
    </div>
    """, unsafe_allow_html=True)
    st.link_button("الترقية إلى PRO",
                   "https://wa.me/212681900725?text=سلام، بغيت نشترك في PRO، اسم المستخدم ديالي هو: ",
                   use_container_width=True, type="primary")
    st.link_button("الترقية إلى VIP",
                   "https://wa.me/212681900725?text=سلام، بغيت نشترك في VIP، اسم المستخدم ديالي هو: ",
                   use_container_width=True)
    if st.button("✕ إغلاق", use_container_width=True):
        st.session_state.show_pricing = False; st.rerun()
    st.stop()

def add_message(role, content, image=None, audio=None):
    if role == "user" and not st.session_state.conversation_id:
        st.session_state.conversation_id = create_conversation(content)
    msg = {"role": role, "content": content}
    if image: msg["image"] = image
    if audio: msg["audio"] = audio
    st.session_state.messages.append(msg)
    save_message(role, content)

IMAGE_TRIGGERS = ["ولد ليا","صاوب ليا","صايب ليا","دير ليا صورة","دير ليا تصويرة","رسم ليا","ارسم ليا","بغيت صورة","بغيت تصويرة","عطيني صورة","عطيني تصويرة","اصنع صورة","أنشئ صورة","ارسم","صورة ديال","تصويرة ديال","bghit tsawra","bghit soura","dessine","generate an image","create an image","draw","image of","picture of","dibuja","zeichne","disegna"]
IMAGE_HINTS = ["صورة","تصويرة","رسم","image","photo","picture","draw","dessin","tsawra","soura"]
def need_generate_image(text):
    t = text.lower()
    if any(w in t for w in IMAGE_TRIGGERS): return True
    if not any(h in t for h in IMAGE_HINTS): return False
    try:
        r = client.chat.completions.create(messages=[
            {"role": "system", "content": "Is the user asking to create/generate/draw an image? Reply YES or NO."},
            {"role": "user", "content": text}], model="openai/gpt-oss-20b", temperature=0, max_tokens=5)
        return r.choices[0].message.content.strip().upper().startswith("YES")
    except: return False
def get_today_info():
    try: now = datetime.now(ZoneInfo("Africa/Casablanca")) if ZoneInfo else datetime.now()
    except: now = datetime.now()
    days = ["الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت","الأحد"]
    months = ["يناير","فبراير","مارس","أبريل","ماي","يونيو","يوليوز","غشت","شتنبر","أكتوبر","نونبر","دجنبر"]
    return f"{days[now.weekday()]} {now.day} {months[now.month-1]} {now.year}", f"{now.day}/{now.month}/{now.year}"
def has(text, words): return any(w in text.lower() for w in words)
def get_latest_news(query):
    q = urllib.parse.quote(query)
    for lang, country in [('ar','MA'),('fr','FR'),('en','US')]:
        try:
            r = requests.get(f"https://news.google.com/rss/search?q={q}&hl={lang}&gl={country}&ceid={country}:{lang}",
                             timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(r.content)
            items = [f"📰 {i.find('title').text}" for i in root.findall(".//item")[:5] if i.find("title") is not None]
            if items: return "\n\n".join(items)
        except: continue
    return None
def get_system_prompt(today_str):
    return (f"نتا RAM Bot v1.0، مساعد ذكي و صاحب. المطور ديالك هو رضا مالكي، وهادا أول إصدار ديالك. "
            f"اليوما هو {today_str} في المغرب. المستخدم سميتو {st.session_state.username}. "
            "جاوب على قد السؤال، وهضر باللغة اللي هضر بيها المستخدم. كون طبيعي وحنين وذكي.")
def detect_language(text):
    try:
        lang = detect(text)
        for code in ['ar','fr','es','de']:
            if lang.startswith(code): return code
        return 'en'
    except: return 'ar'
def encode_image(image):
    data = image if isinstance(image, bytes) else image.getvalue()
    return base64.b64encode(data).decode()
def boost_audio(raw, fmt="mp3"):
    if not PYDUB_OK: return BytesIO(raw)
    try:
        seg = AudioSegment.from_file(BytesIO(raw), format=fmt)
        seg = seg.apply_gain(-3.0 - seg.max_dBFS)
        out = BytesIO(); seg.export(out, format="mp3", bitrate="192k"); out.seek(0)
        return out
    except:
        return BytesIO(raw)
def text_to_speech(text, lang):
    try:
        clean = re.sub(r'https?://\S+', ' ', text)
        clean = re.sub(r'\[.*?\]\(.*?\)', ' ', clean)
        clean = re.sub(r'[*#_`>|-]', ' ', clean)
        clean = re.sub(r'[^\w\s.,!؟?،\u0600-\u06FF]', ' ', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()[:500]
        if not clean: return None
        try:
            if lang == 'ar':
                model, voice = "canopylabs/orpheus-arabic-saudi", "fahad"
            elif lang == 'en':
                model, voice = "canopylabs/orpheus-v1-english", "troy"
            else:
                model, voice = None, None
            if model:
                r = client.audio.speech.create(model=model, voice=voice,
                                               input=clean[:400], response_format="wav")
                return boost_audio(r.read(), fmt="wav")
        except:
            pass
        full = BytesIO()
        for i in range(0, len(clean), 180):
            fp = BytesIO()
            gTTS(text=clean[i:i+180], lang=lang).write_to_fp(fp)
            full.write(fp.getvalue())
        return boost_audio(full.getvalue(), fmt="mp3")
    except: return None
def speech_to_text(audio_bytes):
    with sr.AudioFile(audio_bytes) as source:
        audio = recognizer.record(source)
    for l in ['ar-MA','fr-FR','en-US']:
        try: return recognizer.recognize_google(audio, language=l)
        except: continue
    return ""
def clean_name(query):
    for w in ["شكون هو","شكون هي","واش كتعرف","من هو","who is","شرح","فيديو","عطيني التعريف ديال","التعريف ديال","عطيني كاع الروابط ديال","عطيني الروابط ديال","عطيني كاع الروابط","عطيني الروابط","كاع الروابط","عطيني"]:
        query = query.replace(w, "")
    return query.strip()
def wiki_search_title(name):
    if not name: return None, name
    for lang in ['ar','en','fr']:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php",
                params={"action":"query","list":"search","srsearch":name,"format":"json","srlimit":1},
                timeout=6, headers={"User-Agent":"Mozilla/5.0"})
            hits = r.json().get("query",{}).get("search",[])
            if hits: return lang, hits[0]["title"]
        except: continue
    return None, name
def get_real_photo(text):
    name = clean_name(text)
    for w in ["ولد ليا","صاوب ليا","صايب ليا","رسم ليا","بغيت","عطيني","صورة","تصويرة","ديال","شخصية","حقيقية","واقعية"]:
        name = name.replace(w, "")
    name = name.strip()
    if len(name) < 3: return None
    lang, title = wiki_search_title(name)
    if not lang: return None
    try:
        r = requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}", timeout=6)
        data = r.json()
        url = data.get("originalimage",{}).get("source") or data.get("thumbnail",{}).get("source")
        if url:
            img = requests.get(url, timeout=15, headers={"User-Agent":"Mozilla/5.0"})
            if img.status_code == 200 and "image" in img.headers.get("Content-Type",""):
                return img.content
    except: pass
    return None

# نهاية الجزء 3
def generate_image(prompt):
    if has(prompt, ["حقيقية","واقعية","شخصية حقيقية"]):
        photo = get_real_photo(prompt)
        if photo: return photo
    english = prompt
    try:
        tr = client.chat.completions.create(messages=[
            {"role": "system", "content": "Write ONLY a detailed English image prompt for what the user wants (any language). Keep the exact named character and their known appearance, outfit and style. Anime/cartoon/game stays in original style, never photorealistic. Real subjects: photorealistic, ultra detailed. End: no text, no logo, no watermark."},
            {"role": "user", "content": prompt}], model="openai/gpt-oss-120b", temperature=0.3, max_tokens=250)
        english = tr.choices[0].message.content.strip()
    except: pass
    encoded = urllib.parse.quote(english)
    last_error = ""
    for attempt in range(6):
        model = "flux" if attempt % 2 == 0 else "turbo"
        seed = random.randint(1, 999999999)
        try:
            with st.spinner("⚡ كنرسم ليك الصورة..." if attempt == 0 else f"⏳ الخدمة عامرة، كنعاود المحاولة {attempt+1}..."):
                r = requests.get(
                    f"https://image.pollinations.ai/prompt/{encoded}?width=640&height=640&seed={seed}&model={model}&nologo=true&referrer=rambot",
                    timeout=90, headers={"User-Agent":"Mozilla/5.0"})
            if r.status_code == 200 and "image" in r.headers.get("Content-Type","") and len(r.content) > 5000:
                return r.content
            last_error = f"Error: {r.status_code}"
        except Exception as e:
            last_error = f"Error: {e}"
        if attempt < 5:
            time.sleep(min(6 + attempt * 6, 30))
    return f"{last_error} - الخدمة ديال الصور عامرة، عاود جرب من بعد دقيقة 🙏"
def get_youtube_direct(query):
    q = urllib.parse.quote(query)
    for base in ["https://inv.nadeko.net", "https://invidious.privacyredirect.com"]:
        try:
            data = requests.get(f"{base}/api/v1/search?q={q}&type=video", timeout=8).json()
            if data and "videoId" in data[0]: return f"https://www.youtube.com/watch?v={data[0]['videoId']}"
        except: continue
    return f"https://www.youtube.com/results?search_query={q}"
def get_all_sources(query):
    clean = clean_name(query) or st.session_state.get("last_topic","")
    found_lang, clean = wiki_search_title(clean)
    wiki_link, wiki_title, info, found = f"https://ar.wikipedia.org/wiki/{urllib.parse.quote(clean)}", clean, None, False
    langs = [found_lang] if found_lang else ['ar','fr','en']
    for lang in langs:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean)}", timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("type") == "disambiguation": continue
                if data.get("extract") and len(data["extract"]) > 50:
                    info, found = data["extract"][:800], True
                if data.get("content_urls", {}).get("desktop"):
                    wiki_link = data["content_urls"]["desktop"]["page"]; wiki_title = data.get("title", clean)
                break
        except: continue
    fb = insta = yt = None
    for lang in langs:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php?action=parse&page={urllib.parse.quote(clean)}&prop=externallinks&format=json",
                             timeout=5, headers={"User-Agent": "Mozilla/5.0"})
            for l in r.json().get("parse", {}).get("externallinks", []):
                if "facebook.com/" in l and not fb and "search" not in l and len(l) < 120 and "/posts/" not in l: fb = l
                if "instagram.com/" in l and not insta and "search" not in l and len(l) < 120: insta = l
                if "youtube.com/" in l and not yt and ("channel/" in l or "/@" in l or "/user/" in l): yt = l
            if fb or insta: break
        except: continue
    if clean: st.session_state.last_topic = clean
    q = urllib.parse.quote(clean)
    sources = (f"\n---\n📌 **كاع الروابط الحقيقية ديال {clean}:**\n\n"
               f"**1. 📖 ويكيبيديا:** [{wiki_title}]({wiki_link})\n\n"
               f"**2. 🎥 يوتيب:** {yt or get_youtube_direct(clean)}\n\n"
               f"**3. 🔍 جوجل:** https://www.google.com/search?q={q}\n\n"
               f"**4. 📘 فيسبوك:** {fb or 'https://www.facebook.com/search/top?q=' + q}\n\n"
               f"**5. 📸 انستغرام:** {insta or 'https://www.instagram.com/' + q.replace(' ','').lower() + '/'}\n")
    return sources, info, found, clean
def get_text_messages():
    return [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
def call_groq(messages, is_image=False):
    model = "meta-llama/llama-4-scout-17b-16e-instruct" if is_image else "openai/gpt-oss-120b"
    try:
        r = client.chat.completions.create(messages=messages, model=model, temperature=0.7, max_tokens=2048)
        return r.choices[0].message.content, None
    except Exception as e:
        return None, str(e)
def answer(text, image=None):
    today_str, today_short = get_today_info()
    if not image and need_generate_image(text):
        img = generate_image(text)
        return ("تفضل الصورة 🎨", img) if isinstance(img, bytes) else (f"خطأ: {img}", None)
    if has(text, ["انا هو المطور","انا المطور","انا اللي صاوبتك","انا رضا"]):
        return "وااااااو! 😲 انت هو رضا مالكي؟! انت هو المطور ديالي؟! شكرا بزاف حيت صاوبتني! شنو بغيتي نجربو اليوما؟", None
    if has(text, ["غانوريك تصويرة","غنوريك تصويرة","غادي نوريك"]):
        return "واخا، ورك على + وطلعها ليا 📸", None
    if has(text, ["شحال ليوما","شحال اليوم","شنو اليوم","اشمن نهار","تاريخ اليوم","what day","what date"]):
        return f"اليوما هو {today_str}، يعني {today_short}.", None
    if has(text, ["اخبار","أخبار","شنو واقع","شنو طاري","شنو جديد","news"]):
        news = get_latest_news(text)
        return (f"هاهي الأخبار ديال اليوما {today_str}:\n\n{news}" if news else "ما لقيتش أخبار جديدة دابا."), None
    if has(text, ["عطيني كاع الروابط","عطيني الروابط","كاع الروابط","بغيت الروابط"]):
        sources, info, found, clean = get_all_sources(text)
        return (f"هاهما كاع الروابط الحقيقية ديال {clean}:\n{sources}" if clean else "روابط ديال من؟ 😄"), None
    if image:
        content = [{"type": "text", "text": text},
                   {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encode_image(image)}"}}]
        messages = [{"role": "system", "content": get_system_prompt(today_str)}] + get_text_messages() + [{"role": "user", "content": content}]
        response, error = call_groq(messages, is_image=True)
        return (f"🚨 خطأ: {error}" if error else response), None
    if has(text, ["شكون","من هو","واش كتعرف","تعريف","who is","عطيني التعريف"]):
        sources, info, found, clean = get_all_sources(text)
        if not found:
            return f"ما لقيتش تعريف مؤكد ديال '{clean}'، ولكن هاهما الروابط لتحت:{sources}", None
        messages = [{"role": "system", "content": f"{get_system_prompt(today_str)}\nعطي التعريف ديال {clean} من: {info}"}] + get_text_messages()
        response, error = call_groq(messages)
        base = f"التعريف ديال {clean}:\n\n{info}" if error else f"التعريف ديال {clean}:\n\n{info}\n\n{response}"
        return base + sources, None
    messages = [{"role": "system", "content": get_system_prompt(today_str)}] + get_text_messages()
    response, error = call_groq(messages)
    if error: return f"🚨 خطأ: {error}", None
    if has(text, ["ما فهمتش","مافهمتش","فيديو","video","وريني","كيفاش","شرح"]):
        response += f"\n\n🎥 **فيديو نيشان:**\n{get_youtube_direct(text)}"
    return response, None
def process(text, image=None, autoplay=False):
    add_message("user", f"[صورة] {text}" if image else text)
    with st.chat_message("user"): st.markdown(text)
    with st.spinner("كنفكر..."):
        response, img = answer(text, image)
    audio = text_to_speech(response, detect_language(text))
    audio_bytes = audio.getvalue() if audio else None
    with st.chat_message("assistant"):
        st.markdown(response)
        if img:
            st.image(img); st.session_state.last_image = img
            st.download_button("📥 تحميل الصورة", img, "image.png", key=f"dl_{time.time()}")
        if audio_bytes: st.audio(audio_bytes, format="audio/mp3", autoplay=autoplay)
    add_message("assistant", response, image=img, audio=audio_bytes)

# نهاية الجزء 4
# ---------- صفحة المكالمة المباشرة بوحدها ----------
if st.session_state.show_call:
    today_str, _ = get_today_info()
    call_html = """
    <style>
    * {box-sizing:border-box;}
    body {margin:0; font-family:sans-serif; text-align:center; background:transparent;}
    .star {width:220px; height:220px; margin:20px auto 10px auto;
      clip-path: polygon(50% 0%, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%);
      background: linear-gradient(180deg,#7ec8ff 0%,#1a73e8 45%,#ffffff 55%,#1a73e8 65%,#0b3d91 100%);
      background-size:100% 220%; animation: sea 3s ease-in-out infinite alternate;}
    @keyframes sea {from {background-position:50% 0%; transform:scale(1);}
      to {background-position:50% 100%; transform:scale(1.06);}}
    #status {color:white; font-size:18px; font-weight:bold; min-height:26px; padding:0 10px;}
    #reply {color:white; font-size:16px; min-height:24px; padding:2px 10px;}
    .bar {display:flex; align-items:center; gap:8px; padding:10px;}
    .btn {width:56px; height:56px; min-width:56px; border-radius:50%; border:none;
      font-size:24px; cursor:pointer; display:flex; align-items:center; justify-content:center;}
    #close {background:black; color:white;}
    #mute {background:white; color:black;}
    .pill {flex:1; min-width:0; display:flex; align-items:center; background:white;
      border-radius:999px; height:56px; padding:0 6px 0 16px;}
    .pill input {flex:1; border:none; outline:none; font-size:17px; min-width:0; width:100%;}
    #plus {width:44px; height:44px; min-width:44px; border-radius:50%; border:none;
      background:transparent; font-size:28px; cursor:pointer;}
    </style>
    <div class="star"></div>
    <div id="status">كنسمعك... هضر</div>
    <div id="reply"></div>
    <div class="bar">
      <button class="btn" id="close">✕</button>
      <button class="btn" id="mute"></button>
      <div class="pill">
        <input id="txt" placeholder="اسأل RAM Bot">
        <button id="plus">+</button>
      </div>
    </div>
    <input type="file" id="file" accept="image/*" style="display:none">
    <script>
    const KEY = __KEY__;
    const SYSTEM = __SYSTEM__;
    const MIC_ON = '<svg width="26" height="26" viewBox="0 0 24 24" fill="black"><path d="M12 14a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v5a3 3 0 0 0 3 3z"/><path d="M17 11a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11z"/></svg>';
    const MIC_OFF = '<svg width="26" height="26" viewBox="0 0 24 24" fill="black"><path d="M12 14a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v5a3 3 0 0 0 3 3z"/><path d="M17 11a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11z"/><line x1="3" y1="3" x2="21" y2="21" stroke="black" stroke-width="2"/></svg>';
    let history = [{role:"system", content: SYSTEM + " هادي مكالمة صوتية. جاوب غير على آخر سؤال في جملة وحدة قصيرة بالدارجة. إلا بدل المستخدم الموضوع، نسى الموضوع القديم نهائيا وجاوب غير على الموضوع الجديد. ما تخلطش جوج مواضيع، ما تعاودش الهضرة، وسالي وسكت."}];
    let active = true, speaking = false, muted = false, busy = false, speakId = 0, busySince = 0;
    let lastAsked = "", lastAskedAt = 0, errorUntil = 0;
    const status = document.getElementById("status");
    const replyBox = document.getElementById("reply");
    const muteBtn = document.getElementById("mute");
    muteBtn.innerHTML = MIC_ON;
    let micStream = null, audioCtx = null, analyser = null, recorder = null;
    let recording = false, chunks = [], recordStart = 0, lastLoud = 0, heardSpeech = false;
    function showError(msg) {
      errorUntil = Date.now() + 15000;
      status.textContent = "خطأ: " + msg;
    }
    async function groqOne(model, messages) {
      const body = {model:model, messages:messages, max_tokens:800, temperature:0.7};
      if (model.includes("gpt-oss")) body.reasoning_effort = "low";
      const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method:"POST",
        headers:{"Content-Type":"application/json", "Authorization":"Bearer " + KEY},
        body: JSON.stringify(body)
      });
      const data = await r.json();
      if (!r.ok || !data.choices) throw new Error((data.error && data.error.message) || ("HTTP " + r.status));
      return data.choices[0].message.content;
    }
    async function groq(messages) {
      const short = [messages[0]].concat(messages.slice(-2));
      let lastErr = null;
      for (const model of ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]) {
        try {
          const reply = await groqOne(model, short);
          if (reply && reply.trim()) return reply;
        } catch(e) { lastErr = e; }
      }
      throw lastErr || new Error("جواب خاوي");
    }
    async function ask(text) {
      text = (text || "").trim();
      if (busy || !text) return;
      if (text === lastAsked && Date.now() - lastAskedAt < 8000) return;
      lastAsked = text; lastAskedAt = Date.now();
      busy = true; busySince = Date.now();
      status.textContent = "كنفكر...";
      replyBox.textContent = "";
      history.push({role:"user", content:text});
      try {
        const reply = await groq(history);
        history.push({role:"assistant", content:reply});
        speak(reply);
      } catch(err) {
        busy = false;
        showError(err.message);
      }
    }
    async function askImage(dataUrl) {
      if (busy) return;
      busy = true; busySince = Date.now();
      status.textContent = "كنشوف التصويرة...";
      try {
        const reply = await groqOne("meta-llama/llama-4-scout-17b-16e-instruct", [
          {role:"system", content: SYSTEM + " جاوب قصير بالدارجة."},
          {role:"user", content:[
            {type:"text", text:"شنو كاين في هاد التصويرة؟"},
            {type:"image_url", image_url:{url:dataUrl}}]}]);
        history.push({role:"assistant", content:reply});
        speak(reply);
      } catch(err) {
        busy = false;
        showError(err.message);
      }
    }
    async function transcribe(blob) {
      busy = true; busySince = Date.now();
      status.textContent = "كنسمع شنو قلتي...";
      try {
        const form = new FormData();
        form.append("file", blob, "voice.webm");
        form.append("model", "whisper-large-v3-turbo");
        form.append("language", "ar");
        form.append("prompt", "هادي دارجة مغربية. السلام عليكم، كيفاش، شنو، بغيت، واخا.");
        const r = await fetch("https://api.groq.com/openai/v1/audio/transcriptions", {
          method:"POST",
          headers:{"Authorization":"Bearer " + KEY},
          body: form
        });
        const data = await r.json();
        if (!r.ok) throw new Error((data.error && data.error.message) || ("HTTP " + r.status));
        busy = false;
        const text = (data.text || "").trim();
        if (text.length > 1) ask(text);
        else status.textContent = "كنسمعك... هضر";
      } catch(err) {
        busy = false;
        showError(err.message);
      }
    }
    // نهاية الجزء 5
    function startUtterance() {
      if (recording || !micStream) return;
      chunks = [];
      try { recorder = new MediaRecorder(micStream); }
      catch(e) { showError("التسجيل ما خدامش في هاد المتصفح"); return; }
      recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
      recorder.onstop = () => {
        recording = false;
        const blob = new Blob(chunks, {type: recorder.mimeType || "audio/webm"});
        if (heardSpeech && blob.size > 3000 && active && !muted) transcribe(blob);
      };
      recorder.start();
      recording = true;
      recordStart = Date.now();
      lastLoud = Date.now();
      heardSpeech = false;
    }
    function stopUtterance() {
      if (recorder && recording) { try { recorder.stop(); } catch(e) { recording = false; } }
    }
    async function startMic() {
      if (micStream) return;
      try {
        micStream = await navigator.mediaDevices.getUserMedia({
          audio: {echoCancellation:true, noiseSuppression:true, autoGainControl:true}
        });
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        const source = audioCtx.createMediaStreamSource(micStream);
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 1024;
        source.connect(analyser);
        status.textContent = "كنسمعك... هضر";
        watchVoice();
      } catch(e) {
        showError("الميكرو محبوس، سمح بيه في المتصفح الفوق");
      }
    }
    function watchVoice() {
      if (!active) return;
      requestAnimationFrame(watchVoice);
      if (!analyser || muted || busy || speaking) return;
      const data = new Uint8Array(analyser.fftSize);
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (let i = 0; i < data.length; i++) {
        const v = (data[i] - 128) / 128;
        sum += v * v;
      }
      const level = Math.sqrt(sum / data.length);
      const now = Date.now();
      if (level > 0.035) {
        if (!recording) startUtterance();
        heardSpeech = true;
        lastLoud = now;
      }
      if (recording && heardSpeech && now - lastLoud > 1200) stopUtterance();
      if (recording && now - recordStart > 20000) stopUtterance();
    }
    async function speak(text) {
      speaking = true; busySince = Date.now();
      const myId = ++speakId;
      const clean = text.replace(/[*#_`]/g, "").trim() || "واخا";
      replyBox.textContent = clean;
      status.textContent = "كنهضر...";
      let done = false;
      const finish = () => {
        if (done || myId !== speakId) return;
        done = true;
        speaking = false; busy = false;
        if (Date.now() > errorUntil) status.textContent = "كنسمعك... هضر";
      };
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          const r = await fetch("https://api.groq.com/openai/v1/audio/speech", {
            method:"POST",
            headers:{"Content-Type":"application/json", "Authorization":"Bearer " + KEY},
            body: JSON.stringify({model:"canopylabs/orpheus-arabic-saudi", voice:"fahad",
                                  input: clean.slice(0, 300), response_format:"wav"})
          });
          if (!r.ok) {
            let msg = "HTTP " + r.status;
            try { const d = await r.json(); msg = (d.error && d.error.message) || msg; } catch(e) {}
            throw new Error(msg);
          }
          const blob = await r.blob();
          if (blob.size < 1000) throw new Error("الصوت خاوي");
          const audio = new Audio(URL.createObjectURL(blob));
          window.currentAudio = audio;
          audio.volume = 1;
          audio.onended = finish;
          audio.onerror = finish;
          await audio.play();
          return;
        } catch(e) {
          if (attempt === 1) showError("الصوت: " + e.message);
        }
      }
      finish();
    }
    setInterval(() => {
      if (!active || muted) return;
      if (busy && Date.now() - busySince > 60000) {
        busy = false; speaking = false;
        status.textContent = "كنسمعك... هضر";
      }
    }, 3000);
    muteBtn.onclick = () => {
      muted = !muted;
      muteBtn.innerHTML = muted ? MIC_OFF : MIC_ON;
      if (muted) {
        heardSpeech = false;
        stopUtterance();
        status.textContent = "الميكرو مقطوع";
      } else {
        status.textContent = "كنسمعك... هضر";
        startMic();
      }
    };
    document.getElementById("close").onclick = () => {
      active = false; speaking = false;
      heardSpeech = false;
      stopUtterance();
      if (micStream) micStream.getTracks().forEach(t => t.stop());
      try { window.parent.location.reload(); }
      catch(e) { status.textContent = "تسالات المكالمة، عاود حمل الصفحة باش ترجع"; }
    };
    const txt = document.getElementById("txt");
    txt.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && txt.value.trim()) {
        const v = txt.value.trim(); txt.value = "";
        ask(v);
      }
    });
    const file = document.getElementById("file");
    document.getElementById("plus").onclick = () => file.click();
    file.onchange = () => {
      if (!file.files[0]) return;
      const reader = new FileReader();
      reader.onload = () => askImage(reader.result);
      reader.readAsDataURL(file.files[0]);
    };
    startMic();
    </script>
    """
    call_html = call_html.replace("__KEY__", json.dumps(GROQ_KEY))
    call_html = call_html.replace("__SYSTEM__", json.dumps(get_system_prompt(today_str)))
    components.html(call_html, height=510)
    st.stop()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("image"): st.image(msg["image"])
        st.markdown(msg["content"])
        if msg.get("audio"): st.audio(msg["audio"], format="audio/mp3")

if st.session_state.messages:
    if st.button("🗑️ مسح المحادثة", use_container_width=True):
        if st.session_state.conversation_id:
            delete_conversation(st.session_state.conversation_id)
        st.session_state.messages = []
        st.session_state.conversation_id = None
        st.session_state.last_topic = ""
        st.rerun()

if st.session_state.show_plus:
    st.markdown('<p class="section-title">📸❓ سؤال بالصورة</p>', unsafe_allow_html=True)
    uploaded_file = st.file_uploader("Upload", type=["png","jpg","jpeg"], label_visibility="collapsed",
                                     key=f"uploader_{st.session_state.uploader_key}")
    if uploaded_file:
        st.session_state.uploaded_image = uploaded_file
        st.session_state.last_image = uploaded_file
        st.image(uploaded_file, width=200)
    img_q = st.text_input("سول على الصورة...", key=f"img_q_{st.session_state.chat_key}")
    if st.button("صيفط السؤال على الصورة", use_container_width=True):
        image_to_use = st.session_state.uploaded_image or st.session_state.last_image
        if img_q and image_to_use:
            process(img_q, image=image_to_use)
            st.session_state.uploaded_image = None
            st.session_state.uploader_key += 1; st.session_state.chat_key += 1
            st.session_state.show_plus = False; st.rerun()
        else:
            st.warning("⚠️ رفع صورة وكتب السؤال الأول")

if st.session_state.show_mic:
    st.markdown('<p class="section-title">🎤 هضر</p>', unsafe_allow_html=True)
    audio_value = st.audio_input(" ", label_visibility="collapsed", key=f"audio_{st.session_state.chat_key}")
    if audio_value:
        h = hashlib.md5(audio_value.getvalue()).hexdigest()
        if h != st.session_state.last_audio_hash:
            st.session_state.last_audio_hash = h
            with st.spinner("كنسمعك..."):
                user_text = speech_to_text(audio_value)
            if user_text:
                st.session_state.show_mic = False
                process(user_text); st.rerun()

st.markdown('<div class="footer">صنع بـ ❤️ بواسطة رضا مالكي</div>', unsafe_allow_html=True)

with st.container(key="chatbar"):
    c_call, c_mic, c_text, c_plus = st.columns([1, 1, 5, 1])
    with c_call:
        if st.button("", icon=":material/graphic_eq:"):
            if use_daily_call() == -1:
                st.error("سالات ليك مكالمات اليوم ⭐")
            else:
                st.session_state.show_call = True
                st.session_state.show_mic = False; st.rerun()
    with c_mic:
        if st.button("", icon=":material/mic:"):
            st.session_state.show_mic = not st.session_state.show_mic
            st.session_state.show_call = False; st.rerun()
    with c_text:
        prompt = st.text_input("اسأل RAM Bot", placeholder="اسأل RAM Bot",
                               label_visibility="collapsed", key=f"main_{st.session_state.chat_key}")
    with c_plus:
        if st.button("+"):
            st.session_state.show_plus = not st.session_state.show_plus; st.rerun()

if prompt:
    st.session_state.chat_key += 1
    process(prompt); st.rerun()

# نهاية الكود كامل
