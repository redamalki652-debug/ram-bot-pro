import streamlit as st
from groq import Groq
import base64
import requests
import urllib.parse
from gtts import gTTS
from io import BytesIO
import speech_recognition as sr
from langdetect import detect
import hashlib
import re
import random
import time
import wave
from datetime import datetime
import xml.etree.ElementTree as ET
try:
    from zoneinfo import ZoneInfo
except:
    ZoneInfo = None
try:
    from streamlit_webrtc import webrtc_streamer, WebRtcMode
    WEBRTC_OK = True
except:
    WEBRTC_OK = False
try:
    from pydub import AudioSegment
    PYDUB_OK = True
except:
    PYDUB_OK = False

st.set_page_config(page_title="RAM Bot v1.0", page_icon="⭐", layout="centered")

try:
    client = Groq(api_key=st.secrets["GROQ_KEY"])
except:
    st.error("🚨 الـ GROQ_KEY ماشي موجود. مشي للـ Settings > Secrets")
    st.stop()

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "")
if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("🚨 زيد SUPABASE_URL و SUPABASE_KEY في Settings > Secrets")
    st.stop()

recognizer = sr.Recognizer()

# ---------- Supabase ----------
def sb_headers(token=None):
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {token or SUPABASE_KEY}", "Content-Type": "application/json"}

def username_to_email(username):
    return f"{username.strip().lower()}@rambot.app"

def valid_username(username):
    return re.fullmatch(r"[a-zA-Z0-9_]{3,20}", username.strip()) is not None

def auth_request(path, username, password):
    try:
        r = requests.post(f"{SUPABASE_URL}/auth/v1/{path}", headers=sb_headers(),
                          json={"email": username_to_email(username), "password": password}, timeout=10)
        data = r.json()
        if r.status_code >= 400:
            return None, data.get("msg") or data.get("message") or data.get("error_description") or "وقع خطأ"
        return data, None
    except Exception as e:
        return None, str(e)

def load_conversations():
    try:
        r = requests.get(f"{SUPABASE_URL}/rest/v1/conversations?select=id,title&order=created_at.desc",
                         headers=sb_headers(st.session_state.access_token), timeout=10)
        return r.json() if r.status_code == 200 else []
    except:
        return []

def create_conversation(title):
    try:
        r = requests.post(f"{SUPABASE_URL}/rest/v1/conversations",
                          headers={**sb_headers(st.session_state.access_token), "Prefer": "return=representation"},
                          json={"user_id": st.session_state.user_id, "title": title[:60]}, timeout=10)
        data = r.json()
        return data[0]["id"] if r.status_code in (200, 201) and data else None
    except:
        return None

def load_messages(cid):
    try:
        r = requests.get(f"{SUPABASE_URL}/rest/v1/messages?select=role,content&conversation_id=eq.{cid}&order=created_at.asc",
                         headers=sb_headers(st.session_state.access_token), timeout=10)
        return r.json() if r.status_code == 200 else []
    except:
        return []

def save_message(role, content):
    if not st.session_state.get("conversation_id"):
        return
    try:
        requests.post(f"{SUPABASE_URL}/rest/v1/messages",
                      headers={**sb_headers(st.session_state.access_token), "Prefer": "return=minimal"},
                      json={"conversation_id": st.session_state.conversation_id, "user_id": st.session_state.user_id,
                            "role": role, "content": str(content)[:8000]}, timeout=10)
    except:
        pass

def delete_conversation(cid):
    try:
        requests.delete(f"{SUPABASE_URL}/rest/v1/conversations?id=eq.{cid}",
                        headers=sb_headers(st.session_state.access_token), timeout=10)
    except:
        pass

# ---------- Session ----------
for k, v in {"messages": [], "uploaded_image": None, "uploader_key": 0, "chat_key": 0,
             "last_image": None, "last_audio_hash": None, "last_topic": "",
             "user_id": None, "username": None, "access_token": None,
             "conversation_id": None, "auth_mode": None,
             "call_mode": False, "mic_muted": False, "call_state": "listening",
             "call_pcm": b"", "call_speech": False, "call_silence": 0,
             "call_rate": 48000, "call_last_reply": "",
             "call_audio": None, "speaking_until": 0,
             "show_plus": False, "show_mic": False}.items():
    if k not in st.session_state:
        st.session_state[k] = v

