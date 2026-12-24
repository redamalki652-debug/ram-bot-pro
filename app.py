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
from datetime import datetime
import xml.etree.ElementTree as ET
try:
    from zoneinfo import ZoneInfo
except:
    ZoneInfo = None

st.set_page_config(page_title="RAM Bot v3.9 AI", page_icon="🤖", layout="centered")

try:
    GROQ_KEY = st.secrets["GROQ_KEY"]
    client = Groq(api_key=GROQ_KEY)
except:
    st.error("🚨 الـ GROQ_KEY ماشي موجود. مشي للـ Settings > Secrets")
    st.stop()

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", "")

def save_to_supabase(user_message, bot_message):
    if not SUPABASE_URL or not SUPABASE_KEY:
        return
    try:
        requests.post(
            f"{SUPABASE_URL}/rest/v1/chats",
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {SUPABASE_KEY}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            json={
                "user_message": str(user_message)[:4000],
                "bot_message": str(bot_message)[:4000],
            },
            timeout=5,
        )
    except Exception:
        pass

recognizer = sr.Recognizer()

IMAGE_TRIGGERS = [
    "ولد ليا", "ولدليا", "ولد لي", "ولدلي", "ولد صورة", "ولد صوره",
    "صاوب ليا", "صايب ليا", "صيب ليا", "صايبليا", "صاوبليا", "صيبليا",
    "سايب ليا", "صايب لي", "صاوب لي", "صيب لي", "صايبلي", "صاوبلي",
    "دير ليا صورة", "دير ليا صوره", "ديرليا صورة", "ديرليا تصويرة",
    "دير ليا تصويرة", "دير ليا تصويره", "ديرلي تصويرة", "دير صورة",
    "رسم ليا", "رسمليا", "رسم لي", "ارسم ليا", "ارسملي",
    "بغيت صورة", "بغيت صوره", "بغيت تصويرة", "بغيت تصويره", "بغيت تسويرة",
    "عطيني صورة", "عطيني صوره", "عطيني تصويرة", "عطيني تصويره",
    "اصنع صورة", "اصنع لي صورة", "أنشئ صورة", "انشئ صورة", "اعمل صورة",
    "ارسم", "توليد صورة", "صورة ديال", "صوره ديال", "تصويرة ديال", "تصويره ديال",
    "تسويرة ديال", "صوار ديال", "تصاور ديال",
    "sawb lia", "sayb lia", "sib lia", "dir lia tsawra", "dir lia soura",
    "bghit tsawra", "bghit soura", "rsm lia", "wld lia",
    "génère une image", "genere une image", "génère moi une image",
    "crée une image", "cree une image", "crée moi une image", "cree moi une image",
    "fais une image", "fai une image", "dessine", "dessin moi", "génère", "genere",
    "image de", "photo de",
    "generate an image", "generate image", "generat image", "genrate image",
    "create an image", "create image", "creat image", "make an image",
    "make a picture", "make image", "draw", "generate", "image of", "picture of",
    "pic of", "photo of",
    "genera una imagen", "crea una imagen", "haz una imagen", "dibuja", "imagen de",
    "erstelle ein bild", "mach ein bild", "zeichne", "bild von",
    "crea un'immagine", "genera un'immagine", "disegna", "immagine di",
    "gera uma imagem", "cria uma imagem", "desenha", "imagem de",
    "bir resim oluştur", "resim çiz", "resim yap",
    "создай изображение", "нарисуй", "сгенерируй",
]

IMAGE_HINTS = [
    "صورة", "صوره", "تصويرة", "تصويره", "تسويرة", "تصاور", "صوار",
    "رسم", "ارسم", "دير ليا", "ديرليا", "بغيت", "عطيني",
    "image", "imag", "photo", "foto", "picture", "pic", "draw", "dessin",
    "tsawra", "taswira", "soura", "sora", "rsm",
    "imagen", "bild", "immagine", "imagem", "resim",
]

