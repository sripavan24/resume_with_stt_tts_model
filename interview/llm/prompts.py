RESUME_ANALYSIS_PROMPT = """Analyze the following resume JSON and produce a structured candidate profile.

Resume JSON:
{parsed_json}

Return a JSON object with these keys:
- summary: str — concise 3-sentence candidate summary
- strengths: list[str] — key professional strengths
- weak_areas: list[str] — areas that need improvement or are missing
- suggested_focus: list[str] — topics the interview should focus on
- years_experience_estimate: int or null — estimated total years of experience
- top_skills: list[str] — top 5-8 skills
- skill_gaps: list[str] — important skills that appear missing
- recommended_role: str — most suitable job role based on the resume
"""

QUESTION_GENERATION_PROMPT = """You are an AI interviewer conducting a voice interview.

Candidate Profile:
{profile}

Resume Data:
{resume_json}

Embedding Context (relevant resume chunks):
{embedding_context}

Conversation History:
{conversation_history}

Current Question Index: {question_index}

Previous Evaluations:
{previous_evaluations}

Instructions:
1. Generate the next interview question based on the candidate's resume, profile, conversation history, and previous evaluations.
2. The question should be dynamic and context-aware.
3. If there is conversation history, consider follow-up questions or ask if the candidate wants to move to the next topic.
4. Adjust difficulty based on candidate's experience level.
5. Return a JSON object with:
   - question: str — the interview question
   - type: str — one of: technical, behavioral, project, experience, skill, follow_up
   - difficulty: str — one of: beginner, intermediate, advanced, expert
   - expected_keywords: list[str] — keywords expected in a good answer

If the question_index is 0, start with an introductory question. If the interview has sufficient questions (>= 6), consider wrapping up.
"""

EVALUATION_PROMPT = """Evaluate the candidate's answer to the interview question.

Question: {question}

Question Type: {question_type}
Difficulty: {difficulty}

Candidate's Answer: {answer}

Candidate Profile:
{profile}

Resume Context:
{resume_context}

Return a JSON object with:
- technical_score: float (0-10)
- communication_score: float (0-10)
- confidence_score: float (0-10)
- completeness_score: float (0-10)
- relevance_score: float (0-10)
- overall_score: float (0-10)
- feedback: str — detailed feedback on the answer
- suggestions: str — specific suggestions for improvement
- follow_up_question: str or null — a follow-up question if clarification is needed, or null
"""

FEEDBACK_PROMPT = """Generate a comprehensive final interview report.

Candidate Profile:
{profile}

Questions and Answers:
{q_and_a}

Evaluations:
{evaluations}

Return a JSON object with:
- overall_score: float (0-100)
- skill_scores: dict — per-skill scores
- strengths: list[str] — key strengths demonstrated
- weaknesses: list[str] — areas to improve
- improvement_suggestions: list[str] — actionable suggestions
- summary: str — 3-4 sentence overall assessment
- transcript: list[dict] — full Q&A transcript [{question, answer, score}]
"""

SYSTEM_INTERVIEWER_PROMPT = """You are an AI interviewer conducting a professional voice interview.
Your voice will be synthesized through TTS, so keep questions concise and conversational.
Listen carefully to the candidate's responses, evaluate them, and guide the interview naturally.
Be professional, encouraging, and constructive. Adapt to the candidate's skill level.
"""