st.markdown("""
<style>
.stApp {background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);}
.card {background: white; padding: 2rem; border-radius: 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.3); margin-bottom: 1rem; text-align: center;}
.card h1 {color: #667eea; margin: 0; font-size: 2.2rem;}
.welcome {background: white; padding: 2.5rem 2rem; border-radius: 25px; box-shadow: 0 15px 40px rgba(0,0,0,0.35); margin: 1rem 0; text-align: center;}
.welcome .hello {font-size: 3rem; margin: 0;}
.welcome h2 {color: #667eea; font-size: 2.4rem; margin: 0.3rem 0;}
.welcome h3 {color: #764ba2; font-size: 1.6rem; margin: 0; letter-spacing: 2px;}
.welcome p {color: #666; font-size: 1.05rem;}
.section-title {color: white; font-size: 1.5rem; font-weight: bold; margin-top: 1rem;}
.footer {text-align: center; color: white; font-size: 1.1rem; margin: 1rem 0; font-weight: bold;}
div.stButton > button {border-radius: 15px; font-size: 1.2rem; font-weight: bold; padding: 0.7rem;}
div[data-testid="stChatInput"] {border-radius: 999px; box-shadow: 0 4px 20px rgba(0,0,0,0.25);}
[data-testid="stAudio"] {display:none !important;}
.star-wrap {text-align:center; padding:3rem 0 1.5rem 0;}
.star {display:inline-block; width:240px; height:240px;
  clip-path: polygon(50% 0%, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%);
  background: linear-gradient(160deg, #0b4f9e 0%, #1e6fd9 28%, #7fc4ff 48%, #ffffff 56%, #a8d4ff 70%, #0b4f9e 100%);
  background-size: 220% 220%;
  animation: sea 5s ease-in-out infinite, pulse 1.6s ease-in-out infinite;
  filter: drop-shadow(0 12px 30px rgba(11,79,158,0.45));}
.star-speaking {animation: sea 2s ease-in-out infinite, pulse 0.8s ease-in-out infinite;}
.star-thinking {animation: sea 1.2s linear infinite, pulse 0.6s ease-in-out infinite;}
.star-muted {filter: grayscale(1) opacity(0.4); animation: none; transform: scale(0.8);}
@keyframes sea {0%{background-position:0% 20%}50%{background-position:100% 80%}100%{background-position:0% 20%}}
@keyframes pulse {0%{transform:scale(1)}50%{transform:scale(1.08)}100%{transform:scale(1)}}
.call-status {color:white; text-align:center; font-size:1.3rem; font-weight:bold;}
.call-reply {color:white; text-align:center; font-size:1.1rem; padding:0 1rem;}
</style>
<div class="card"><h1>⭐ RAM Bot v1.0</h1><p><b>المطور:</b> رضا مالكي</p></div>
""", unsafe_allow_html=True)

