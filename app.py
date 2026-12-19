import streamlit as st
import os
import base64
import urllib.parse
from groq import Groq
from gtts import gTTS
import speech_recognition as sr
import io

st.set_page_config(page_title="RAM Bot", page_icon="🤖", layout="wide")

GROQ_KEY = st.secrets.get("GROQ_KEY", os.getenv("GROQ_KEY", ""))
client = Groq(api_key=GROQ_KEY)

# الموديل ديالك الأصلي - رجعتو كيفما كان
TEXT_MODEL = "llama-3.3-70b-versatile"
VISION_MODEL = "llama-3.2-11b-vision-preview"

# ============ التقلاب في اليوتيب - لأي حاجة ============
def search_youtube(query):
    q = urllib.parse.quote(query)
    return f"https://www.youtube.com/results?search_query={q}"

def speak(text, lang="ar"):
    try:
        tts = gTTS(text=text, lang=lang, slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except:
        return None

st.title("🤖 RAM Bot")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

col1, col2, col3 = st.columns([6, 1, 1])
with col1:
    user_input = st.chat_input("كتب ليا هنا...")
with col2:
    mic_btn = st.button("🎤 هضر")
with col3:
    uploaded = st.file_uploader("📷 تصويرة", type=["jpg", "png", "jpeg"], label_visibility="collapsed")

if mic_btn:
    r = sr.Recognizer()
    with sr.Microphone() as source:
        st.info("🎤 كنسمعك...")
        audio = r.listen(source, timeout=10)
    try:
        user_input = r.recognize_google(audio, language="ar-MA")
        st.success(f"سمعتك قلتي: {user_input}")
    except:
        user_input = ""

image_base64 = None
if uploaded:
    st.image(uploaded, width=300)
    image_base64 = base64.b64encode(uploaded.getvalue()).decode("utf-8")

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # واش المستخدم ما فهمش ولا طلب فيديو ؟
    need_video = any(k in user_input.lower() for k in ["ما فهمتش", "مافهمتش", "فيديو", "video", "صيفط ليا رابط", "وريني", "شرح بالفيديو"])
    
    system_prompt = """
    انت RAM Bot، صاحب ذكي كتهضر بالدارجة المغربية.
    - شرح أي حاجة بطريقة بسيطة و واضحة.
    - إلا قال ليك المستخدم "ما فهمتش"، عاود شرح ليه بطريقة أسهل، و قول ليه غادي نصيفط ليك فيديو.
    - هضر على أي مجال: ألعاب، شحن جواهر، تكنولوجيا، قراية، أي حاجة.
    - ما تخصصش غير في مجال واحد.
    """

    try:
        if image_base64:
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

        # إلا قال ما فهمتش، زيد ليه رابط يوتيب من مصادر صحيحة
        if need_video:
            # كناخدو آخر سؤال كان قبل، باش نقلبو عليه
            last_topic = st.session_state.messages[-2]["content"] if len(st.session_state.messages) >= 2 else user_input
            yt_link = search_youtube(last_topic + " شرح كامل")
            bot_reply += f"\n\n---\n🎥 **صافي، باش تفهم مزيان، هاك فيديو من مصدر صحيح، دخل تفرج:**\n👉 [تفرج في اليوتيب]({yt_link})"

        with st.chat_message("assistant"):
            st.markdown(bot_reply)

        audio_bytes = speak(bot_reply[:500], lang="ar")
        if audio_bytes:
            st.audio(audio_bytes, format="audio/mp3")

        st.session_state.messages.append({"role": "assistant", "content": bot_reply})

    except Exception as e:
        st.error(f"وقع شي مشكل: {e}")
