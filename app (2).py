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