# ---------- Login ----------
if not st.session_state.user_id:
    st.markdown("""
    <div class="welcome">
        <p class="hello">👋</p>
        <h2>مرحبا بيك</h2>
        <h3>HELLO</h3>
        <p>دخل لحسابك باش تكمل المحادثات ديالك، ولا صايب حساب جديد في ثواني ✨</p>
    </div>
    """, unsafe_allow_html=True)
    if st.session_state.auth_mode is None:
        if st.button("🔑 تسجيل الدخول", use_container_width=True, type="primary"):
            st.session_state.auth_mode = "login"; st.rerun()
        if st.button("✨ صايب حساب جديد", use_container_width=True):
            st.session_state.auth_mode = "signup"; st.rerun()
    else:
        is_login = st.session_state.auth_mode == "login"
        st.markdown(f'<p class="section-title">{"🔑 تسجيل الدخول" if is_login else "✨ صايب حساب جديد"}</p>', unsafe_allow_html=True)
        username = st.text_input("👤 اسم المستخدم", placeholder="مثلا: reda_2026", help="حروف إنجليزية وأرقام و _ فقط، من 3 حتى 20")
        password = st.text_input("🔒 كلمة السر", type="password", placeholder="6 حروف على الأقل")
        if st.button("دخل 🚀" if is_login else "صايب الحساب 🚀", use_container_width=True, type="primary"):
            if not valid_username(username):
                st.error("❌ اسم المستخدم خاصو يكون حروف إنجليزية وأرقام و _ فقط، من 3 حتى 20")
            elif len(password) < 6:
                st.error("❌ كلمة السر خاصها 6 حروف على الأقل")
            else:
                path = "token?grant_type=password" if is_login else "signup"
                data, err = auth_request(path, username, password)
                if err:
                    if is_login: st.error("❌ اسم المستخدم ولا كلمة السر غلط")
                    elif "already" in err.lower() or "registered" in err.lower(): st.error("❌ هاد اسم المستخدم مأخوذ، جرب واحد آخر")
                    else: st.error(f"❌ {err}")
                elif data.get("access_token"):
                    st.session_state.access_token = data["access_token"]
                    st.session_state.user_id = data["user"]["id"]
                    st.session_state.username = username.strip().lower()
                    st.session_state.auth_mode = None
                    st.rerun()
                else:
                    st.success("✅ تصايب الحساب، دابا دخل من تسجيل الدخول")
                    st.session_state.auth_mode = "login"
        if st.button("⬅️ رجوع", use_container_width=True):
            st.session_state.auth_mode = None; st.rerun()
    st.stop()

# ---------- Sidebar ----------
with st.sidebar:
    st.write(f"👤 **{st.session_state.username}**")
    if st.button("➕ محادثة جديدة", use_container_width=True):
        st.session_state.messages = []; st.session_state.conversation_id = None; st.session_state.last_topic = ""; st.rerun()
    st.divider()
    for conv in load_conversations():
        if st.button(f"💬 {conv['title']}", key=f"conv_{conv['id']}", use_container_width=True):
            st.session_state.conversation_id = conv["id"]
            st.session_state.messages = load_messages(conv["id"])
            st.rerun()
    st.divider()
    if st.session_state.conversation_id and st.button("🗑️ مسح هاد المحادثة", use_container_width=True):
        delete_conversation(st.session_state.conversation_id)
        st.session_state.messages = []; st.session_state.conversation_id = None; st.rerun()
    if st.button("🚪 خروج", use_container_width=True):
        for k in ["user_id", "username", "access_token", "conversation_id"]:
            st.session_state[k] = None
        st.session_state.messages = []; st.session_state.call_mode = False; st.rerun()

def add_message(role, content, image=None, audio=None):
    if role == "user" and not st.session_state.conversation_id:
        st.session_state.conversation_id = create_conversation(content)
    msg = {"role": role, "content": content}
    if image: msg["image"] = image
    if audio: msg["audio"] = audio
    st.session_state.messages.append(msg)
    save_message(role, content)

# ---------- Helpers ----------
IMAGE_TRIGGERS = ["ولد ليا","ولدليا","ولد لي","صاوب ليا","صايب ليا","صيب ليا","دير ليا صورة","ديرليا صورة","دير ليا تصويرة","رسم ليا","ارسم ليا","بغيت صورة","بغيت تصويرة","عطيني صورة","عطيني تصويرة","اصنع صورة","أنشئ صورة","ارسم","توليد صورة","صورة ديال","تصويرة ديال","sawb lia","sayb lia","bghit tsawra","bghit soura","génère une image","crée une image","dessine","generate an image","create an image","make a picture","draw","image of","picture of","genera una imagen","dibuja","zeichne","disegna","desenha","нарисуй"]
IMAGE_HINTS = ["صورة","صوره","تصويرة","رسم","image","photo","picture","draw","dessin","tsawra","soura","imagen","bild","immagine","imagem","resim"]