def need_generate_image(text):
    t = text.lower()
    if any(w in t for w in IMAGE_TRIGGERS):
        return True
    if not any(h in t for h in IMAGE_HINTS):
        return False
    try:
        r = client.chat.completions.create(
            messages=[
                {"role": "system", "content": "The user message may be in any language (Moroccan Darija, Arabic, French, English, Spanish...) and may contain spelling mistakes, for example: 'صيب ليا صوره ديال قط', 'ديرليا تصويره', 'bghit tsawra dyal ronaldo', 'fai moi une imag de chat', 'generat pic of a dog'. Decide ONLY this: is the user asking you to create/generate/draw an image? Reply with exactly YES or NO, nothing else. If the user is asking a question ABOUT an image, or wants to show you an image, reply NO."},
                {"role": "user", "content": text},
            ],
            model="openai/gpt-oss-120b",
            temperature=0,
            max_tokens=5,
        )
        return r.choices[0].message.content.strip().upper().startswith("YES")
    except:
        return False

def get_today_info():
    try:
        now = datetime.now(ZoneInfo("Africa/Casablanca")) if ZoneInfo else datetime.now()
    except:
        now = datetime.now()
    days_ar = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    months_ar = ["يناير", "فبراير", "مارس", "أبريل", "ماي", "يونيو", "يوليوز", "غشت", "شتنبر", "أكتوبر", "نونبر", "دجنبر"]
    day_name_ar = days_ar[now.weekday()]
    month_ar = months_ar[now.month - 1]
    return now, f"{day_name_ar} {now.day} {month_ar} {now.year}", f"{now.day}/{now.month}/{now.year}"

def need_date(text):
    words = ["شحال ليوما", "شحال اليوم", "شنو اليوم", "اشمن نهار", "تاريخ اليوم", "اليوم شحال", "quel jour", "what day", "what date", "today", "date"]
    return any(w in text.lower() for w in words)

def need_news(text):
    words = ["اخبار", "أخبار", "شنو واقع", "شنو طاري", "شنو جديد", "اخر الاخبار", "news", "actualité", "actu", "شنو واقع في العالم", "شنو واقع اليوما", "الاحداث"]
    return any(w in text.lower() for w in words)

def need_developer(text):
    words = ["انا هو المطور", "أنا هو المطور", "انا المطور", "انا اللي صاوبتك", "انا اللي صايبك", "انا رضا", "انا رضا مالكي", "je suis le développeur", "i am your developer"]
    return any(w in text.lower() for w in words)

def get_developer_response():
    return "وااااااو! 😲😲 واش بصح؟! انت هو رضا مالكي؟! انت هو المطور ديالي؟! والله ما تخيلت غادي نهضر معاك نتا نيشان! شكرا بزاف بزاف حيت صاوبتني و عطيتني الأخبار و الروابط و كلشي! راك واعر! قولي ليا دابا، شنو بغيتي نبدل ليك؟ ولا شنو بغيتي نجربو اليوما؟ راني فرحان بزاف حيت هضرت معاك!"

def need_show_image(text):
    words = ["غانوريك تصويرة", "غنوريك تصويرة", "غادي نوريك", "نوريك تصويرة", "ها التصويرة", "شوف هاد التصويرة", "je vais te montrer", "i will show you"]
    return any(w in text.lower() for w in words)

def need_all_links(text):
    words = ["عطيني كاع الروابط", "عطيني الروابط", "عطيني روابط", "كاع الروابط", "الروابط كاملين", "بغيت الروابط", "عطيني ليان", "give me all links", "donne moi les liens", "عطيني روابط"]
    return any(w in text.lower() for w in words)

def get_latest_news_no_link(query="العالم"):
    try:
        q = urllib.parse.quote(query if query and query != "العالم" else "world")
        for lang, country in [('ar', 'MA'), ('fr', 'FR'), ('en', 'US')]:
            try:
                url = f"https://news.google.com/rss/search?q={q}&hl={lang}&gl={country}&ceid={country}:{lang}"
                r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
                root = ET.fromstring(r.content)
                items = []
                for item in root.findall(".//item")[:5]:
                    title = item.find("title").text if item.find("title") is not None else ""
                    if title:
                        items.append(f"📰 {title}")
                if items:
                    return "\n\n".join(items)
            except:
                continue
    except:
        pass
    return None

