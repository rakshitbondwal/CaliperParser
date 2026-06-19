import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL_NAME = "llama-3.1-8b-instant"
PDF_PATH = "apple_10k.pdf"
OUTPUT_DIR = "output"
OUTPUT_FILE = "qa_dataset.csv"

MIN_CHUNK_LENGTH = 300
MAX_CHUNK_LENGTH = 3000
TARGET_QA_PAIRS = 120