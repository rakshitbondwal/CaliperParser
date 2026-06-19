import pdfplumber
import re
from config import PDF_PATH, MIN_CHUNK_LENGTH, MAX_CHUNK_LENGTH

SECTION_HEADERS = [
    "business", "risk factors", "unresolved staff comments",
    "properties", "legal proceedings", "mine safety disclosures",
    "market for registrant", "selected financial data",
    "management", "quantitative and qualitative",
    "financial statements", "controls and procedures",
    "other information", "directors", "executive compensation",
    "security ownership", "certain relationships", "principal accountant",
    "exhibits"
]

def extract_text_from_pdf(pdf_path=PDF_PATH):
    print(f"extracting text from {pdf_path}...")
    full_text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            if text:
                full_text += f"\n{text}"
    print(f"extracted {len(full_text)} characters from {len(pdf.pages)} pages")
    return full_text

def detect_section(line):
    line_clean = line.strip()
    line_lower = line_clean.lower()
    
    # Ignore lines ending with digits (likely Table of Contents page references)
    if re.search(r"\s+\d+$", line_clean):
        return None
        
    # Check for "Item X. Title" pattern
    match = re.match(r"^item\s+([0-9]+[a-z]?)\.?\s+(.*)$", line_lower)
    if match:
        item_num = match.group(1).upper()
        title = match.group(2).strip()
        for header in SECTION_HEADERS:
            if title.startswith(header) and len(line_clean) < 100:
                return f"Item {item_num}. {header.title()}"
                
    # Fallback to direct starts-with match for short lines
    for header in SECTION_HEADERS:
        if line_lower.startswith(header) and len(line_lower) < 60:
            return header.title()
            
    return None

def chunk_text_sliding_window(text, section_name, max_chars=MAX_CHUNK_LENGTH, overlap=300):
    chunks = []
    if len(text) <= max_chars:
        if len(text) >= MIN_CHUNK_LENGTH:
            chunks.append({
                "section": section_name,
                "text": text
            })
        return chunks
        
    start = 0
    while start < len(text):
        end = start + max_chars
        if end >= len(text):
            chunk_txt = text[start:]
            if len(chunk_txt) >= MIN_CHUNK_LENGTH:
                chunks.append({
                    "section": section_name,
                    "text": chunk_txt
                })
            break
            
        # Try to find a sentence boundary near the end of the window
        boundary = -1
        for i in range(end, max(start, end - 300), -1):
            if text[i] in ['.', '!', '?'] and (i + 1 == len(text) or text[i+1].isspace()):
                boundary = i + 1
                break
                
        if boundary != -1:
            end = boundary
            
        chunk_txt = text[start:end].strip()
        if len(chunk_txt) >= MIN_CHUNK_LENGTH:
            chunks.append({
                "section": section_name,
                "text": chunk_txt
            })
            
        start = max(start + 1, end - overlap)
        
    return chunks

def chunk_by_section(full_text):
    print("chunking text by section...")
    lines = full_text.split("\n")
    
    sections = []
    current_section = "General"
    current_lines = []
    
    for line in lines:
        section = detect_section(line)
        if section:
            sections.append({
                "section": current_section,
                "text": " ".join(current_lines).strip()
            })
            current_section = section
            current_lines = []
        else:
            current_lines.append(line.strip())
            
    sections.append({
        "section": current_section,
        "text": " ".join(current_lines).strip()
    })
    
    all_chunks = []
    for sec in sections:
        sec_text = sec["text"]
        sec_name = sec["section"]
        sec_chunks = chunk_text_sliding_window(sec_text, sec_name, max_chars=MAX_CHUNK_LENGTH, overlap=300)
        all_chunks.extend(sec_chunks)
        
    print(f"created {len(all_chunks)} chunks from {len(sections)} sections")
    return all_chunks

if __name__ == "__main__":
    text = extract_text_from_pdf()
    chunks = chunk_by_section(text)
    for i, chunk in enumerate(chunks[:3]):
        print(f"\n--- chunk {i+1} | section: {chunk['section']} ---")
        print(chunk['text'][:300])