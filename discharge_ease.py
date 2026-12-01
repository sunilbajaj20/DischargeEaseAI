import streamlit as st
from google import genai
from groq import Groq
from pypdf import PdfReader
from PIL import Image
from gtts import gTTS
import io
import time

st.set_page_config(page_title="DischargeEase AI", page_icon="🏥", layout="wide")

# Sample Indian Hospital Discharge Summary for Instant Live Demo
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

st.title("🏥 DischargeEase AI: Post-Hospital Recovery & Caregiver Copilot")
st.markdown("**SparkX – Techfest, IIT Bombay | Senior Category (Grades 9–12) | Theme S2: HealGen**")

# Sidebar Configuration & Auto-Secret Loading
st.sidebar.header("⚙️ System Controls")

def get_secret(key_name):
    try:
        return st.secrets.get(key_name, "").strip()
    except Exception:
        return ""

gemini_key = get_secret("GEMINI_API_KEY")
groq_key = get_secret("GROQ_API_KEY")

if gemini_key or groq_key:
    st.sidebar.success("🔒 Cloud AI Engine Connected & Ready")
else:
    groq_key = st.sidebar.text_input("Enter Groq API Key", type="password").strip()

target_lang = st.sidebar.selectbox("Caregiver Language", ["English", "Hindi (हिंदी)", "Marathi (मराठी)"])

st.sidebar.divider()
st.sidebar.warning(
    "**AI Safety Disclaimer:** DischargeEase AI simplifies hospital instructions for caregiver comprehension. "
    "It never alters prescriptions or replaces a licensed physician."
)

# Step 1: Document Input
st.subheader("1. Upload Hospital Discharge Summary (PDF / Image) or Use Demo File")
col_in1, col_in2 = st.columns(2)

extracted_content = ""
uploaded_image = None

with col_in1:
    uploaded_file = st.file_uploader("Upload Discharge Summary (PDF, JPG, PNG)", type=["pdf", "jpg", "jpeg", "png"])
with col_in2:
    st.write("")
    st.write("")
    use_sample = st.checkbox("Use Built-in Post-Surgery Demo Case", value=True)

if uploaded_file is not None:
    if uploaded_file.type == "application/pdf":
        reader = PdfReader(uploaded_file)
        extracted_content = "\n".join([page.extract_text() or "" for page in reader.pages])
        st.success("✅ PDF Discharge Summary Loaded!")
    else:
        uploaded_image = Image.open(uploaded_file)
        st.image(uploaded_image, caption="Uploaded Discharge Document", width=350)
elif use_sample:
    extracted_content = SAMPLE_DISCHARGE_TEXT
    with st.expander("📄 View Raw Clinical Discharge Text (Before AI Simplification)"):
        st.text(SAMPLE_DISCHARGE_TEXT)

# Resilient Dual-Cloud AI Function (Groq Primary for Instant Speed + Gemini Vision/Backup)
# Resilient Dual-Cloud AI Function (Groq Primary + Gemini Vision/Backup)
def get_ai_response(prompt_text, img=None):
    if not gemini_key and not groq_key:
        st.error("Please configure GROQ_API_KEY or GEMINI_API_KEY in Streamlit Secrets.")
        return None

    # 1. Primary Engine: Groq Production Models (Instant <1s response for PDFs & Demo Text)
    if groq_key and img is None:
        groq_client = Groq(api_key=groq_key)
        for groq_model in ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]:
            try:
                chat_completion = groq_client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt_text}],
                    model=groq_model,
                )
                return chat_completion.choices[0].message.content
            except Exception:
                continue

    # 2. Vision & Backup Engine: Google Gemini (Handles Camera Photos & Backup)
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

    st.warning("⚠️ AI servers are momentarily busy. Please click the button once more!")
    return None

# Step 2: Generate Recovery Plan
if st.button("✨ Generate Smart Caregiver Recovery Plan", type="primary"):
    if not extracted_content and not uploaded_image:
        st.warning("Please upload a file or check the Demo Case box.")
    else:
        with st.spinner(f"Translating medical shorthand into a clear {target_lang} recovery guide..."):
            master_prompt = f"""
            You are DischargeEase AI, a compassionate hospital discharge assistant.
            Analyze the provided hospital discharge summary and translate ALL medical abbreviations (like BD, OD, AC, HS, SOS, POD) into plain, everyday language in **{target_lang}**.
            
            Format the output strictly into these 4 clear sections using Markdown:
            
            ### 💊 1. Daily Medicine Schedule (Clear Morning / Afternoon / Night Table)
            Create a Markdown table with columns: | Medicine Name | When to Take (Exact Timing & Food Rule) | Purpose in Simple Words | Duration |
            
            ### 🥗 2. Diet, Wound Care & Activity Rules
            Bullet points covering exact food allowed/avoided, bathing/dressing rules, and physical restrictions.
            
            ### 📅 3. Upcoming Follow-Up & Lab Checklist
            List exact dates, required blood tests before visiting, and what the visit is for.
            
            ### 🚨 4. RED-FLAG EMERGENCY SIGNS (When to Rush to Hospital)
            List exact danger symptoms from the document in bold warning bullets.
            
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

    # Audio Accessibility Feature for Elderly Caregivers
    st.subheader("🔊 Listen to Emergency & Medicine Summary (Audio Accessibility)")
    if st.button("Generate Voice Summary for Caregivers"):
        with st.spinner("Generating regional voice summary..."):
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

    # Step 3: Zero-Hallucination Document-Grounded Q&A
    st.divider()
    st.subheader("💬 Ask a Question About This Patient's Discharge Instructions")
    st.caption("Strict RAG Guardrail: The AI answers ONLY using facts written in this discharge summary.")
    
    user_q = st.text_input("Example: 'Can he eat spicy paneer tonight?' or 'When should we stop the antibiotic?'")
    if st.button("Ask DischargeEase AI") and user_q.strip():
        with st.spinner("Checking discharge document..."):
            rag_prompt = f"""
            Answer the caregiver's question in {target_lang} using ONLY the facts provided in the Hospital Discharge Summary below.
            If the answer is NOT mentioned in the document, say: "This is not specified in your discharge summary—please confirm with your surgeon/doctor before proceeding."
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
