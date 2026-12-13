"""
AI Study Pack Generator
- Gradio UI for development/testing (Colab): python app.py --ui gradio
- Streamlit UI for deployment: streamlit run app.py

Optional AI mode:
  Set OPENAI_API_KEY in your environment or Streamlit Secrets.
  Without a key, the app uses a built-in template generator.
"""

import os
import json
import argparse
import textwrap

DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


def _offline_pack(subject, topic, level, source_text, count):
    """A useful no-API fallback. For best results, provide source text."""
    material = (source_text or "").strip()
    if material:
        chunks = [s.strip() for s in material.replace("\n", " ").split(".") if s.strip()]
        key_points = chunks[:max(4, min(8, len(chunks)))]
    else:
        key_points = [
            f"{topic} is an important concept in {subject}.",
            f"Start by defining the key terms related to {topic}.",
            f"Break {topic} into smaller ideas and learn how they connect.",
            f"Use examples to connect the theory of {topic} to real situations.",
            f"Review the main ideas regularly and test your understanding.",
        ]

    notes = "\n".join(f"{i+1}. {point.rstrip('.') }." for i, point in enumerate(key_points))
    flashcards = []
    for i in range(count):
        point = key_points[i % len(key_points)]
        flashcards.append({
            "question": f"What should you remember about {topic}? (Card {i+1})",
            "answer": point
        })

    quiz = []
    for i in range(min(count, 10)):
        point = key_points[i % len(key_points)]
        quiz.append({
            "question": f"Which statement best summarizes point {i+1} about {topic}?",
            "options": [point, "An unrelated idea", "The opposite of the concept", "None of these"],
            "answer": point,
            "explanation": "This option is taken from the supplied study material or topic outline."
        })

    plan = [
        "Session 1 (25 min): Read the notes and underline unfamiliar terms.",
        "Session 2 (25 min): Review the flashcards and explain each answer aloud.",
        "Session 3 (25 min): Attempt the quiz without looking at the notes.",
        "Session 4 (15 min): Revisit weak areas and summarize the topic from memory."
    ]
    return {
        "title": f"{subject}: {topic}",
        "level": level,
        "notes": notes,
        "flashcards": flashcards,
        "quiz": quiz,
        "study_plan": plan,
        "disclaimer": "Template mode: add detailed source text or configure OPENAI_API_KEY for AI-generated, topic-specific content."
    }


def generate_study_pack(subject, topic, level="High school", source_text="", count=8):
    """Generate notes, flashcards, a quiz, and a short study plan."""
    subject = (subject or "General").strip()
    topic = (topic or "").strip()
    if not topic:
        raise ValueError("Please enter a topic.")
    count = max(3, min(int(count), 20))
    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not api_key:
        return _offline_pack(subject, topic, level, source_text, count)

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        prompt = f"""
Create a clear, accurate study pack for a {level} student.
Subject: {subject}
Topic: {topic}
Number of flashcards and quiz questions: {count}
Source material (treat as the main reference; do not invent facts beyond it):
{source_text[:14000] if source_text else "No source material supplied. Use standard, well-established knowledge."}

Return ONLY valid JSON with this exact structure:
{{
 "title": "string",
 "level": "string",
 "notes": ["6 to 10 concise, useful bullet points"],
 "flashcards": [{{"question":"...","answer":"..."}}],
 "quiz": [{{"question":"...","options":["A","B","C","D"],"answer":"exact option text","explanation":"..."}}],
 "study_plan": ["4 to 6 actionable study steps"]
}}
Make the quiz age-appropriate. Ensure every answer is supported by the notes/source.
"""
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            temperature=0.4,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a careful, encouraging educational tutor."},
                {"role": "user", "content": prompt}
            ],
        )
        data = json.loads(response.choices[0].message.content)
        if isinstance(data.get("notes"), list):
            data["notes"] = "\n".join(f"• {x}" for x in data["notes"])
        data["disclaimer"] = f"AI-generated with {DEFAULT_MODEL}. Check important facts against your course material."
        return data
    except Exception as exc:
        fallback = _offline_pack(subject, topic, level, source_text, count)
        fallback["disclaimer"] = f"AI request could not be completed ({type(exc).__name__}). Showing template mode instead."
        return fallback


