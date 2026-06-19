import json
import re
from groq import Groq
from config import GROQ_API_KEY, MODEL_NAME

client = Groq(api_key=GROQ_API_KEY)

def normalize_whitespace(s):
    if not s:
        return ""
    return " ".join(str(s).split()).strip().lower()

def clean_json_response(raw_text):
    raw_text = re.sub(r"```json|```", "", raw_text).strip()
    match = re.search(r"(\{.*\})", raw_text, re.DOTALL)
    if match:
        return match.group(1)
    return raw_text

def verify_qa_pair(pair):
    question = pair.get("question", "")
    answer = pair.get("answer", "")
    source_passage = pair.get("source_passage", "")
    chunk_text = pair.get("chunk_text", "")

    # Programmatic check 1: source passage must not be empty
    if not source_passage.strip():
        pair["is_supported"] = False
        pair["confidence"] = 0.0
        pair["verification_reason"] = "source passage is empty"
        return pair

    # Programmatic check 2: source passage must be present in the original chunk text
    norm_source = normalize_whitespace(source_passage)
    norm_chunk = normalize_whitespace(chunk_text)
    
    if chunk_text and norm_source not in norm_chunk:
        pair["is_supported"] = False
        pair["confidence"] = 0.0
        pair["verification_reason"] = "source passage not found in the original chunk text"
        return pair

    prompt = f"""You are a strict fact-checker verifying QA pairs generated from a 10-K financial filing.

Check if the answer to the question is actually supported by the source passage.

QUESTION: {question}
ANSWER: {answer}
SOURCE PASSAGE: {source_passage}

Respond ONLY with a JSON object, no markdown, no explanation:
{{
    "is_supported": true or false,
    "confidence": a float between 0.0 and 1.0,
    "reason": "brief explanation of why the answer is or isn't supported"
}}

JSON only:"""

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
                    temperature=0.1,
                    max_tokens=300
                )
                break
            except Exception as e:
                err_str = str(e).lower()
                if "rate limit" in err_str or "429" in err_str or "503" in err_str:
                    if attempt < retries - 1:
                        print(f"    Rate limit/server error in verifier (attempt {attempt+1}/{retries}). Retrying in {backoff}s...")
                        t.sleep(backoff)
                        backoff *= 2
                        continue
                raise e

        raw = response.choices[0].message.content.strip()
        cleaned = clean_json_response(raw)
        result = json.loads(cleaned)

        pair["is_supported"] = result.get("is_supported", False)
        pair["confidence"] = result.get("confidence", 0.0)
        pair["verification_reason"] = result.get("reason", "")

        return pair

    except json.JSONDecodeError as e:
        print(f"json parse error in verifier: {e}")
        pair["is_supported"] = False
        pair["confidence"] = 0.0
        pair["verification_reason"] = "verification response parse failed"
        return pair
    except Exception as e:
        print(f"error verifying pair: {e}")
        pair["is_supported"] = False
        pair["confidence"] = 0.0
        pair["verification_reason"] = "verification api failed"
        return pair

def verify_all(pairs):
    print(f"verifying {len(pairs)} QA pairs...")
    verified = []
    for i, pair in enumerate(pairs):
        print(f"  verifying {i+1}/{len(pairs)}...", end="\r")
        verified_pair = verify_qa_pair(pair)
        verified.append(verified_pair)
    
    passed = [p for p in verified if p["is_supported"]]
    print(f"\nverification done: {len(passed)}/{len(verified)} pairs passed")
    return verified