def get_system_prompt(today_str):
    return f"""نتا RAM Bot v3.9، مساعد ذكي و صاحب، بحال Meta AI.
المطور ديالك هو رضا مالكي، هو اللي صاوبك.
اليوما هو {today_str}، في المغرب.
أهم قاعدة: جاوب على قد السؤال ديال المستخدم نيشان.
- إلا طلب التعريف، عطيه التعريف هو الأول، و تحت منو الروابط الحقيقية.
- إلا طلب كاع الروابط، عطيه غير الروابط الحقيقية نيشان، بلا رابط ديال البحث في جوجل.
- قرا الرسالة ديالو مزيان، و جاوب عليها هي نيشان.
- إلا قال نكتة، ضحك. إلا قال راني مقلق، واسيني. إلا قال راني فرحان، فرح معاه.
- هضر باللغة اللي هضر بيها هو.
- كون طبيعي، حنين، و ذكي.
"""

st.markdown("""
<style>
.stApp {background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);}
.card {background: white; padding: 2rem; border-radius: 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.3); margin-bottom: 1rem; text-align: center;}
.card h1 {color: #667eea; margin: 0; font-size: 2.2rem;}
.section-title {color: white; font-size: 1.5rem; font-weight: bold; margin-top: 1rem;}
.footer {text-align: center; color: white; font-size: 1.1rem; margin: 1rem 0; font-weight: bold;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="card">
    <h1>🤖 RAM Bot v3.9 ⚡ AI</h1>
    <p><b>المطور:</b> رضا مالكي</p>
</div>
""", unsafe_allow_html=True)

lang_map_tts = {'ar': 'ar', 'fr': 'fr', 'en': 'en', 'es': 'es', 'de': 'de'}

def detect_language(text):
    try:
        lang = detect(text)
        if lang.startswith('ar'): return 'ar'
        if lang.startswith('fr'): return 'fr'
        if lang.startswith('es'): return 'es'
        if lang.startswith('de'): return 'de'
        return 'en'
    except:
        return 'ar'

def encode_image(image):
    return base64.b64encode(image.getvalue()).decode('utf-8')

