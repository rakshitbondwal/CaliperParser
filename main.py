import time
import sys
from pdf_parser import extract_text_from_pdf, chunk_by_section
from generator import generate_qa_pairs
from verifier import verify_qa_pair
from exporter import export_to_csv, export_verified_only
from config import TARGET_QA_PAIRS

# Ensure console supports UTF-8 to prevent encoding crashes on Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def run_pipeline():
    print("=" * 50)
    print("caliper lab QA pipeline starting...")
    print("=" * 50)

    # step 1 — parse and chunk
    print("\n[step 1] parsing PDF...")
    full_text = extract_text_from_pdf()
    chunks = chunk_by_section(full_text)

    if not chunks:
        print("no chunks found. check your PDF.")
        return

    # step 2 & 3 — generate and verify QA pairs on the fly
    print(f"\n[step 2 & 3] generating and verifying QA pairs from {len(chunks)} chunks...")
    all_verified_pairs = []
    passed_pairs = []
    
    questions_per_chunk = max(1, TARGET_QA_PAIRS // len(chunks) + 1)
    # If we have very few chunks, generate more questions per chunk
    if len(chunks) < 30:
        questions_per_chunk = max(4, questions_per_chunk)
        
    print(f"Targeting at least {TARGET_QA_PAIRS} verified QA pairs. Generating {questions_per_chunk} question(s) per chunk.")

    for i, chunk in enumerate(chunks):
        if len(passed_pairs) >= TARGET_QA_PAIRS:
            print(f"\nReached target of {TARGET_QA_PAIRS} verified pairs. Stopping early.")
            break

        print(f"  processing chunk {i+1}/{len(chunks)} | section: {chunk['section']}")
        pairs = generate_qa_pairs(chunk, num_questions=questions_per_chunk)
        
        # Verify on the fly
        for pair in pairs:
            verified_pair = verify_qa_pair(pair)
            all_verified_pairs.append(verified_pair)
            if verified_pair.get("is_supported", False):
                passed_pairs.append(verified_pair)
                
        print(f"    progress: {len(passed_pairs)} passed | {len(all_verified_pairs)} total generated")
        time.sleep(0.3)  # brief sleep to avoid rate limits

    print(f"\ngenerated {len(all_verified_pairs)} total QA pairs, of which {len(passed_pairs)} passed verification.")

    # step 4 — export
    print(f"\n[step 4] exporting dataset...")
    export_to_csv(all_verified_pairs, "qa_dataset_all.csv")
    export_verified_only(all_verified_pairs)

    print("\n" + "=" * 50)
    print("pipeline complete!")
    print("=" * 50)

if __name__ == "__main__":
    run_pipeline()