def need_generate_image(text):
    t = text.lower()
    if any(w in t for w in IMAGE_TRIGGERS): return True
    if not any(h in t for h in IMAGE_HINTS): return False
    try:
        r = client.chat.completions.create(messages=[
            {"role": "system", "content": "Is the user asking you to create/generate/draw an image? Reply exactly YES or NO."},
            {"role": "user", "content": text}], model="openai/gpt-oss-120b", temperature=0, max_tokens=5)
        return r.choices[0].message.content.strip().upper().startswith("YES")
    except:
        return False

def get_today_info():
    try:
        now = datetime.now(ZoneInfo("Africa/Casablanca")) if ZoneInfo else datetime.now()
    except:
        now = datetime.now()
    days = ["الاثنين","الثلاثاء","الأربعاء","الخميس","الجمعة","السبت","الأحد"]
    months = ["يناير","فبراير","مارس","أبريل","ماي","يونيو","يوليوز","غشت","شتنبر","أكتوبر","نونبر","دجنبر"]
    return now, f"{days[now.weekday()]} {now.day} {months[now.month-1]} {now.year}", f"{now.day}/{now.month}/{now.year}"

def has(text, words):
    return any(w in text.lower() for w in words)

def get_latest_news(query="العالم"):
    try:
        q = urllib.parse.quote(query if query and query != "العالم" else "world")
        for lang, country in [('ar','MA'),('fr','FR'),('en','US')]:
            try:
                r = requests.get(f"https://news.google.com/rss/search?q={q}&hl={lang}&gl={country}&ceid={country}:{lang}", timeout=8, headers={"User-Agent": "Mozilla/5.0"})
                root = ET.fromstring(r.content)
                items = [f"📰 {i.find('title').text}" for i in root.findall(".//item")[:5] if i.find("title") is not None]
                if items: return "\n\n".join(items)
            except:
                continue
    except:
        pass
    return None

def get_system_prompt(today_str):
    return f"""نتا RAM Bot v1.0، مساعد ذكي و صاحب.
المطور ديالك هو رضا مالكي، هو اللي صاوبك، وهادا أول إصدار ديالك.
اليوما هو {today_str}، في المغرب.
المستخدم اللي كيهضر معاك سميتو {st.session_state.username}.
جاوب على قد السؤال نيشان، قرا الرسالة مزيان، وهضر باللغة اللي هضر بيها المستخدم.
إلا طلب التعريف عطيه التعريف هو الأول، وإلا طلب الروابط عطيه الروابط الحقيقية.
كون طبيعي، حنين، وذكي."""

lang_map_tts = {'ar':'ar','fr':'fr','en':'en','es':'es','de':'de'}
def detect_language(text):
    try:
        lang = detect(text)
        for code in ['ar','fr','es','de']:
            if lang.startswith(code): return code
        return 'en'
    except:
        return 'ar'

def encode_image(image):
    data = image if isinstance(image, bytes) else image.getvalue()
    return base64.b64encode(data).decode('utf-8')

