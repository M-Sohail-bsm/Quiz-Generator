import json
import os
import streamlit as st
from groq import Groq

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")

FREE_MODELS = [
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
]


def get_api_key(ui_key: str) -> str:
    if ui_key and ui_key.strip():
        return ui_key.strip()
    return os.getenv("GROQ_API_KEY", "").strip()


def generate_quiz(
    api_key: str,
    model: str,
    topic: str,
    difficulty: str,
    num_questions: int,
) -> list[dict]:
    client = Groq(api_key=api_key)

    system_prompt = (
        "You are a quiz generator. Return ONLY a valid JSON array of objects "
        "(no markdown fences, no extra commentary). Each object must have:\n"
        '- "question": string\n'
        '- "options": array of exactly 4 distinct strings\n'
        '- "answer": string (must exactly match one item in "options")\n'
        '- "explanation": short string explaining why the answer is correct'
    )

    user_prompt = (
        f"Create {num_questions} {difficulty} multiple-choice questions about: {topic}."
    )

    response = client.chat.completions.create(
        model=model,
        temperature=0.4,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    raw_text = (response.choices[0].message.content or "").strip()
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        raw_text = "\n".join(line for line in lines if not line.startswith("```")).strip()

    quiz_data = json.loads(raw_text)
    if not isinstance(quiz_data, list):
        raise ValueError("Model response was not a JSON list.")
    return quiz_data


st.title("AI Quiz Generator")
st.caption("Generate interactive multiple-choice quizzes using the Groq API free tier.")

with st.sidebar:
    st.header("Settings")
    ui_api_key = st.text_input(
        "Groq API Key",
        type="password",
        help="Get a free key at console.groq.com, or set GROQ_API_KEY in your environment.",
    )
    model = st.selectbox("Model (Free Tier)", FREE_MODELS, index=0)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    num_questions = st.slider("Number of Questions", min_value=2, max_value=10, value=5)

topic = st.text_input("Quiz Topic", placeholder="e.g., Python decorators, World War II, Photosynthesis")

if "quiz" not in st.session_state:
    st.session_state.quiz = []
if "submitted" not in st.session_state:
    st.session_state.submitted = False

if st.button("Generate Quiz", type="primary"):
    api_key = get_api_key(ui_api_key)
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar or set GROQ_API_KEY.")
    elif not topic.strip():
        st.error("Please enter a quiz topic.")
    else:
        with st.spinner("Generating questions..."):
            try:
                st.session_state.quiz = generate_quiz(
                    api_key=api_key,
                    model=model,
                    topic=topic.strip(),
                    difficulty=difficulty,
                    num_questions=num_questions,
                )
                st.session_state.submitted = False
            except Exception as exc:
                st.error(f"Could not generate quiz: {exc}")

quiz = st.session_state.quiz

if quiz:
    with st.form("quiz_form"):
        user_answers = {}
        for idx, item in enumerate(quiz):
            st.subheader(f"Q{idx + 1}. {item['question']}")
            user_answers[idx] = st.radio(
                "Select an answer:",
                options=item["options"],
                key=f"q_{idx}",
                index=None,
            )
            st.divider()

        submitted = st.form_submit_button("Submit Quiz")
        if submitted:
            st.session_state.submitted = True
            st.session_state.user_answers = user_answers

    if st.session_state.submitted:
        answers = st.session_state.get("user_answers", {})
        score = 0
        for idx, item in enumerate(quiz):
            chosen = answers.get(idx)
            correct = item["answer"]
            if chosen == correct:
                score += 1
                st.success(f"Q{idx + 1}: Correct! — {item.get('explanation', '')}")
            else:
                st.error(
                    f"Q{idx + 1}: Your answer: {chosen or 'None'} | "
                    f"Correct: {correct} — {item.get('explanation', '')}"
                )
        st.metric("Final Score", f"{score} / {len(quiz)}")
