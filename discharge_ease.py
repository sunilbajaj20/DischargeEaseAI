import streamlit as st
from google import genai
from groq import Groq
from pypdf import PdfReader
from PIL import Image
from gtts import gTTS
import io
import time

# Centered layout works cleanly on both smartphones and laptop/projector screens
st.set_page_config(page_title="DischargeEase AI", page_icon="🏥", layout="centered")

SAMPLE_DISCHARGE_TEXT = """
CITY CARE MULTISPECIALITY HOSPITAL - DISCHARGE SUMMARY
Patient: Mr. Rajesh Sharma | Age/Sex: 58/M | Date of Discharge: 28-Nov-2026
Diagnosis: Acute Uncomplicated Appendicitis - Post Laparoscopic Appendectomy (POD-2)
Condition at Discharge: Afebrile, hemodynamically stable, surgical port sites clean and dry.

DISCHARGE MEDICATIONS:
1. Tab. Augmentin 625 mg (Amoxicillin + Clavulanic Acid) - 1 tab BD (Morning & Night) after food x 5 days.
2. Tab. Pan-D (Pantoprazole + Domperidone) - 1 tab OD (Morning empty stomach, 30 mins before breakfast) x 10 days.
3. Tab. Zerodol-P (Aceclofenac + Paracetamol) - 1 tab SOS (only if pain) after food, max 2 tabs/day.
4. Syp. Cremaffin Plus - 15 ml HS (at bedtime) with lukewarm water x 5 days to prevent straining.

DIET & ACTIVITY ADVICE:
- Soft, low-fiber bland diet (khichdi, dal water, curd, boiled vegetables) for 5 days; gradually resume normal diet.
- Avoid spicy, oily food and heavy lifting (> 3 kg) or strenuous exercise for 4 weeks.
- Keep surgical dressing dry for 48 hours; gentle sponge bath allowed.

FOLLOW-UP & INVESTIGATIONS:
- Review in Surgery OPD on POD-7 (05-Dec-2026) with fresh CBC report for suture/staple removal.

RED FLAG WARNING SIGNS (REPORT TO EMERGENCY IMMEDIATELY):
- High-grade fever (> 100.4°F), persistent vomiting, severe abdominal pain not relieved by Zerodol-P, or pus/foul-smelling discharge/redness spreading around port wounds.
"""

st.title("🏥 DischargeEase AI")
st.caption("Post-Hospital Recovery & Caregiver Copilot | SparkX – IIT Bombay (HealGen)")

# Auto-load Secrets
def get_secret(key_name):
    try:
        return st.secrets.get(key_name, "").strip()
    except Exception:
        return ""

gemini_key = get_secret("GEMINI_API_KEY")
groq_key = get_secret("GROQ_API_KEY")

if gemini_key or groq_key:
    st.sidebar.success("🔒 Cloud AI Connected")
else:
    groq_key = st.sidebar.text_input("Enter Groq API Key", type="password").strip()

st.sidebar.warning(
    "**Disclaimer:** Simplifies hospital discharge notes for family understanding. Always follow your doctor's advice."
)

# Step 1: Document Input
st.subheader("1. Upload Discharge Summary")
uploaded_file = st.file_uploader("Upload PDF or Snap Photo", type=["pdf", "jpg", "jpeg", "png"])
use_sample = st.checkbox("Use Built-in Post-Surgery Demo Case", value=True)

# Side-by-side Language & View Format controls
col_set1, col_set2 = st.columns(2)
with col_set1:
    target_lang = st.selectbox("🌐 Caregiver Language", ["English", "Hindi (हिंदी)", "Marathi (मराठी)"])
with col_set2:
    view_mode = st.selectbox("📱 Display Format", ["Mobile Cards (No Scroll)", "Desktop Table View"])

extracted_content = ""
uploaded_image = None

if uploaded_file is not None:
    if uploaded_file.type == "application/pdf":
        reader = PdfReader(uploaded_file)
        extracted_content = "\n".join([page.extract_text() or "" for page in reader.pages])
        st.success("✅ PDF Loaded!")
    else:
        uploaded_image = Image.open(uploaded_file)
        st.image(uploaded_image, caption="Uploaded Discharge Sheet", use_container_width=True)
elif use_sample:
    extracted_content = SAMPLE_DISCHARGE_TEXT
    with st.expander("📄 Tap to View Raw Hospital Discharge Text"):
        st.text(SAMPLE_DISCHARGE_TEXT)