def text_to_speech(text, lang):
    try:
        clean = re.sub(r'https?://\S+', ' ', text)
        clean = re.sub(r'\[.*?\]\(.*?\)', ' ', clean)
        clean = re.sub(r'[*#_`>|-]', ' ', clean)
        clean = re.sub(r'[^\w\s.,!؟?،\u0600-\u06FF]', ' ', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()[:600]
        if not clean: return None
        full = BytesIO()
        for i in range(0, len(clean), 180):
            fp = BytesIO()
            gTTS(text=clean[i:i+180], lang=lang_map_tts.get(lang,'ar')).write_to_fp(fp)
            full.write(fp.getvalue())
        full.seek(0)
        if PYDUB_OK:
            try:
                seg = AudioSegment.from_file(BytesIO(full.getvalue()), format="mp3") + 12
                out = BytesIO()
                seg.export(out, format="mp3")
                out.seek(0)
                return out
            except:
                pass
        return full
    except:
        return None

def speech_to_text(audio_bytes):
    with sr.AudioFile(audio_bytes) as source:
        audio = recognizer.record(source)
    for l in ['ar-MA','fr-FR','en-US']:
        try:
            return recognizer.recognize_google(audio, language=l)
        except:
            continue
    return ""

def generate_image(prompt):
    with st.spinner("⚡ كنرسم ليك الصورة..."):
        english_prompt = prompt
        try:
            tr = client.chat.completions.create(messages=[
                {"role": "system", "content": "Understand the image the user wants (any language, spelling mistakes ok), then write ONLY a detailed English image prompt for that subject. Keep famous names. Anime/cartoon/game subjects stay in original anime/cartoon style, never photorealistic. Real people/animals/places: add 'photorealistic, ultra detailed, sharp focus'. End with 'no text, no words, no logo, no watermark'."},
                {"role": "user", "content": prompt}], model="openai/gpt-oss-120b", temperature=0.3, max_tokens=250)
            english_prompt = tr.choices[0].message.content.strip()
        except:
            pass
        encoded = urllib.parse.quote(english_prompt)
        for attempt in range(5):
            seed = random.randint(1, 999999)
            try:
                r = requests.get(f"https://image.pollinations.ai/prompt/{encoded}?width=640&height=640&seed={seed}", timeout=90)
                if r.status_code == 200 and "image" in r.headers.get("Content-Type",""):
                    return r.content
                if r.status_code in (402,429,500,502,503,504) and attempt < 4:
                    wait = min(15 + attempt*10, 50)
                    st.info(f"⏳ الخدمة عامرة، كنتسنى {wait} ثانية... المحاولة {attempt+2} من 5")
                    time.sleep(wait); continue
                return f"Error: {r.status_code}"
            except Exception as e:
                if attempt == 4: return f"Error: {e}"
                time.sleep(10)
        return "الخدمة ديال الصور عامرة بزاف دابا، عاود جرب من بعد دقيقة 🙏"

def clean_name(query):
    for w in ["شكون هو","شكون هي","واش كتعرف","من هو","who is","شرح","فيديو","اخبار","عطيني التعريف ديال","التعريف ديال","عطيني كاع الروابط ديال","عطيني الروابط ديال","عطيني كاع الروابط","عطيني الروابط","عطيني روابط","كاع الروابط","الروابط كاملين","عطيني"]:
        query = query.replace(w, "")
    return query.strip()

def get_real_social_links(clean):
    fb = insta = yt = None
    for lang in ['en','ar','fr']:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php?action=parse&page={urllib.parse.quote(clean)}&prop=externallinks&format=json", timeout=5, headers={"User-Agent": "Mozilla/5.0"})
            for l in r.json().get("parse", {}).get("externallinks", []):
                if "facebook.com/" in l and not fb and "search" not in l and len(l) < 120 and "/posts/" not in l: fb = l
                if "instagram.com/" in l and not insta and "search" not in l and len(l) < 120: insta = l
                if "youtube.com/" in l and not yt and ("channel/" in l or "/@" in l or "/user/" in l): yt = l
            if fb or insta: break
        except:
            continue
    return fb, insta, yt

def get_youtube_direct(query):
    q = urllib.parse.quote(query)
    for base in ["https://inv.nadeko.net", "https://invidious.privacyredirect.com"]:
        try:
            data = requests.get(f"{base}/api/v1/search?q={q}&type=video", timeout=8).json()
            if data and "videoId" in data[0]:
                return f"https://www.youtube.com/watch?v={data[0]['videoId']}"
        except:
            continue
    return f"https://www.youtube.com/results?search_query={q}"

def get_wiki_direct(query):
    clean = clean_name(query) or st.session_state.get("last_topic","")
    wiki_link, wiki_title, info, found = f"https://ar.wikipedia.org/wiki/{urllib.parse.quote(clean)}", clean, None, False
    for lang in ['ar','fr','en']:
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean)}", timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("type") == "disambiguation": continue
                if data.get("extract") and len(data["extract"]) > 50:
                    info, found = data["extract"][:800], True
                if data.get("content_urls", {}).get("desktop"):
                    wiki_link = data["content_urls"]["desktop"]["page"]
                    wiki_title = data.get("title", clean)
                break
        except:
            continue
    if not found:
        try:
            d = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(clean)}&format=json&no_html=1", timeout=5).json()
            if d.get("AbstractText") and len(d["AbstractText"]) > 50:
                info, found = d["AbstractText"][:800], True
        except:
            pass
    if clean: st.session_state.last_topic = clean
    return info, wiki_link, wiki_title, clean, found