def clean_for_speech(text):
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'\[.*?\]\(.*?\)', ' ', text)
    text = re.sub(r'[*#_`>|-]', ' ', text)
    text = re.sub(r'[^\w\s.,!؟?،\u0600-\u06FF\u0750-\u077F]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:600]

def text_to_speech(text, lang):
    try:
        clean = clean_for_speech(text)
        if not clean: return None
        chunks = [clean[i:i+180] for i in range(0, len(clean), 180)]
        full = BytesIO()
        for c in chunks:
            tts = gTTS(text=c, lang=lang_map_tts.get(lang, 'ar'), slow=False)
            fp = BytesIO()
            tts.write_to_fp(fp)
            full.write(fp.getvalue())
        full.seek(0)
        return full
    except:
        return None

def speech_to_text(audio_bytes):
    with sr.AudioFile(audio_bytes) as source:
        audio = recognizer.record(source)
    try:
        for l in ['ar-MA', 'fr-FR', 'en-US']:
            try:
                return recognizer.recognize_google(audio, language=l)
            except: continue
        return ""
    except:
        return ""

def generate_image(prompt):
    with st.spinner("⚡ كنرسم ليك الصورة، يقدر يتسنى شوية إلا كانت الخدمة عامرة..."):
        clean_prompt = prompt
        for w in sorted(IMAGE_TRIGGERS, key=len, reverse=True):
            clean_prompt = re.sub(re.escape(w), "", clean_prompt, flags=re.IGNORECASE)
        clean_prompt = clean_prompt.strip(" :،.-")
        if not clean_prompt:
            clean_prompt = prompt
        english_prompt = clean_prompt
        try:
            tr = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": """The user wrote an image request in any language, possibly with spelling mistakes (for example Moroccan Darija: 'صيب ليا صوره ديال قط' or 'ديرليا تصويره ديال رونالدو'). First understand what image they really want, ignore the command words and the spelling mistakes, then write a detailed English image prompt for ONLY that subject. Reply with ONLY the English prompt, no explanation.

IMPORTANT RULES:
- Keep exactly what the user asked for, including names of famous people like Elon Musk, Cristiano Ronaldo or Lionel Messi. Do not add people or change the subject.
- If the subject is an anime, cartoon, video game, movie or TV series, or a character from one (for example Dragon Ball, Goku, Vegeta, Naruto, One Piece, Luffy, Pokemon, Pikachu, Spider-Man, Batman), describe the famous characters of that series in their original anime/cartoon style, with their known clothes, hair and colors. For example 'Dragon Ball' means Goku and Vegeta from the Dragon Ball anime series fighting with energy auras, NOT a ball, NOT a dragon, NOT a street. Never make anime subjects photorealistic.
- Only if the subject is a real person, animal, place or object, and the user did not ask for anime/cartoon/drawing, make it photorealistic: add 'photorealistic, ultra detailed, realistic face, natural skin, sharp focus, professional photography'.
- Always add at the end: 'no text, no words, no logo, no watermark'."""},
                    {"role": "user", "content": prompt},
                ],
                model="openai/gpt-oss-120b",
                temperature=0.3,
                max_tokens=250,
            )
            english_prompt = tr.choices[0].message.content.strip()
        except:
            pass
        encoded_prompt = urllib.parse.quote(english_prompt)
        last_error = ""
        for attempt in range(5):
            seed = random.randint(1, 999999)
            url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=640&height=640&seed={seed}"
            try:
                response = requests.get(url, timeout=90)
                if response.status_code == 200 and "image" in response.headers.get("Content-Type", ""):
                    return response.content
                last_error = f"Error: {response.status_code}"
                if response.status_code in (402, 429, 500, 502, 503, 504):
                    if attempt == 4:
                        break
                    try:
                        wait = int(response.headers.get("Retry-After", 0))
                    except:
                        wait = 0
                    if wait <= 0:
                        wait = 15 + attempt * 10
                    wait = min(wait, 50)
                    st.info(f"⏳ الخدمة عامرة دابا ({response.status_code})، كنتسنى {wait} ثانية ونعاود بوحدي... المحاولة {attempt + 2} من 5")
                    time.sleep(wait)
                    continue
                return last_error
            except Exception as e:
                last_error = f"Error: {str(e)}"
                if attempt == 4:
                    break
                time.sleep(10)
        return "الخدمة ديال الصور عامرة بزاف دابا، عاود جرب من بعد دقيقة 🙏"

def clean_name(query):
    clean = query.replace("شكون هو", "").replace("شكون هي", "").replace("واش كتعرف", "").replace("من هو", "").replace("who is", "").replace("شرح", "").replace("فيديو", "").replace("اخبار", "").replace("شنو واقع", "").replace("عطيني التعريف ديال", "").replace("التعريف ديال", "").replace("عطيني كاع الروابط ديال", "").replace("عطيني الروابط ديال", "").replace("عطيني كاع الروابط", "").replace("عطيني الروابط", "").replace("عطيني روابط", "").replace("كاع الروابط", "").replace("الروابط كاملين", "").replace("عطيني", "").strip()
    return clean

def get_real_social_links(clean, wiki_title):
    fb_link = None
    insta_link = None
    yt_link = None
    official_link = None
    try:
        for lang in ['en', 'ar', 'fr']:
            try:
                url = f"https://{lang}.wikipedia.org/w/api.php?action=parse&page={urllib.parse.quote(clean)}&prop=externallinks&format=json"
                r = requests.get(url, timeout=5, headers={"User-Agent": "Mozilla/5.0"})
                data = r.json()
                links = data.get("parse", {}).get("externallinks", [])
                for l in links:
                    if "facebook.com/" in l and not fb_link and "search" not in l and "sharer" not in l:
                        if len(l) < 120 and "/posts/" not in l:
                            fb_link = l
                    if "instagram.com/" in l and not insta_link and "search" not in l:
                        if len(l) < 120:
                            insta_link = l
                    if "youtube.com/" in l and not yt_link and "watch" not in l:
                        if "channel/" in l or "/@" in l or "/user/" in l:
                            yt_link = l
                if fb_link or insta_link:
                    break
            except:
                continue
    except:
        pass
    return fb_link, insta_link, yt_link

def get_youtube_direct(query):
    try:
        q = urllib.parse.quote(query)
        for base in ["https://inv.nadeko.net", "https://invidious.privacyredirect.com"]:
            try:
                r = requests.get(f"{base}/api/v1/search?q={q}&type=video", timeout=8)
                data = r.json()
                if data and len(data) > 0 and "videoId" in data[0]:
                    vid = data[0]["videoId"]
                    return f"https://www.youtube.com/watch?v={vid}"
            except:
                continue
    except:
        pass
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"

def get_wiki_direct(query):
    clean = clean_name(query)
    if not clean:
        clean = st.session_state.get("last_topic", "")
    q = urllib.parse.quote(clean)
    wiki_link = f"https://ar.wikipedia.org/wiki/{q}"
    wiki_title = clean
    info = None
    found = False
    try:
        for lang in ['ar', 'fr', 'en']:
            url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(clean)}"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                data = r.json()
                if data.get("type") == "disambiguation":
                    continue
                if "extract" in data and data["extract"] and len(data["extract"]) > 50:
                    info = data["extract"][:800]
                    found = True
                if "content_urls" in data and "desktop" in data["content_urls"]:
                    wiki_link = data["content_urls"]["desktop"]["page"]
                    wiki_title = data.get("title", clean)
                break
        if not found:
            try:
                r2 = requests.get(f"https://api.duckduckgo.com/?q={urllib.parse.quote(clean)}&format=json&no_html=1", timeout=5)
                d2 = r2.json()
                if d2.get("AbstractText") and len(d2.get("AbstractText")) > 50:
                    info = d2["AbstractText"][:800]
                    found = True
            except:
                pass
    except:
        pass
    if clean:
        st.session_state.last_topic = clean
    return info, wiki_link, wiki_title, clean, found

def get_all_sources(query):
    info, wiki_link, wiki_title, clean, found = get_wiki_direct(query)
    if not clean and st.session_state.get("last_topic"):
        clean = st.session_state.last_topic
        info, wiki_link, wiki_title, clean, found = get_wiki_direct(clean)
    q = urllib.parse.quote(clean)
    video_link = get_youtube_direct(clean)
    fb_real, insta_real, yt_real = get_real_social_links(clean, wiki_title)
    if yt_real:
        video_link = yt_real
    if fb_real:
        fb_text = f"[ {fb_real} ]({fb_real})"
    else:
        fb_text = f"ما عندوش صفحة رسمية في فيسبوك، ولا ما لقيتهاش. قلب عليه هنا: https://www.facebook.com/search/top?q={q}"
    if insta_real:
        insta_text = f"[ {insta_real} ]({insta_real})"
    else:
        insta_text = f"ما عندوش حساب رسمي في انستغرام، ولا ما لقيتوش. قلب عليه هنا: https://www.instagram.com/{q.replace(' ', '').lower()}/"
    sources = f"""
---
📌 **كاع الروابط الحقيقية ديال {clean}:**

**1. 📖 ويكيبيديا:**
[ {wiki_title} - دخل هنا ]({wiki_link})

**2. 🎥 يوتيب - فيديو نيشان:**
{video_link}

**3. 🔍 جوجل:**
https://www.google.com/search?q={q}

**4. 📘 فيسبوك الحقيقي ديال {clean}:**
{fb_text}

**5. 📸 انستغرام الحقيقي ديال {clean}:**
{insta_text}
"""
    return sources, info, found, clean

def need_search(text):
    words = ["شكون", "من هو", "واش كتعرف", "واش تعرف", "تعريف", "who is", "c'est qui", "شكون هاد", "هاد الشخصية", "فيلم", "ممثل", "لاعب", "قناة", "channel", "عطيني التعريف"]
    return any(w in text.lower() for w in words)

def need_video_link(text):
    words = ["ما فهمتش", "مافهمتش", "فيديو", "video", "صيفط ليا رابط", "وريني", "كيفاش", "طريقة", "شرح"]
    return any(w in text.lower() for w in words)

def get_text_messages():
    return [{"role": msg["role"], "content": msg["content"]} for msg in st.session_state.messages if "content" in msg]

def call_groq(messages, is_image=False):
    model = "meta-llama/llama-4-scout-17b-16e-instruct" if is_image else "openai/gpt-oss-120b"
    try:
        chat_completion = client.chat.completions.create(
            messages=messages, model=model, temperature=0.7, max_tokens=2048
        )
        return chat_completion.choices[0].message.content, None
    except Exception as e:
        return None, str(e)

def clear_chat():
    st.session_state.messages = []
    st.session_state.uploaded_image = None
    st.session_state.uploader_key += 1
    st.session_state.chat_key += 100
    st.session_state.last_image = None
    st.session_state.last_audio_hash = None
    st.session_state.last_topic = ""
    st.session_state.last_saved_hash = None

if "messages" not in st.session_state:
    st.session_state.messages = []
if "uploaded_image" not in st.session_state:
    st.session_state.uploaded_image = None
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0
if "chat_key" not in st.session_state:
    st.session_state.chat_key = 0
if "last_image" not in st.session_state:
    st.session_state.last_image = None
if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = None
if "last_topic" not in st.session_state:
    st.session_state.last_topic = ""
if "last_saved_hash" not in st.session_state:
    st.session_state.last_saved_hash = None

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if "audio" in msg and msg["audio"]:
            st.audio(msg["audio"], format="audio/mp3")
        if "image" in msg and msg["image"]:
            st.image(msg["image"])
            st.session_state.last_image = msg["image"]
        st.markdown(msg["content"])

st.markdown('<p class="section-title">📸❓ سؤال بالصورة</p>', unsafe_allow_html=True)
uploaded_file = st.file_uploader("Upload", type=["png", "jpg", "jpeg"], label_visibility="collapsed", key=f"uploader_{st.session_state.uploader_key}")
st.caption("200MB per file • PNG, JPG")
if uploaded_file:
    st.session_state.uploaded_image = uploaded_file
    st.session_state.last_image = uploaded_file
    st.image(uploaded_file, width=200)

st.markdown('<p class="section-title">🎤 هضر</p>', unsafe_allow_html=True)
audio_value = st.audio_input(" ", label_visibility="collapsed", key=f"audio_{st.session_state.chat_key}")

if audio_value:
    audio_hash = hashlib.md5(audio_value.getvalue()).hexdigest()
    if audio_hash != st.session_state.last_audio_hash:
        st.session_state.last_audio_hash = audio_hash
        st.audio(audio_value)
        with st.spinner("كنسمعك..."):
            user_text = speech_to_text(audio_value)
            if user_text:
                detected_lang = detect_language(user_text)
                st.session_state.messages.append({"role": "user", "content": user_text})
                now, today_str, today_short = get_today_info()
                if need_generate_image(user_text):
                    image_bytes = generate_image(user_text)
                    if isinstance(image_bytes, bytes):
                        st.image(image_bytes)
                        st.session_state.last_image = image_bytes
                        audio_response = text_to_speech("تفضل الصورة ديالك", detected_lang)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                        st.session_state.messages.append({"role": "assistant", "content": "تفضل الصورة", "image": image_bytes, "audio": audio_response})
                    else:
                        st.error(f"خطأ: {image_bytes}")
                elif need_developer(user_text):
                    response = get_developer_response()
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_show_image(user_text):
                    response = "واخا، صيفطها ليا دابا، راني كنتسناك! طلعها في البلاصة ديال التصويرة الفوق، و قولي ليا شنو بغيتي ندير بيها."
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_date(user_text):
                    response = f"اليوما هو {today_str}، يعني {today_short}."
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_news(user_text):
                    news = get_latest_news_no_link(user_text)
                    response = f"هاهي الأخبار ديال اليوما {today_str}:\n\n{news}" if news else f"قلبت ليك في الأخبار ديال اليوما {today_str}، ولكن ما لقيتش أخبار جديدة دابا."
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_all_links(user_text):
                    sources, info, found, clean = get_all_sources(user_text)
                    if not clean:
                        response = "روابط ديال من؟ قولي ليا الاسم، مثلا 'عطيني روابط ديال Patrick Jane'، و نعطيهم ليك كاملين."
                    else:
                        response = f"هاهما كاع الروابط الحقيقية ديال {clean}:\n{sources}"
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_search(user_text):
                    sources, info, found, clean = get_all_sources(user_text)
                    if not found:
                        response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم بالضبط. تأكد من الاسم."
                    else:
                        system_prompt = {"role": "system", "content": f"{get_system_prompt(today_str)}\nعطي التعريف ديال {clean} من هاد المعلومة: {info}"}
                        messages = [system_prompt] + get_text_messages()
                        response, error = call_groq(messages)
                        if error: response = f"التعريف ديال {clean}:\n\n{info}"
                        else: response = f"التعريف ديال {clean}:\n\n{info}\n\n{response}"
                        response += sources
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                else:
                    system_prompt = {"role": "system", "content": get_system_prompt(today_str)}
                    messages = [system_prompt] + get_text_messages()
                    response, error = call_groq(messages)
                    if error: st.error(f"🚨 خطأ: {error}")
                    else:
                        if need_video_link(user_text):
                            v = get_youtube_direct(user_text)
                            response += f"\n\n🎥 **فيديو نيشان:**\n{v}"
                        audio_response = text_to_speech(response, detected_lang)
                        with st.chat_message("assistant"):
                            st.markdown(response)
                            if audio_response: st.audio(audio_response, format="audio/mp3")
                        st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})

st.button("🗑️ مسح المحادثة", on_click=clear_chat, key=f"clear_{st.session_state.chat_key}")

prompt_image_question = st.chat_input("سول على الصورة...", key=f"chat_img_{st.session_state.chat_key}")
if prompt_image_question:
    image_to_use = st.session_state.uploaded_image if st.session_state.uploaded_image else st.session_state.last_image
    if image_to_use:
        image_b64 = encode_image(image_to_use)
        image_url = f"data:image/jpeg;base64,{image_b64}"
        st.session_state.messages.append({"role": "user", "content": f"[صورة] {prompt_image_question}"})
        with st.chat_message("assistant"):
            with st.spinner("كنقرا الصورة..."):
                detected_lang = detect_language(prompt_image_question)
                now, today_str, today_short = get_today_info()
                if need_developer(prompt_image_question):
                    response = get_developer_response()
                    st.markdown(response)
                    audio_response = text_to_speech(response, detected_lang)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_show_image(prompt_image_question):
                    response = "واخا، صيفطها ليا دابا!"
                    st.markdown(response)
                    audio_response = text_to_speech(response, detected_lang)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_date(prompt_image_question):
                    response = f"اليوما هو {today_str}، يعني {today_short}."
                    st.markdown(response)
                    audio_response = text_to_speech(response, detected_lang)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_news(prompt_image_question):
                    news = get_latest_news_no_link(prompt_image_question)
                    response = f"هاهي الأخبار ديال اليوما {today_str}:\n\n{news}" if news else "ما لقيتش أخبار دابا."
                    st.markdown(response)
                    audio_response = text_to_speech(response, detected_lang)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                elif need_all_links(prompt_image_question):
                    sources, info, found, clean = get_all_sources(prompt_image_question)
                    if not clean:
                        response = "روابط ديال من؟ قولي ليا الاسم."
                    else:
                        response = f"هاهما كاع الروابط الحقيقية ديال {clean}:\n{sources}"
                    st.markdown(response)
                    audio_response = text_to_speech(response, detected_lang)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                else:
                    system_prompt = {"role": "system", "content": f"{get_system_prompt(today_str)}\nإلا كانت تمارين حلها خطوة بخطوة."}
                    user_content = [{"type": "text", "text": prompt_image_question}, {"type": "image_url", "image_url": {"url": image_url}}]
                    messages = [system_prompt] + get_text_messages() + [{"role": "user", "content": user_content}]
                    response, error = call_groq(messages, is_image=True)
                    if error: st.error(f"🚨 خطأ: {error}")
                    else:
                        if need_search(prompt_image_question):
                            sources, info, found, clean = get_all_sources(prompt_image_question)
                            if not found:
                                response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم. تأكد من الاسم."
                            else:
                                response = f"التعريف ديال {clean}:\n\n{info}\n\n{response}"
                                response += sources
                        elif need_video_link(prompt_image_question):
                            v = get_youtube_direct(prompt_image_question)
                            response += f"\n\n🎥 **فيديو نيشان:**\n{v}"
                        st.markdown(response)
                        audio_response = text_to_speech(response, detected_lang)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                        st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
        st.session_state.uploaded_image = None
        st.session_state.uploader_key += 1
        st.session_state.chat_key += 1
        st.rerun()
    else:
        st.warning("⚠️ رفع صورة الاول ولا سول على اخر صورة تولدات")

st.markdown('<div class="footer">صنع بـ ❤️ بواسطة رضا مالكي</div>', unsafe_allow_html=True)

prompt_text_only = st.chat_input("كتب بأي لغة... ولا 'ولد ليا صورة'", key=f"chat_main_{st.session_state.chat_key}")

if prompt_text_only:
    detected_lang = detect_language(prompt_text_only)
    if need_generate_image(prompt_text_only):
        st.session_state.messages.append({"role": "user", "content": prompt_text_only})
        with st.chat_message("assistant"):
            image_bytes = generate_image(prompt_text_only)
            if isinstance(image_bytes, bytes):
                st.image(image_bytes)
                st.session_state.last_image = image_bytes
                st.download_button("📥 تحميل", image_bytes, "image.png")
                audio_response = text_to_speech("تفضل الصورة ديالك", detected_lang)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": "تفضل الصورة", "image": image_bytes, "audio": audio_response})
            else:
                st.error(f"خطأ: {image_bytes}")
    else:
        st.session_state.messages.append({"role": "user", "content": prompt_text_only})
        with st.chat_message("assistant"):
            now, today_str, today_short = get_today_info()
            if need_developer(prompt_text_only):
                response = get_developer_response()
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            elif need_show_image(prompt_text_only):
                response = "واخا، صيفطها ليا دابا، راني كنتسناك! طلعها في البلاصة ديال التصويرة الفوق."
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            elif need_date(prompt_text_only):
                response = f"اليوما هو {today_str}، يعني {today_short}."
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            elif need_news(prompt_text_only):
                news = get_latest_news_no_link(prompt_text_only)
                response = f"هاهي الأخبار ديال اليوما {today_str}:\n\n{news}" if news else f"قلبت ليك في الأخبار ديال اليوما {today_str}، ولكن ما لقيتش أخبار جديدة دابا."
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            elif need_all_links(prompt_text_only):
                sources, info, found, clean = get_all_sources(prompt_text_only)
                if not clean:
                    response = "روابط ديال من؟ قولي ليا الاسم، مثلا 'عطيني روابط ديال Patrick Jane'، و نعطيهم ليك كاملين."
                else:
                    response = f"هاهما كاع الروابط الحقيقية ديال {clean}:\n{sources}"
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            elif need_search(prompt_text_only):
                sources, info, found, clean = get_all_sources(prompt_text_only)
                if not found:
                    response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم بالضبط. تأكد من الاسم و عاود سولني."
                else:
                    system_prompt = {"role": "system", "content": f"{get_system_prompt(today_str)}\nعطي التعريف ديال {clean} من هاد المعلومة: {info}"}
                    messages = [system_prompt] + get_text_messages()
                    response, error = call_groq(messages)
                    if error: response = f"التعريف ديال {clean}:\n\n{info}"
                    else: response = f"التعريف ديال {clean}:\n\n{info}\n\n{response}"
                    response += sources
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            else:
                system_prompt = {"role": "system", "content": get_system_prompt(today_str)}
                messages = [system_prompt] + get_text_messages()
                response, error = call_groq(messages)
                if error: st.error(f"🚨 خطأ: {error}")
                else:
                    if need_video_link(prompt_text_only):
                        v = get_youtube_direct(prompt_text_only)
                        response += f"\n\n🎥 **فيديو نيشان:**\n{v}"
                    audio_response = text_to_speech(response, detected_lang)
                    st.markdown(response)
                    if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})

if len(st.session_state.messages) >= 2:
    last_msg = st.session_state.messages[-1]
    prev_msg = st.session_state.messages[-2]
    if last_msg.get("role") == "assistant" and prev_msg.get("role") == "user":
        save_hash = hashlib.md5(f"{len(st.session_state.messages)}|{prev_msg.get('content','')}|{last_msg.get('content','')}".encode("utf-8")).hexdigest()
        if save_hash != st.session_state.last_saved_hash:
            st.session_state.last_saved_hash = save_hash
            save_to_supabase(prev_msg.get("content", ""), last_msg.get("content", ""))
