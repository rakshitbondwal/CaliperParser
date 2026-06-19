# Caliper Lab QA Pipeline

A modular, robust pipeline that takes a financial SEC 10-K filing and automatically generates a large, high-quality, and verified set of question-answer pairs — without requiring human authorship.

---

## Technical Approach & Architecture

The pipeline is split into four distinct steps designed for high precision, data integrity, and token efficiency:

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

### 1. Robust Section-Aware Parsing & Chunking
* **Regex Sectioning:** Standard SEC filings are structured in sequential "Items" (e.g. `Item 1. Business`, `Item 1A. Risk Factors`). The parser uses regex to identify transition points and segment the document by item. It also skips page numbers and Table of Contents headers using heuristics.
* **Sliding Window Chunking:** Instead of throwing away text (which cuts off sentences mid-word), the parser processes 100% of the text. It chunks each section using a sliding window (~3,000 characters with a 300-character overlap) and dynamically adjusts the chunk endpoints to sentence boundaries (`.`, `?`, `!`) to avoid context slicing.

### 2. High-Quality QA Generation
* **Flexible Prompting:** Instead of forcing comparisons or numeric calculations on qualitative chunks (which triggers LLM hallucinations), the model is instructed to choose the most natural question types supported by the chunk.
* **Question Diversity:** Prompt constraints encourage a mix of:
  - **Fact extraction** (explicit lookup)
  - **Numeric calculation** (basic financial math)
  - **Comparison** (comparing dates, values, or segments)
  - **Multi-step reasoning** (connecting multiple sentences to deduce an answer)

### 3. Double-Pass Verification (Anti-Hallucination)
* **Pass 1 (Programmatic Containment):** Before calling the LLM, the pipeline checks if the generated `source_passage` is an exact, whitespace-normalized substring of the original chunk. If it is not, the pair is immediately rejected. This is **100% free** and catches the majority of hallucinations before making API calls.
* **Pass 2 (LLM Entailment):** If it passes containment, a second API call acts as a strict fact-checker to verify if the generated `answer` is logically entailed and supported by the `source_passage`.

### 4. Early-Stopping and Safety
* **On-the-Fly Processing:** The pipeline processes chunks sequentially, generating and verifying on the fly. It stops immediately once the target number of verified pairs is met (default: 120), saving token budget and API costs.
* **Windows Unicode Safe:** Catch blocks reconfigure stdout to handle special characters (e.g. checkboxes `☒` / `☐` common in SEC filings) without crashing Windows terminal environments.
* **Rate Limit Resilient:** Every API call is wrapped in an exponential backoff retry loop to handle Groq rate limits (HTTP 429) gracefully.

---

## Directory Structure

```
caliper-qa-pipeline/
│
├── main.py            # Entry point; manages the on-the-fly pipeline & early stopping
├── pdf_parser.py      # Extracts PDF text, detects Items, & performs sliding window chunking
├── generator.py       # Handles LLM call & JSON parsing for QA generation
├── verifier.py        # Programmatic substring check & LLM entailment verification
├── exporter.py        # Exports verified & failed datasets with UTF-8 encoding
├── config.py          # Model configuration, character thresholds, and targets
├── requirements.txt   # Dependencies (pdfplumber, groq, pandas, python-dotenv)
├── .env               # API credentials (gitignored)
└── output/
    ├── qa_dataset_all.csv        # Contains all generated QA pairs (including failed ones)
    └── qa_dataset_verified.csv   # Contains only verified, hallucination-free QA pairs
```

---

## Setup & Execution

### 1. Configure the Environment
Ensure Python 3.8+ is installed. Clone the repository and navigate to the project directory:

```bash
python -m venv venv
venv\Scripts\activate  # On Windows
source venv/bin/activate  # On Mac/Linux
pip install -r requirements.txt
```

### 2. Configure Credentials
Create a `.env` file in the root directory:
```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Run the Pipeline
Run the pipeline to parse the PDF, generate the pairs, and verify them:
```bash
python main.py
```

---

## Dataset Analysis (Generated Sample)

The pipeline processed `apple_10k.pdf` (121 pages, ~410,000 characters) and generated **122 verified, hallucination-free QA pairs** from the first 40 chunks (Business, Risk Factors, and general items).

### Question Type Breakdown
* **Fact extraction:** 95 pairs (77.9%)
* **Multi-step reasoning:** 21 pairs (17.2%)
* **Numeric calculation:** 5 pairs (4.1%)
* **Comparison:** 1 pair (0.8%)

### Difficulty Breakdown
* **Easy:** 47 pairs (38.5%)
* **Medium:** 45 pairs (36.9%)
* **Hard:** 30 pairs (24.6%)

---

## Scaling to Multiple Documents or 1,000+ QA Pairs

To scale this pipeline to process hundreds of documents or generate thousands of verified pairs at production-grade throughput, we would implement the following architectural enhancements:

### 1. Asynchronous Execution & Concurrency
* **Current Limitation:** Sequential processing makes ~2 requests per chunk. Running 1,000 chunks sequentially would take 15–20 minutes.
* **Scale Solution:** Refactor `main.py` using Python's `asyncio` and `httpx` (or the async Groq client). We can use an `asyncio.Queue` with a bounded concurrency worker pool (e.g. `asyncio.Semaphore(10)`) to run generations and verifications in parallel.

### 2. Rate Limit & Cost Management
* **Current Limitation:** Free-tier API keys hit Tokens Per Day (TPD) limits quickly on large models.
* **Scale Solution:**
  - **Batch APIs:** For offline generation at scale, use the **Batch API** endpoints (available on OpenAI/Anthropic/Groq). Batch jobs process asynchronously within 24 hours, have **50% lower cost**, and separate, much higher rate limit pools.
  - **Token Bucket Rate Limiter:** Implement a centralized token-bucket rate limiter that throttles outgoing requests based on both RPM and TPM organization quotas.
  - **Model Tiering:** Use a fast, cheap model (e.g., `llama-3.1-8b-instant`) for initial QA generation and programmatic filtering, and reserve a larger model (e.g., `llama-3.3-70b-versatile` or `gpt-4o`) solely for final, high-confidence entailment verification.

### 3. Ingestion & Document Processing Pipelines
* **Current Limitation:** `pdfplumber` runs on a single CPU thread and struggles with heavy table structures.
* **Scale Solution:**
  - **Distributed Processing:** Use worker queues like **Celery** with **Redis/RabbitMQ** to distribute document parsing and text extraction tasks across multiple CPU cores or server instances.
  - **Layout-Aware Parsing:** Replace plain text extraction with layout-aware parsers (e.g., **Unstructured**, **LlamaParse**, or **Marker**) to extract complex financial tables as clean markdown tables. This significantly improves the quality of quantitative and comparative QA pairs.

### 4. Quality Control & Consensus Voting
* **Current Limitation:** A single LLM call is used for entailment verification.
* **Scale Solution:** Use a consensus voting scheme where two distinct small models verify the QA pair. If they disagree, escalate the pair to a larger teacher model (e.g. Claude 3.5 Sonnet) or a human-in-the-loop audit queue.