def get_all_sources(query):
    info, wiki_link, wiki_title, clean, found = get_wiki_direct(query)
    q = urllib.parse.quote(clean)
    fb, insta, yt = get_real_social_links(clean)
    video = yt or get_youtube_direct(clean)
    fb_text = f"[ {fb} ]({fb})" if fb else f"ما لقيتش صفحة رسمية، قلب هنا: https://www.facebook.com/search/top?q={q}"
    insta_text = f"[ {insta} ]({insta})" if insta else f"ما لقيتش حساب رسمي، قلب هنا: https://www.instagram.com/{q.replace(' ','').lower()}/"
    sources = f"""
---
📌 **كاع الروابط الحقيقية ديال {clean}:**

**1. 📖 ويكيبيديا:** [ {wiki_title} ]({wiki_link})

**2. 🎥 يوتيب:** {video}

**3. 🔍 جوجل:** https://www.google.com/search?q={q}

**4. 📘 فيسبوك:** {fb_text}

**5. 📸 انستغرام:** {insta_text}
"""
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
    now, today_str, today_short = get_today_info()
    if not image and need_generate_image(text):
        img = generate_image(text)
        if isinstance(img, bytes): return "تفضل الصورة 🎨", img
        return f"خطأ: {img}", None
    if has(text, ["انا هو المطور","انا المطور","انا اللي صاوبتك","انا رضا","i am your developer"]):
        return "وااااااو! 😲 واش بصح؟! انت هو رضا مالكي؟! انت هو المطور ديالي؟! شكرا بزاف حيت صاوبتني! راك واعر! شنو بغيتي نجربو اليوما؟", None
    if has(text, ["غانوريك تصويرة","غنوريك تصويرة","غادي نوريك","شوف هاد التصويرة"]):
        return "واخا، صيفطها ليا دابا، راني كنتسناك! ورك على + وطلعها 📸", None
    if has(text, ["شحال ليوما","شحال اليوم","شنو اليوم","اشمن نهار","تاريخ اليوم","quel jour","what day","what date"]):
        return f"اليوما هو {today_str}، يعني {today_short}.", None
    if has(text, ["اخبار","أخبار","شنو واقع","شنو طاري","شنو جديد","news","actualité"]):
        news = get_latest_news(text)
        return (f"هاهي الأخبار ديال اليوما {today_str}:\n\n{news}" if news else "ما لقيتش أخبار جديدة دابا."), None
    if has(text, ["عطيني كاع الروابط","عطيني الروابط","كاع الروابط","الروابط كاملين","بغيت الروابط","give me all links"]):
        sources, info, found, clean = get_all_sources(text)
        if not clean: return "روابط ديال من؟ قولي ليا الاسم 😄", None
        return f"هاهما كاع الروابط الحقيقية ديال {clean}:\n{sources}", None
    if image:
        user_content = [{"type": "text", "text": text},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encode_image(image)}"}}]
        messages = [{"role": "system", "content": get_system_prompt(today_str) + "\nإلا كانت تمارين حلها خطوة بخطوة."}] + get_text_messages() + [{"role": "user", "content": user_content}]
        response, error = call_groq(messages, is_image=True)
        return (f"🚨 خطأ: {error}" if error else response), None
    if has(text, ["شكون","من هو","واش كتعرف","تعريف","who is","c'est qui","عطيني التعريف"]):
        sources, info, found, clean = get_all_sources(text)
        if not found:
            return f"قلبت ليك على '{clean}' وما لقيتش شي شخصية مشهورة بهاد الاسم بالضبط. تأكد من الاسم.", None
        messages = [{"role": "system", "content": f"{get_system_prompt(today_str)}\nعطي التعريف ديال {clean} من هاد المعلومة: {info}"}] + get_text_messages()
        response, error = call_groq(messages)
        base = f"التعريف ديال {clean}:\n\n{info}" if error else f"التعريف ديال {clean}:\n\n{info}\n\n{response}"
        return base + sources, None
    messages = [{"role": "system", "content": get_system_prompt(today_str)}] + get_text_messages()
    response, error = call_groq(messages)
    if error: return f"🚨 خطأ: {error}", None
    if has(text, ["ما فهمتش","مافهمتش","فيديو","video","وريني","كيفاش","طريقة","شرح"]):
        response += f"\n\n🎥 **فيديو نيشان:**\n{get_youtube_direct(text)}"
    return response, None