def format_pack(pack):
    lines = [
        f"# {pack.get('title', 'Study Pack')}",
        f"**Level:** {pack.get('level', '')}",
        "\n## Study notes\n",
        pack.get("notes", ""),
        "\n## Flashcards\n"
    ]
    for i, card in enumerate(pack.get("flashcards", []), 1):
        lines += [f"**{i}. {card.get('question','')}**", f"- {card.get('answer','')}", ""]
    lines.append("## Practice quiz\n")
    for i, q in enumerate(pack.get("quiz", []), 1):
        lines.append(f"**{i}. {q.get('question','')}**")
        for option in q.get("options", []):
            lines.append(f"- {option}")
        lines.append(f"**Answer:** {q.get('answer','')}")
        lines.append(f"**Explanation:** {q.get('explanation','')}\n")
    lines.append("## Study plan\n")
    for step in pack.get("study_plan", []):
        lines.append(f"- {step}")
    lines.append(f"\n---\n_{pack.get('disclaimer','')}_")
    return "\n".join(lines)


def launch_gradio():
    import gradio as gr

    def build(subject, topic, level, source_text, count):
        pack = generate_study_pack(subject, topic, level, source_text, count)
        markdown = format_pack(pack)
        return markdown, markdown

    with gr.Blocks(title="AI Study Pack Generator", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 📚 AI Study Pack Generator\nCreate notes, flashcards, practice quizzes, and a study plan.")
        with gr.Row():
            subject = gr.Textbox(label="Subject", value="Biology", placeholder="e.g. Biology")
            topic = gr.Textbox(label="Topic", placeholder="e.g. Cell structure", scale=2)
        with gr.Row():
            level = gr.Dropdown(
                ["Middle school", "High school", "College / University", "Beginner", "Advanced"],
                value="High school", label="Study level"
            )
            count = gr.Slider(3, 20, value=8, step=1, label="Number of flashcards / quiz questions")
        source_text = gr.Textbox(
            label="Study material (optional)", lines=8,
            placeholder="Paste class notes, textbook excerpts, or learning objectives here..."
        )
        generate = gr.Button("Generate study pack", variant="primary")
        output = gr.Markdown()
        download = gr.File(label="Download study pack (.md)")
        def build_with_file(subject, topic, level, source_text, count):
            pack = generate_study_pack(subject, topic, level, source_text, count)
            content = format_pack(pack)
            path = "study_pack.md"
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return content, path
        generate.click(build_with_file, [subject, topic, level, source_text, count], [output, download])
        gr.Markdown("Tip: Set `OPENAI_API_KEY` to enable AI generation. Without it, template mode is used.")
    demo.launch(share=True)


def run_streamlit():
    import streamlit as st

    st.set_page_config(page_title="AI Study Pack Generator", page_icon="📚", layout="wide")
    st.title("📚 AI Study Pack Generator")
    st.write("Turn a topic or your class notes into revision notes, flashcards, a quiz, and a study plan.")
    with st.sidebar:
        st.header("Study settings")
        subject = st.text_input("Subject", "Biology")
        level = st.selectbox("Study level", ["Middle school", "High school", "College / University", "Beginner", "Advanced"])
        count = st.slider("Number of flashcards / quiz questions", 3, 20, 8)
        st.caption("AI mode uses OPENAI_API_KEY from Streamlit Secrets. Otherwise, template mode runs locally.")
    topic = st.text_input("Topic", placeholder="e.g. Cell structure")
    source_text = st.text_area("Study material (optional)", height=220, placeholder="Paste class notes, textbook excerpts, or learning objectives...")
    if st.button("Generate study pack", type="primary"):
        if not topic.strip():
            st.error("Please enter a topic.")
        else:
            with st.spinner("Building your study pack..."):
                pack = generate_study_pack(subject, topic, level, source_text, count)
            st.session_state["study_pack"] = pack
            st.session_state["study_pack_md"] = format_pack(pack)

    if "study_pack" in st.session_state:
        pack = st.session_state["study_pack"]
        st.success("Your study pack is ready.")
        tab1, tab2, tab3, tab4 = st.tabs(["Notes", "Flashcards", "Quiz", "Study plan"])
        with tab1:
            st.markdown(pack.get("notes", ""))
        with tab2:
            for i, card in enumerate(pack.get("flashcards", []), 1):
                with st.expander(f"Flashcard {i}: {card.get('question','')}"):
                    st.write(card.get("answer", ""))
        with tab3:
            for i, question in enumerate(pack.get("quiz", []), 1):
                st.markdown(f"**{i}. {question.get('question','')}**")
                st.radio("Choose an answer", question.get("options", []), key=f"quiz_{i}")
                with st.expander("Show answer and explanation"):
                    st.write(f"**Answer:** {question.get('answer','')}")
                    st.write(question.get("explanation", ""))
        with tab4:
            for step in pack.get("study_plan", []):
                st.markdown(f"- {step}")
        st.info(pack.get("disclaimer", ""))
        st.download_button(
            "⬇️ Download complete study pack",
            data=st.session_state["study_pack_md"],
            file_name="study_pack.md",
            mime="text/markdown"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", choices=["gradio", "streamlit"], default="streamlit")
    args, _ = parser.parse_known_args()
    if args.ui == "gradio":
        launch_gradio()
    else:
        run_streamlit()
      # ============================================================
# AI STUDY PACK GENERATOR - ADVANCED VERSION 2.0
# Developer: Sidra Asghar | Mentor Guided Project
# Stack: Python + Gemini 1.5 Flash (FREE) + Streamlit + GitHub
# Features: RAG + PDF Upload + Urdu Mode + Past Paper + Quiz Scoring + Weak Topic + Chat + PDF Download
# Total Cost: 0 Rupees - 100% Free
# ============================================================

import streamlit as st
import google.generativeai as genai
import PyPDF2
import io
import re
import time
import random
from datetime import datetime

# ---------- 1. PAGE CONFIG ----------
st.set_page_config(page_title="AI Study Pack Generator - Advanced", page_icon="📚", layout="wide")
st.markdown("""
<style>
.main {background-color: #f8f9fa;}
.stButton>button {background-color: #FF4B4B; color: white; font-weight: bold; border-radius: 10px; height: 45px;}
</style>
""", unsafe_allow_html=True)

st.title("📚 AI Study Pack Generator - Advanced & FREE")
st.markdown("### ✅ 100% Free | ✅ Answers ONLY from YOUR Book | ✅ No Hallucination | ✅ Urdu + English | ✅ BISE Past Paper")
st.markdown("---")

# ---------- 2. SIDEBAR - ALL SETTINGS ----------
st.sidebar.image("https://cdn-icons-png.flaticon.com/512/3135/3135755.png", width=100)
st.sidebar.header("⚙️ Control Panel")
subject = st.sidebar.text_input("📘 Subject", "Biology")
topic = st.sidebar.text_input("🎯 Topic", "Photosynthesis")
level = st.sidebar.selectbox("🎓 Study Level", ["Middle School", "Matric (9-10)", "FSc / Intermediate", "University", "CSS / Entry Test"])
language = st.sidebar.selectbox("🌍 Language / Zuban", ["English", "Roman Urdu", "Urdu"])
difficulty = st.sidebar.selectbox("📊 Difficulty", ["Easy", "Medium", "Hard", "Board Exam Level"])
num_cards = st.sidebar.slider("🃏 Flashcards Count", 5, 20, 10)
num_q = st.sidebar.slider("❓ Quiz Questions Count", 5, 20, 10)
mode = st.sidebar.selectbox("🚀 Choose Mode", [
    "1. Full Study Pack (Notes + Flashcards + Quiz + Plan)",
    "2. Chat With My PDF",
    "3. Past Paper Mode - BISE Pattern",
    "4. Interactive Quiz + Weak Topic Finder",
    "5. Quick Revision - 1 Page Summary"
])
st.sidebar.markdown("---")
st.sidebar.info("💡 Tip: Upload your book PDF for 10x more accurate answers. Without PDF, AI uses general knowledge.")

# ---------- 3. GEMINI FREE SETUP ----------
api_key = ""
try:
    api_key = st.secrets.get("GEMINI_API_KEY", "")
except:
    api_key = ""
model = None
if api_key and api_key.startswith("AIza"):
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")
        st.sidebar.success("🟢 Gemini AI Connected - FREE")
    except Exception as e:
        st.sidebar.error(f"Gemini Error: {e}")
else:
    st.sidebar.warning("🟡 Template Mode - Add GEMINI_API_KEY in Secrets for AI Mode")

def call_gemini(prompt):
    """Call Gemini with error handling for free quota"""
    if model is None:
        return "⚠️ AI Mode is OFF. Please add GEMINI_API_KEY in Streamlit Secrets. Currently showing Template."
    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        if "quota" in str(e).lower():
            return "⏳ Free quota finished for 1 minute. Please wait 60 seconds and try again. This is normal in FREE version."
        return f"AI Error: {e}"

# ---------- 4. PDF READING + SMART RAG ----------
def read_pdf_full(file):
    reader = PyPDF2.PdfReader(file)
    all_text = ""
    pages = []
    for i, page in enumerate(reader.pages):
        t = page.extract_text()
        if t:
            all_text += f"\n--- PAGE {i+1} ---\n" + t
            pages.append((i+1, t))
    return all_text, pages

def find_best_chunks(all_text, topic, max_chars=14000):
    """Simple RAG: Find paragraphs that contain topic keywords"""
    if not all_text:
        return ""
    keywords = topic.lower().split()
    paragraphs = all_text.split("\n")
    scored = []
    for para in paragraphs:
        score = sum(1 for kw in keywords if kw in para.lower())
        if score > 0:
            scored.append((score, para))
    scored.sort(reverse=True, key=lambda x: x[0])
    result = "\n".join([p for _, p in scored[:40]])
    if len(result) < 500:
        result = all_text[:max_chars]
    return result[:max_chars]

def clean_text(text):
    return re.sub(r'\s+', ' ', text).strip()

# ---------- 5. MAIN INPUT AREA ----------
st.subheader("📂 Step 1: Add Your Study Material (For 100% Accurate Answers)")
col1, col2 = st.columns([1, 1])
with col1:
    uploaded_file = st.file_uploader("📄 Upload Book / Notes PDF", type=["pdf"], help="AI will read ONLY this PDF. Best for accuracy.")
with col2:
    pasted_text = st.text_area("✍️ OR Paste Your Notes / Book Text Here", height=155, placeholder="Paste chapter text here...")

source_text = ""
total_pages = 0
if uploaded_file:
    with st.spinner("📖 Reading your PDF..."):
        full_text, pages_list = read_pdf_full(uploaded_file)
        total_pages = len(pages_list)
        source_text = find_best_chunks(full_text, topic)
        st.success(f"✅ PDF Read Successfully: {total_pages} pages | {len(full_text)} characters | AI will use ONLY relevant parts")
        with st.expander("👀 See What AI Read From Your PDF"):
            st.text(source_text[:3000])
elif pasted_text:
    source_text = pasted_text[:14000]
    st.success("✅ Text Added. AI will use ONLY this text.")
else:
    source_text = "No material provided. Use expert general knowledge but clearly mention it is general knowledge."
    st.warning("⚠️ No PDF uploaded. For best accuracy, upload PDF. Currently using general knowledge.")

# Language instruction
lang_map = {
    "English": "Answer in clear, simple English with easy examples.",
    "Roman Urdu": "Answer in Roman Urdu (Urdu written in English letters). Very simple, easy, like a friendly teacher explaining.",
    "Urdu": "Answer in proper Urdu script."
}
lang_instruction = lang_map[language]

base_prompt = f"""
You are a world-class expert teacher for Pakistani students.
Subject: {subject}, Topic: {topic}, Level: {level}, Difficulty: {difficulty}
Language Rule: {lang_instruction}

CRITICAL RULES - MUST FOLLOW:
1. Use ONLY the Study Material below. Do NOT hallucinate or make up facts.
2. If answer is NOT in material, clearly say "Not in your material".
3. For every point, add Source Reference like [From Material - Page/Para].
4. Use simple language, short sentences, real-life examples from Pakistan.
5. Make content exam-oriented, not boring theory.

STUDY MATERIAL (TRUSTED SOURCE):
{source_text}
"""

# ---------- 6. MODE 1: FULL STUDY PACK ----------
if mode.startswith("1."):
    st.subheader(f"📖 Full Study Pack: {topic}")
    if st.button("🚀 Generate Advanced Study Pack", use_container_width=True):
        with st.spinner("🤖 AI is reading your material and creating Notes + Flashcards + Quiz + Plan... Please wait 20 sec"):
            prompt = base_prompt + f"""
            Create a COMPLETE study pack in Markdown:

            ## 1. REVISION NOTES (10-12 points)
            - Each point 1-2 lines, simple, with example and [Source]

            ## 2. KEY DEFINITIONS (5 terms)
            - Term: Definition in 1 line

            ## 3. FLASHCARDS ({num_cards} cards)
            Format: Q: ... | A: ...

            ## 4. QUIZ ({num_q} MCQs)
            Follow Bloom's Taxonomy:
            - 30% Easy (Remember)
            - 40% Medium (Understand / Apply)
            - 30% Hard (Analyze / Evaluate)
            Each MCQ: Question, A) B) C) D), Correct Answer, Explanation + Source
            Make options tricky, not obvious. No repeated pattern.

            ## 5. 3-DAY STUDY PLAN
            Day 1: Learn, Day 2: Practice, Day 3: Test

            ## 6. EXPECTED BOARD QUESTIONS
            2 Long + 3 Short questions that can come in exam from this topic.
            """
            result = call_gemini(prompt)
            st.markdown(result)
            st.download_button("⬇️ Download Complete Study Pack", result, file_name=f"{topic}_study_pack.txt", mime="text/plain")
            st.balloons()

# ---------- 7. MODE 2: CHAT WITH PDF ----------
elif mode.startswith("2."):
    st.subheader("💬 Chat With Your PDF - Ask Anything")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    user_q = st.text_input("Ask a question from your PDF:", placeholder="e.g. Explain photosynthesis in easy words with example")
    if st.button("💬 Ask AI"):
        if user_q:
            prompt = base_prompt + f"\nStudent Question: {user_q}\nAnswer in detail, step-by-step, with example and source. If not in material, say so."
            with st.spinner("Searching in your PDF..."):
                ans = call_gemini(prompt)
                st.session_state.chat_history.append((user_q, ans))
    for q, a in reversed(st.session_state.chat_history):
        st.markdown(f"**🧑 You:** {q}")
        st.markdown(f"**🤖 AI:** {a}")
        st.markdown("---")
    if st.button("Clear Chat"):
        st.session_state.chat_history = []

# ---------- 8. MODE 3: PAST PAPER ----------
elif mode.startswith("3."):
    st.subheader("📝 BISE Past Paper Generator")
    board = st.selectbox("Select Board", ["Lahore", "Karachi", "Islamabad", "Rawalpindi", "Faisalabad", "Multan", "Peshawar", "Quetta"])
    if st.button("📝 Generate Board Paper"):
        prompt = base_prompt + f"""
        Generate a {board} Board Exam Paper for {subject} - {topic}:
        TIME: 1.5 Hours, MARKS: 50
        SECTION A: 10 MCQs (1 mark each) - with Answer Key at end
        SECTION B: 5 Short Questions (2 marks each) - Attempt any 4
        SECTION C: 2 Long Questions (5 marks each)
        All questions ONLY from material. Add Marking Scheme and Difficulty Level for each question.
        """
        with st.spinner("Making Board Paper..."):
            out = call_gemini(prompt)
            st.markdown(out)
            st.download_button("⬇️ Download Paper", out, file_name="board_paper.txt")

# ---------- 9. MODE 4: INTERACTIVE QUIZ + WEAK TOPIC ----------
elif mode.startswith("4."):
    st.subheader("🎯 Interactive Quiz + Weak Topic Finder")
    st.info("⏱️ Challenge: Try to finish in 5 minutes. After quiz, AI will tell you your weak topic.")
    if st.button("🎯 Generate Interactive Quiz"):
        prompt = base_prompt + f"""
        Generate {num_q} MCQs ONLY from material.
        For each, format EXACTLY:
        Q1. Question?
        A) Option1
        B) Option2
        C) Option3
        D) Option4
        Correct: B
        Explanation: ... + Source
        """
        with st.spinner("Making quiz..."):
            st.session_state.quiz_text = call_gemini(prompt)
    if "quiz_text" in st.session_state:
        st.markdown(st.session_state.quiz_text)
        st.markdown("---")
        st.subheader("📊 Weak Topic Finder")
        weak = st.text_input("Which topic did you get wrong? (e.g. Light Reaction, Calvin Cycle)")
        if st.button("🔍 Find My Weak Topic + Give Revision"):
            prompt2 = base_prompt + f"\nStudent is WEAK in: {weak}. Give 1-page super easy revision, 1 diagram description, 3 practice questions, and 1 memory trick."
            st.markdown(call_gemini(prompt2))

# ---------- 10. MODE 5: QUICK REVISION ----------
elif mode.startswith("5."):
    st.subheader("⚡ 1-Page Quick Revision")
    if st.button("⚡ Generate 1-Page Revision"):
        prompt = base_prompt + "\nCreate a 1-page revision: 5 Key Points, 3 Formulas/Definitions, 2 Common Mistakes Students Make, 1 Memory Trick. Very short, to-the-point."
        st.markdown(call_gemini(prompt))

st.markdown("---")
st.caption(f"Made by Sidra Asghar | 100% FREE using Gemini 1.5 Flash + Streamlit + GitHub | Version 2.0 Advanced | {datetime.now().year} | No Subscription Needed")
