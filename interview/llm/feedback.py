from interview.utils.logger import setup_logger

logger = setup_logger("feedback")


FEEDBACK_PROMPT = """You are an expert interview coach. Generate a comprehensive final report.

Candidate Profile: {profile}

Interview Summary:
{qa_pairs}

Evaluations:
{evaluations}

Provide a professional, encouraging, and detailed final report including:
- Overall performance
- Strengths
- Areas for improvement  
- Specific recommendations

Return the report in clear markdown format.
"""

def generate_final_report(
    profile: dict,
    questions_and_answers: list[dict],
    evaluations: list[dict],
    client: any,
) -> str:
    try:
        # Format QA pairs properly
        qa_text = ""
        for qa in questions_and_answers:
            qa_text += f"Q: {qa.get('question', '')}\n"
            qa_text += f"A: {qa.get('answer', '')}\n\n"

        # Format evaluations
        eval_text = ""
        for ev in evaluations:
            eval_text += f"Question: {ev.get('question', '')}\n"
            eval_text += f"Score: {ev.get('overall_score', 0)}\n"
            eval_text += f"Feedback: {ev.get('feedback', '')}\n\n"

        prompt = FEEDBACK_PROMPT.format(
            profile=str(profile),
            qa_pairs=qa_text,
            evaluations=eval_text,
        )

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a helpful interview coach."},
                {"role": "user", "content": prompt}
            ],
            
        )

        return response.choices[0].message.content.strip()

    except Exception as exc:
        logger.error("Final report generation failed: %s", exc)
        return "Could not generate final report due to an error."