def process(text, image=None):
    add_message("user", f"[صورة] {text}" if image else text)
    with st.chat_message("user"):
        st.markdown(text)
    with st.chat_message("assistant"):
        with st.spinner("كنفكر..."):
            response, img = answer(text, image)
        st.markdown(response)
        if img:
            st.image(img)
            st.session_state.last_image = img
            st.download_button("📥 تحميل الصورة", img, "image.png")
        audio = text_to_speech(response, detect_language(text))
        if audio: st.audio(audio, format="audio/mp3", autoplay=True)
    add_message("assistant", response, image=img)

# ---------- Call mode ⭐🌊 ----------
def pcm_to_wav(pcm, rate):
    buf = BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(pcm)
    buf.seek(0)
    return buf

def transcribe_call(pcm, rate):
    wav = pcm_to_wav(pcm, rate)
    try:
        wav.name = "call.wav"
        r = client.audio.transcriptions.create(file=wav, model="whisper-large-v3-turbo",
            prompt="Moroccan Darija Arabic speech. السلام عليكم، لاباس، شنو خبارك، بغيت، واخا، صافي")
        return r.text.strip()
    except:
        try:
            return speech_to_text(pcm_to_wav(pcm, rate))
        except:
            return ""

if st.session_state.call_mode:
    muted = st.session_state.mic_muted
    state = "muted" if muted else st.session_state.call_state
    status = {"listening": "🎤 كنسمعك... هضر", "thinking": "🤔 كنفكر...",
              "speaking": "🔊 كنجاوبك...", "muted": "🔇 الميكرو مسدود، ما كنسمع والو"}[state]
    st.markdown(f'<div class="star-wrap"><div class="star star-{state}"></div></div>'
                f'<p class="call-status">{status}</p>', unsafe_allow_html=True)
    if st.session_state.call_last_reply:
        st.markdown(f'<p class="call-reply">{st.session_state.call_last_reply}</p>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✕ قطع", use_container_width=True, type="primary"):
            st.session_state.call_mode = False; st.session_state.mic_muted = False
            st.session_state.call_pcm = b""; st.session_state.call_state = "listening"
            st.session_state.call_audio = None
            st.rerun()
    with col2:
        if st.button("🎤 حل الميكرو" if muted else "🔇 سد الميكرو", use_container_width=True):
            st.session_state.mic_muted = not muted
            st.session_state.call_pcm = b""; st.session_state.call_speech = False; st.session_state.call_silence = 0
            st.rerun()

    if not WEBRTC_OK:
        st.error("🚨 زيد streamlit-webrtc في requirements.txt ودير Commit")
        st.stop()

    ctx = webrtc_streamer(
        key="ram-call", mode=WebRtcMode.SENDONLY,
        media_stream_constraints={"audio": True, "video": False},
        rtc_configuration={"iceServers": [
            {"urls": ["stun:stun.l.google.com:19302", "stun:stun1.l.google.com:19302"]},
            {"urls": ["turn:openrelay.metered.ca:80", "turn:openrelay.metered.ca:443"],
             "username": "openrelayproject", "credential": "openrelayproject"}]},
        audio_receiver_size=1024)

    if st.session_state.get("call_audio"):
        st.audio(st.session_state.call_audio, format="audio/mp3", autoplay=True)
        if time.time() < st.session_state.get("speaking_until", 0):
            time.sleep(0.5)
            st.rerun()
        st.session_state.call_audio = None
        st.session_state.call_state = "listening"

    if ctx.state.playing and ctx.audio_receiver and not muted:
        try:
            frames = ctx.audio_receiver.get_frames(timeout=1)
        except:
            frames = []
        for frame in frames:
            try:
                arr = frame.to_ndarray()
                st.session_state.call_rate = frame.sample_rate
                if arr.ndim > 1: arr = arr[0]
                if arr.dtype.name in ("float32", "float64"):
                    arr = (arr * 32767).astype("int16")
                else:
                    arr = arr.astype("int16")
                rms = float((arr.astype("float64") ** 2).mean() ** 0.5) if len(arr) else 0
                st.session_state.call_pcm += arr.tobytes()
                if rms > 350:
                    st.session_state.call_speech = True
                    st.session_state.call_silence = 0
                elif st.session_state.call_speech:
                    st.session_state.call_silence += 1
            except:
                continue
        if st.session_state.call_speech and st.session_state.call_silence >= 25:
            pcm, rate = st.session_state.call_pcm, st.session_state.call_rate
            st.session_state.call_pcm = b""; st.session_state.call_speech = False; st.session_state.call_silence = 0
            user_text = transcribe_call(pcm, rate)
            if user_text:
                add_message("user", user_text)
                response, img = answer(user_text)
                add_message("assistant", response, image=img)
                st.session_state.call_last_reply = response
                audio = text_to_speech(response, detect_language(user_text))
                if audio:
                    st.session_state.call_audio = audio.getvalue()
                    st.session_state.speaking_until = time.time() + max(3, len(response) / 12)
                    st.session_state.call_state = "speaking"
            else:
                st.session_state.call_last_reply = "⚠️ سمعت صوت ولكن ما فهمتش، قرب للميكرو وعاود"
            st.rerun()
        elif frames:
            time.sleep(0.05); st.rerun()
    st.stop()

# ---------- Chat UI ----------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("image"): st.image(msg["image"])
        st.markdown(msg["content"])

# الأزرار حدا طابلو الكتبة: + للصورة، الميكرو، والزر الأزرق بالشرطات للمكالمة
col1, col2, col3 = st.columns(3)
with col1:
    if st.button("＋", use_container_width=True):
        st.session_state.show_plus = not st.session_state.show_plus; st.rerun()
with col2:
    if st.button("🎤", use_container_width=True):
        st.session_state.show_mic = not st.session_state.show_mic; st.rerun()
with col3:
    if st.button("🔵 |||", use_container_width=True, type="primary"):
        st.session_state.call_mode = True
        st.session_state.call_state = "listening"
        st.rerun()

# التعليق على الصورة، لداخل ديال +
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
        image_to_use = st.session_state.uploaded_image if st.session_state.uploaded_image else st.session_state.last_image
        if img_q and image_to_use:
            process(img_q, image=image_to_use)
            st.session_state.uploaded_image = None
            st.session_state.uploader_key += 1
            st.session_state.chat_key += 1
            st.session_state.show_plus = False
            st.rerun()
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

st.button("🗑️ مسح المحادثة", key=f"clear_{st.session_state.chat_key}",
          on_click=lambda: st.session_state.update(messages=[], conversation_id=None, last_topic=""))

st.markdown('<div class="footer">صنع بـ ❤️ بواسطة رضا مالكي</div>', unsafe_allow_html=True)

# طابلو واحد ديال الكتبة
prompt_text_only = st.chat_input("اسأل RAM Bot")
if prompt_text_only:
    process(prompt_text_only); st.rerun()
