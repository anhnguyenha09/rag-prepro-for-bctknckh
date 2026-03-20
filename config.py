"""
config.py - Shared configuration loader for the RAG pipeline.
Reads all settings from the .env file in the project root.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ── Locate project root (folder containing this file) ──────────────────────
PROJECT_ROOT = Path(__file__).parent.resolve()
load_dotenv(PROJECT_ROOT / ".env")

# ── MinIO ───────────────────────────────────────────────────────────────────
MINIO_ENDPOINT   = os.getenv("MINIO_ENDPOINT",   "203.113.132.48:8008")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "course2")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "course2-s3-uiauia")
MINIO_SECURE     = os.getenv("MINIO_SECURE", "false").lower() == "true"

# ── Bucket & prefixes ───────────────────────────────────────────────────────
MINIO_BUCKET           = os.getenv("MINIO_BUCKET",            "syllabus")
MINIO_RAW_PREFIX       = os.getenv("MINIO_RAW_PREFIX",        "rag-raw")
MINIO_PROCESSED_PREFIX = os.getenv("MINIO_PROCESSED_PREFIX",  "rag-processed")

# ── Local directories ───────────────────────────────────────────────────────
LOCAL_RAW_DIR       = PROJECT_ROOT / os.getenv("LOCAL_RAW_DIR",       "000")
LOCAL_PROCESSED_DIR = PROJECT_ROOT / os.getenv("LOCAL_PROCESSED_DIR", "001")

# ── Document types ──────────────────────────────────────────────────────────
_raw_types     = os.getenv("DOCUMENT_TYPES", "syllabus,curriculum,career_description")
DOCUMENT_TYPES = [t.strip() for t in _raw_types.split(",") if t.strip()]

# ── Hash-tracking file (lives in project root) ──────────────────────────────
HASH_DB_PATH = PROJECT_ROOT / ".downloaded_hashes.json"