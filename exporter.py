import os
import pandas as pd
from config import OUTPUT_DIR, OUTPUT_FILE

def export_to_csv(pairs, filename=None):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    output_path = os.path.join(OUTPUT_DIR, filename or OUTPUT_FILE)
    
    rows = []
    for pair in pairs:
        rows.append({
            "question": pair.get("question", ""),
            "answer": pair.get("answer", ""),
            "source_passage": pair.get("source_passage", ""),
            "question_type": pair.get("question_type", ""),
            "difficulty": pair.get("difficulty", ""),
            "section": pair.get("section", ""),
            "is_supported": pair.get("is_supported", False),
            "confidence": pair.get("confidence", 0.0),
            "verification_reason": pair.get("verification_reason", "")
        })
    
    df = pd.DataFrame(rows)
    df.to_csv(output_path, index=False, encoding='utf-8')
    
    print(f"\ndataset saved to {output_path}")
    print(f"total pairs: {len(df)}")
    print(f"verified pairs: {len(df[df['is_supported'] == True])}")
    print(f"question type breakdown:\n{df['question_type'].value_counts()}")
    print(f"difficulty breakdown:\n{df['difficulty'].value_counts()}")
    
    return output_path

def export_verified_only(pairs, filename="qa_dataset_verified.csv"):
    verified = [p for p in pairs if p.get("is_supported", False)]
    print(f"exporting {len(verified)} verified pairs out of {len(pairs)} total")
    return export_to_csv(verified, filename)