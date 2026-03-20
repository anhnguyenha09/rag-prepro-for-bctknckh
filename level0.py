"""
level0.py
─────────────────────────────────────────────────────────────────────────────
Bước 0: Tải tài liệu từ MinIO về máy cá nhân.

Quy trình:
  1. Kết nối MinIO, duyệt bucket `syllabus` / prefix `rag-raw/`
  2. Với mỗi file .docx tìm thấy trong 3 thư mục con:
       rag-raw/syllabus/
       rag-raw/curriculum/
       rag-raw/career_description/
  3. Tính SHA-256 của object (stream từ MinIO, không download toàn bộ trước)
  4. Nếu hash chưa có trong DB cục bộ → download vào:
       000/<doc_type>/<filename>.docx
  5. Lưu hash vào .downloaded_hashes.json để lần sau bỏ qua file trùng.
─────────────────────────────────────────────────────────────────────────────
"""

import hashlib
import json
import sys
from pathlib import Path

from minio import Minio
from minio.error import S3Error

from config import (
    MINIO_ENDPOINT,
    MINIO_ACCESS_KEY,
    MINIO_SECRET_KEY,
    MINIO_SECURE,
    MINIO_BUCKET,
    MINIO_RAW_PREFIX,
    LOCAL_RAW_DIR,
    DOCUMENT_TYPES,
    HASH_DB_PATH,
)

# ── Helpers ──────────────────────────────────────────────────────────────────

def load_hash_db() -> dict:
    """Load SHA-256 hash database from disk (tạo mới nếu chưa có)."""
    if HASH_DB_PATH.exists():
        with open(HASH_DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_hash_db(db: dict) -> None:
    """Persist hash database to disk."""
    with open(HASH_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)


def sha256_of_object(client: Minio, bucket: str, object_name: str) -> str:
    """
    Tính SHA-256 bằng cách stream object từ MinIO.
    Không lưu toàn bộ nội dung vào RAM.
    """
    response = None
    try:
        response = client.get_object(bucket, object_name)
        h = hashlib.sha256()
        for chunk in response.stream(amt=1024 * 64):  # 64 KB chunks
            h.update(chunk)
        return h.hexdigest()
    finally:
        if response:
            response.close()
            response.release_conn()


def ensure_local_dirs() -> None:
    """Tạo cây thư mục 000/<doc_type>/ nếu chưa có."""
    for doc_type in DOCUMENT_TYPES:
        (LOCAL_RAW_DIR / doc_type).mkdir(parents=True, exist_ok=True)


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 60)
    print("LEVEL 0 — Download từ MinIO → 000/")
    print("=" * 60)

    # Khởi tạo MinIO client
    client = Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )

    # Kiểm tra bucket tồn tại
    if not client.bucket_exists(MINIO_BUCKET):
        print(f"[ERROR] Bucket '{MINIO_BUCKET}' không tồn tại trên MinIO!")
        sys.exit(1)

    ensure_local_dirs()
    hash_db = load_hash_db()

    total_found   = 0
    total_skipped = 0
    total_new     = 0

    for doc_type in DOCUMENT_TYPES:
        prefix = f"{MINIO_RAW_PREFIX}/{doc_type}/"
        print(f"\n[INFO] Đang quét: {MINIO_BUCKET}/{prefix}")

        try:
            objects = list(client.list_objects(MINIO_BUCKET, prefix=prefix, recursive=True))
        except S3Error as e:
            print(f"  [WARN] Không thể liệt kê objects: {e}")
            continue

        docx_objects = [o for o in objects if o.object_name.lower().endswith(".docx")]
        print(f"  Tìm thấy {len(docx_objects)} file .docx")
        total_found += len(docx_objects)

        for obj in docx_objects:
            object_name = obj.object_name
            filename    = Path(object_name).name

            # Tính hash
            try:
                file_hash = sha256_of_object(client, MINIO_BUCKET, object_name)
            except S3Error as e:
                print(f"  [ERROR] Không thể hash '{object_name}': {e}")
                continue

            # Kiểm tra trùng
            if file_hash in hash_db:
                print(f"  [SKIP]  {filename} (hash đã tồn tại → {hash_db[file_hash]})")
                total_skipped += 1
                continue

            # Download
            local_path = LOCAL_RAW_DIR / doc_type / filename
            try:
                client.fget_object(MINIO_BUCKET, object_name, str(local_path))
                hash_db[file_hash] = str(local_path.relative_to(LOCAL_RAW_DIR.parent))
                save_hash_db(hash_db)
                print(f"  [OK]    {filename}  →  {local_path}")
                total_new += 1
            except S3Error as e:
                print(f"  [ERROR] Không thể download '{object_name}': {e}")

    print("\n" + "=" * 60)
    print(f"Tổng kết:")
    print(f"  Tìm thấy : {total_found} file")
    print(f"  Đã có    : {total_skipped} file (bỏ qua)")
    print(f"  Mới tải  : {total_new} file")
    print("=" * 60)


if __name__ == "__main__":
    main()