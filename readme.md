# SEC 10-K QA Pipeline

A Python-based pipeline for extracting, chunking, and validating question-answer pairs from SEC 10-K filings. The pipeline parses PDF documents, chunks them by section using sliding windows, generates QA datasets using the Groq API, and runs verification checks to filter out hallucinations.

---

## Architecture & Flow

```
[SEC 10-K PDF]
      │
      ▼ (pdfplumber)
┌──────────────┐
│ Raw Text     │
└──────┬───────┘
      │
      ▼ (Regex detection & Sentence-aware Sliding Window)
┌──────────────┐
│  163 Chunks  │
└──────┬───────┘
      │
      ▼ (Sequential Generation - llama-3.1-8b-instant)
┌──────────────┐
│ QA Pairs     │
└──────┬───────┘
      │
      ├──────────────────────────────┐
      │ (Programmatic Substring Check)│
      ▼                              ▼
[Passed containment]          [Failed containment] ──► [Discarded] (Free)
      │
      ▼ (LLM Entailment Verification)
┌──────────────┐
│ LLM Checker  │
└──────┬───────┘
      │
      ├──────────────────────────────┐
      │                              │
      ▼ (True)                       ▼ (False)
[Verified Dataset]             [Discarded] (Saved to all_dataset.csv)
```

### 1. Section-Aware Parsing & Chunking
* **Regex-based Item Detection:** Standard SEC filings are segmented into numbered items (e.g., `Item 1. Business`, `Item 1A. Risk Factors`). The parser identifies these transition points to segment the text.
* **Sliding Window Chunking:** Chunks text into ~3,000 character windows with a 300-character overlap. Chunk endpoints are dynamically aligned to sentence boundaries (`.`, `?`, `!`) to preserve context.

### 2. QA Generation
* Generates a mix of fact extraction, numeric calculation, comparison, and multi-step reasoning questions tailored to each chunk's content.
* Restricts questions to the provided passage to ensure relevance and context containment.

### 3. Two-Pass Verification
* **Pass 1: Substring Containment:** Checks if the generated reference text is an exact, whitespace-normalized substring of the original chunk. Non-matching pairs are discarded before calling the LLM (eliminating unnecessary API costs).
* **Pass 2: Entailment Verification:** The verifier prompts a separate LLM call to confirm if the generated answer is logically supported by the source passage.

### 4. Control & Output
* Processes chunks sequentially and stops once the target number of verified pairs is met (configurable via `config.py`).
* Exports output to CSV format.
* Handles Windows terminal unicode/encoding issues dynamically.

---

## Directory Structure

```
caliper-qa-pipeline/
├── main.py            # CLI entry point; orchestrates parsing, generation, and verification
├── pdf_parser.py      # Extracts PDF text, detects SEC items, and chunks content
├── generator.py       # Interacts with the Groq API to generate QA candidates
├── verifier.py        # Validates QA candidates via substring checks and LLM entailment
├── exporter.py        # Handles CSV export for both verified and unverified runs
├── config.py          # Pipeline configuration parameters
├── requirements.txt   # Python dependencies
├── .env               # Local environment variables (API keys)
└── output/            # Directory for output datasets
```

---

## Setup & Usage

### 1. Installation
Ensure Python 3.8+ is installed. Clone the repository and set up a virtual environment:

```bash
python -m venv venv
venv\Scripts\activate      # On Windows
source venv/bin/activate   # On macOS/Linux
pip install -r requirements.txt
```

### 2. Environment Configuration
Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Running the Pipeline
Place your target PDF in the root directory (configured via `PDF_PATH` in `config.py`), then run:

```bash
python main.py
```

---

## Sample Metrics (Apple 10-K)

Tested on `apple_10k.pdf` (121 pages, ~410,000 characters). Generated **122 verified QA pairs** from the first 40 chunks:

### Question Types
* Fact extraction: 77.9% (95 pairs)
* Multi-step reasoning: 17.2% (21 pairs)
* Numeric calculation: 4.1% (5 pairs)
* Comparison: 0.8% (1 pair)

### Difficulty
* Easy: 38.5%
* Medium: 36.9%
* Hard: 24.6%

---

## Roadmap

Planned improvements for scalability and throughput:

- **Asynchronous Execution:** Refactor generator and verifier loops to run concurrently via `asyncio` and `httpx`.
- **Batch API Support:** Integrate batch processing endpoints to handle larger datasets at lower costs.
- **Model Tiering:** Use lighter models for initial chunk processing and candidate generation, reserving larger models for final verification.
- **Layout-Aware Ingestion:** Incorporate layout-aware parsers (e.g., Unstructured or Marker) to improve table extraction and financial metric QA pairs.
- **Consensus Verification:** Support multi-model voting or human-in-the-loop overrides for edge-case verifications.
