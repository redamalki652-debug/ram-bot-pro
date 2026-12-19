import streamlit as st
import os
import base64
import urllib.parse
import requests
from groq import Groq
from gtts import gTTS
import speech_recognition as sr
from langdetect import detect
import io

# ============ الإعدادات ============
st.set_page_config(page_title="RAM Bot Pro", page_icon="🤖", layout="wide")

# المفتاح ديالك - كيجيبو من Secrets
GROQ_KEY = st.secrets.get("GROQ_KEY", os.getenv("GROQ_KEY", ""))
client = Groq(api_key=GROQ_KEY)

# الموديلات الجداد
TEXT_MODEL = "openai/gpt-oss-120b"
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

# ============ وظيفة التقلاب في اليوتيب و الويب ============
def search_youtube(query):
    q = urllib.parse.quote(query)
    return f"https://www.youtube.com/results?search_query={q}"

def search_web(query):
    q = urllib.parse.quote(query)
    return f"https://duckduckgo.com/?q={q}"

def get_search_links(user_text):
    # إلا كان السؤال على الوزن، الصحة، الرياضة، التمارين... كيقلب ليه
    keywords = ["وزن", "سمنة", "رجيم", "رياضة", "تمارين", "دايت", "نقص", "صحة", "اكل", "weight", "diet", "sport"]
    if any(k in user_text.lower() for k in keywords):
        yt = search_youtube(user_text + " نصائح تمارين شرح كامل")
        web = search_web(user_text)
        return yt, web
    return None, None

# ============ الصوت - كيسمعك ============
def listen_mic():
    r = sr.Recognizer()
    with sr.Microphone() as source:
        st.info("🎤 كنسمعك دابا... هضر")
        audio = r.listen(source, timeout=10)
    try:
        text = r.recognize_google(audio, language="ar-MA")
        return text
    except:
        return "ما سمعتكش مزيان، عاود"

# ============ الصوت - كيهضر معاك ============
def speak(text, lang="ar"):
    try:
        tts = gTTS(text=text, lang=lang, slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except:
        return None

# ============ الواجهة ============
st.title("🤖 RAM Bot Pro")
st.markdown("هضر معايا بالصوت ولا بالكتابة، و صيفط ليا تصويرة إلا بغيتي")

# التاريخ ديال الهضرة
if "messages" not in st.session_state:
    st.session_state.messages = []

# عرض الرسائل القديمة
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ============ الإدخال ============
col1, col2, col3 = st.columns([6, 1, 1])

with col1:
    user_input = st.chat_input("كتب ليا هنا... مثلا: بغيت ننقص الوزن ديالي")

with col2:
    mic_btn = st.button("🎤 هضر")

with col3:
    uploaded = st.file_uploader("📷 تصويرة", type=["jpg", "png", "jpeg"], label_visibility="collapsed")

if mic_btn:
    user_input = listen_mic()
    st.success(f"سمعتك قلتي: {user_input}")

# ============ إلا صيفط تصويرة ============
image_base64 = None
if uploaded:
    st.image(uploaded, caption="التصويرة ديالك", width=300)
    image_base64 = base64.b64encode(uploaded.getvalue()).decode("utf-8")

# ============ الجواب ديال البوت ============
if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # واش نقلب في اليوتيب ؟
    yt_link, web_link = get_search_links(user_input)

    # التعليمات ديال البوت
    system_prompt = """
    انت RAM Bot، صاحب ذكي و كتهضر بالدارجة المغربية.
    - شرح مزيان، عطي نصائح عملية و واضحة.
    - إلا سولك على الوزن، السمنة، الريجيم: شرح ليه شنو يدير خطوة بخطوة، شنو ياكل، شنو يتجنب، و شنو ديال الرياضة.
    - ديما في اللخر قول: سول الطبيب ديالك قبل ما تبدا أي ريجيم.
    - هضر بطريقة بسيطة و محفزة، بحال صاحبك.
    - إلا صيفط ليك تصويرة، وصفها و جاوب عليها.
    """

    try:
        if image_base64:
            # إلا كاينة تصويرة، كيخدم بالموديل ديال التصاور
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": [
                        {"type": "text", "text": user_input},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
                    ]}
                ],
                max_tokens=1000
            )
        else:
            response = client.chat.completions.create(
                model=TEXT_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input}
                ],
                max_tokens=1000,
                temperature=0.7
            )

        bot_reply = response.choices[0].message.content

        # زيد روابط اليوتيب إلا كان السؤال على الصحة / الوزن
        if yt_link:
            bot_reply += f"\n\n---\n🎥 **باش تشوف فيديو كامل كيشرح هادشي، دخل لهنا:**\n👉 [تفرج في اليوتيب]({yt_link})\n\n🌐 **و إلا بغيتي تقرا كثر:**\n👉 [قلب في الويب]({web_link})"
            bot_reply += "\n\n⚠️ **مهم:** هادشي نصائح عامة، سول الطبيب ديالك قبل ما تبدا."

        with st.chat_message("assistant"):
            st.markdown(bot_reply)

        # الصوت ديال البوت
        try:
            lang = "ar" if detect(bot_reply) == "ar" else "en"
        except:
            lang = "ar"
        audio_bytes = speak(bot_reply[:500], lang=lang)
        if audio_bytes:
            st.audio(audio_bytes, format="audio/mp3")

        st.session_state.messages.append({"role": "assistant", "content": bot_reply})

    except Exception as e:
        st.error(f"وقع شي مشكل: {e}")
        st.info("تأكد من GROQ_KEY في Secrets و من requirements.txt")
