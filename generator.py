import json
import re
from groq import Groq
from config import GROQ_API_KEY, MODEL_NAME

client = Groq(api_key=GROQ_API_KEY)

QUESTION_TYPES = ["fact extraction", "numeric calculation", "comparison", "multi-step reasoning"]
DIFFICULTY_LEVELS = ["easy", "medium", "hard"]

def clean_json_response(raw_text):
    raw_text = re.sub(r"```json|```", "", raw_text).strip()
    match = re.search(r"(\[.*\])", raw_text, re.DOTALL)
    if match:
        return match.group(1)
    return raw_text

def generate_qa_pairs(chunk, num_questions=4):
    section = chunk["section"]
    text = chunk["text"]

    type_instructions = """
The questions must fall into one of these categories:
- "fact extraction": simple factual lookups (what, who, when, where)
- "numeric calculation": requires basic math or interpreting numbers/percentages in the text
- "comparison": comparing figures, segments, dates, or concepts
- "multi-step reasoning": connecting multiple sentences or facts in the text to draw a conclusion

Select the question types that are most natural and appropriate for the provided passage. Do not force numeric calculations or comparisons if the passage is purely qualitative.
"""

    prompt = f"""You are a financial analyst creating a high quality QA dataset from a 10-K SEC filing.

Given the following passage from the "{section}" section of a 10-K filing, generate exactly {num_questions} question-answer pairs.

PASSAGE:
{text}

{type_instructions}

Strict rules:
- Every question must be answerable ONLY from the passage above, not from outside knowledge
- Do not hallucinate or make up any numbers, names, or facts
- For numeric and comparison questions, reference actual figures from the passage
- Source passage must be the exact sentence(s) from the passage that prove the answer (must be a word-for-word substring)
- Vary difficulty across easy, medium, and hard

Respond ONLY with a JSON array. No markdown, no explanation, no preamble.
Each object must have these exact keys:
- "question": a clear, specific question
- "answer": the correct answer based strictly on the passage
- "source_passage": exact sentence(s) from the passage supporting the answer
- "question_type": one of ["fact extraction", "numeric calculation", "comparison", "multi-step reasoning"]
- "difficulty": one of ["easy", "medium", "hard"]

JSON array only:"""

    try:
        import time as t
        retries = 3
        backoff = 2
        response = None
        for attempt in range(retries):
            try:
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.5,
                    max_tokens=2000
                )
                break
            except Exception as e:
                err_str = str(e).lower()
                if "rate limit" in err_str or "429" in err_str or "503" in err_str:
                    if attempt < retries - 1:
                        print(f"    Rate limit/server error in generator (attempt {attempt+1}/{retries}). Retrying in {backoff}s...")
                        t.sleep(backoff)
                        backoff *= 2
                        continue
                raise e

        raw = response.choices[0].message.content.strip()
        cleaned = clean_json_response(raw)
        pairs = json.loads(cleaned)

        for pair in pairs:
            pair["section"] = section
            pair["chunk_text"] = text

        return pairs

    except json.JSONDecodeError as e:
        print(f"json parse error for section {section}: {e}")
        return []
    except Exception as e:
        print(f"error generating QA for section {section}: {e}")
        return []

if __name__ == "__main__":
    sample_chunk = {
        "section": "Business",
        "text": "Apple Inc. designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and accessories worldwide. The Company's fiscal year 2024 net sales were $391.0 billion, compared to $383.3 billion in fiscal 2023. iPhone net sales accounted for $201.1 billion of total net sales. Services net sales were $96.2 billion, representing a 13% increase year over year."
    }
    pairs = generate_qa_pairs(sample_chunk, num_questions=4)
    for p in pairs:
        print(p)