# Resilient Dual-Cloud AI Engine (Groq Primary + Gemini Vision/Backup)
def get_ai_response(prompt_text, img=None):
    if not gemini_key and not groq_key:
        st.error("Please configure GROQ_API_KEY or GEMINI_API_KEY in Streamlit Secrets.")
        return None

    if groq_key and img is None:
        groq_client = Groq(api_key=groq_key)
        for groq_model in ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]:
            try:
                chat_completion = groq_client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt_text}],
                    model=groq_model,
                )
                return chat_completion.choices[0].message.content
            except Exception:
                continue

    if gemini_key:
        client = genai.Client(api_key=gemini_key)
        contents = [prompt_text, img] if img else [prompt_text]
        for model_name in ["gemini-3.8-flash", "gemini-3.8-flash-lite"]:
            for attempt in range(2):
                try:
                    response = client.models.generate_content(model=model_name, contents=contents)
                    if response and response.text:
                        return response.text
                except Exception as e:
                    if "503" in str(e) or "UNAVAILABLE" in str(e) or "429" in str(e):
                        time.sleep(1.5)
                        continue
                    break

    st.warning("⚠️ AI servers are momentarily busy. Please tap the button once more!")
    return None

# Step 2: Generate Caregiver Recovery Plan
if st.button("✨ Generate Caregiver Recovery Plan", type="primary", use_container_width=True):
    if not extracted_content and not uploaded_image:
        st.warning("Please upload a file or check the Demo Case box.")
    else:
        with st.spinner(f"Creating {target_lang} recovery guide..."):
            if view_mode == "Desktop Table View":
                med_format_rule = """
                ### 💊 1. Daily Medicine Schedule
                Create a clean Markdown table with columns: | Medicine Name | When to Take (Exact Timing & Food Rule) | Purpose in Simple Words | Duration |
                """
            else:
                med_format_rule = """
                ### 💊 1. Daily Medicine Schedule
                Do NOT use tables. Format each medicine as a clean mobile card:
                * **[Medicine Name]**
                  * ⏰ **When:** [Exact Morning/Afternoon/Night timing & Before/After food rule]
                  * 🎯 **Why:** [Simple 1-line purpose] | ⏳ **Duration:** [Number of days]
                """

            master_prompt = f"""
            You are DischargeEase AI, a compassionate hospital discharge assistant.
            Translate ALL medical abbreviations (BD, OD, AC, HS, SOS, POD) into simple, everyday language in **{target_lang}**.
            
            Format the output strictly into these 4 clear sections using Markdown:
            
            {med_format_rule}
            
            ### 🥗 2. Diet, Wound Care & Activity Rules
            Short, clear bullet points for food allowed/avoided, bathing/dressing care, and physical limits.
            
            ### 📅 3. Follow-Up & Lab Tests
            Exact date, required tests before visiting, and purpose.
            
            ### 🚨 4. RED-FLAG EMERGENCY SIGNS
            Bold warning bullets listing danger symptoms that require returning to the hospital immediately.
            
            Document Content:
            {extracted_content}
            """
            plan_output = get_ai_response(master_prompt, uploaded_image)
            if plan_output:
                st.session_state["recovery_plan"] = plan_output

# Display Generated Plan + Audio Playback + Grounded Q&A
if "recovery_plan" in st.session_state and st.session_state["recovery_plan"]:
    st.divider()
    st.markdown(st.session_state["recovery_plan"])

    st.subheader("🔊 Listen to Voice Summary")
    if st.button("▶️ Play Caregiver Audio Summary", use_container_width=True):
        with st.spinner("Generating voice audio..."):
            lang_code = "hi" if "Hindi" in target_lang else ("mr" if "Marathi" in target_lang else "en")
            audio_prompt = (
                f"Summarize the medicine timings and red-flag warning signs from this plan in 4 short, clear spoken sentences in {target_lang} "
                f"(plain text only, no markdown symbols, asterisks, or bullet points):\n{st.session_state['recovery_plan']}"
            )
            spoken_text = get_ai_response(audio_prompt)
            if spoken_text:
                tts = gTTS(text=spoken_text, lang=lang_code)
                audio_fp = io.BytesIO()
                tts.write_to_fp(audio_fp)
                audio_fp.seek(0)
                st.audio(audio_fp, format="audio/mp3")

    st.divider()
    st.subheader("💬 Ask About This Discharge Note")
    st.caption("Answers strictly from the uploaded discharge document.")
    
    user_q = st.text_input("Type your question (e.g., 'Can he eat spicy food?')")
    if st.button("Ask DischargeEase AI", use_container_width=True) and user_q.strip():
        with st.spinner("Checking discharge document..."):
            rag_prompt = f"""
            Answer the caregiver's question in {target_lang} using ONLY the facts provided in the Hospital Discharge Summary below.
            If the answer is NOT mentioned in the document, say: "This is not specified in your discharge summary—please confirm with your doctor before proceeding."
            Never invent dosages.
            
            Discharge Summary:
            {extracted_content}
            
            Generated Plan:
            {st.session_state['recovery_plan']}
            
            Caregiver Question: {user_q}
            """
            ans = get_ai_response(rag_prompt, uploaded_image)
            if ans:
                st.info(ans)
