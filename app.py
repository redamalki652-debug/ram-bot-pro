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

st.set_page_config(page_title="RAM Bot v3.9 AI", page_icon="🤖", layout="centered")

try:
    GROQ_KEY = st.secrets["GROQ_KEY"]
    client = Groq(api_key=GROQ_KEY)
except:
    st.error("🚨 الـ GROQ_KEY ماشي موجود. مشي للـ Settings > Secrets")
    st.stop()

recognizer = sr.Recognizer()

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
    with st.spinner("⚡ كنرسم فـ 3 ثواني..."):
        try:
            clean_prompt = prompt.replace("ولد ليا", "").replace("generate", "").strip()
            encoded_prompt = urllib.parse.quote(clean_prompt)
            url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=512&height=512&nologo=true"
            response = requests.get(url, timeout=30)
            return response.content if response.status_code == 200 else f"Error: {response.status_code}"
        except Exception as e:
            return f"Error: {str(e)}"

def clean_name(query):
    clean = query.replace("شكون هو", "").replace("شكون هي", "").replace("واش كتعرف", "").replace("من هو", "").replace("who is", "").replace("شرح", "").replace("فيديو", "").strip()
    return clean if clean else query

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
    return info, wiki_link, wiki_title, clean, found

def get_all_sources(query):
    info, wiki_link, wiki_title, clean, found = get_wiki_direct(query)
    q = urllib.parse.quote(clean)
    video_link = get_youtube_direct(clean)
    return f"""
---
📚 **المصادر المضبوطة - دخل نيشان:**

📖 **ويكيبيديا - المصدر الرسمي:** [ {wiki_title} - دخل هنا ]({wiki_link})

🎥 **يوتيب - فيديو نيشان:**
{video_link}

🔍 **قلب في جوجل على {clean}:**
https://www.google.com/search?q={q}

📘 **فيسبوك الحقيقي ديال {clean} - قلب في جوجل:**
https://www.google.com/search?q=site:facebook.com+{q}

📸 **انستغرام الحقيقي ديال {clean} - قلب في جوجل:**
https://www.google.com/search?q=site:instagram.com+{q}
""", info, found, clean

def need_search(text):
    words = ["شكون", "من هو", "واش كتعرف", "واش تعرف", "تعريف", "who is", "c'est qui", "شكون هاد", "هاد الشخصية", "فيلم", "ممثل", "لاعب", "قناة", "channel"]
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
                if need_search(user_text):
                    sources, info, found, clean = get_all_sources(user_text)
                    if not found:
                        response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم بالضبط. تأكد من الاسم."
                        response += sources
                    else:
                        system_prompt = {"role": "system", "content": f"نتا RAM Bot v3.9. جاوب غير من هاد المعلومة الصحيحة من الانترنت، و ما تزيد والو من راسك: {info}"}
                        messages = [system_prompt] + get_text_messages()
                        response, error = call_groq(messages)
                        if error: response = info
                        else: response = f"قلبت ليك في الانترنت، و هاشنو لقيت:\n\n{info}\n\n{response}"
                        response += sources
                    audio_response = text_to_speech(response, detected_lang)
                    with st.chat_message("assistant"):
                        st.markdown(response)
                        if audio_response: st.audio(audio_response, format="audio/mp3")
                    st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
                else:
                    system_prompt = {"role": "system", "content": f"نتا RAM Bot v3.9. المطور ديالك رضا مالكي. كتشف اللغة و جاوب بنفسها. رد قصير. إلا ما عرفتيش شي حاجة، قول ما عرفتش، و ما تخترعش."}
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
                system_prompt = {"role": "system", "content": f"نتا RAM Bot v3.9. كتشف اللغة و جاوب بنفسها. إلا كانت تمارين حلها خطوة بخطوة. ما تخترعش."}
                user_content = [{"type": "text", "text": prompt_image_question}, {"type": "image_url", "image_url": {"url": image_url}}]
                messages = [system_prompt] + get_text_messages() + [{"role": "user", "content": user_content}]
                response, error = call_groq(messages, is_image=True)
                if error: st.error(f"🚨 خطأ: {error}")
                else:
                    if need_search(prompt_image_question):
                        sources, info, found, clean = get_all_sources(prompt_image_question)
                        if not found:
                            response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم. تأكد من الاسم."
                            response += sources
                        else:
                            response = f"قلبت ليك في الانترنت:\n\n{info}\n\n{response}"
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
    if any(word in prompt_text_only.lower() for word in ["ولد ليا", "generate", "draw", "صاوب ليا"]):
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
            if need_search(prompt_text_only):
                sources, info, found, clean = get_all_sources(prompt_text_only)
                if not found:
                    response = f"قلبت ليك في الانترنت على '{clean}'، و ما لقيتش شي شخصية مشهورة بهاد الاسم بالضبط. تأكد من الاسم و عاود سولني."
                    response += sources
                else:
                    system_prompt = {"role": "system", "content": f"نتا RAM Bot v3.9. جاوب غير من هاد المعلومة الصحيحة من الانترنت، و ما تزيد والو من راسك: {info}"}
                    messages = [system_prompt] + get_text_messages()
                    response, error = call_groq(messages)
                    if error: response = info
                    else: response = f"قلبت ليك في الانترنت، و هاشنو لقيت:\n\n{info}\n\n{response}"
                    response += sources
                audio_response = text_to_speech(response, detected_lang)
                st.markdown(response)
                if audio_response: st.audio(audio_response, format="audio/mp3")
                st.session_state.messages.append({"role": "assistant", "content": response, "audio": audio_response})
            else:
                system_prompt = {"role": "system", "content": f"نتا RAM Bot v3.9. المطور ديالك رضا مالكي. كتشف اللغة و جاوب بنفسها. رد قصير. إلا ما عرفتيش شي حاجة، قول ما عرفتش، و ما تخترعش."}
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
