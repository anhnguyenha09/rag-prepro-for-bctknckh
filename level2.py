"""
level2.py
─────────────────────────────────────────────────────────────────────────────
Bước 2: Upload file đã xử lý từ 001/ lên MinIO / rag-processed/

Quy trình:
  1. Kiểm tra prefix `rag-processed/` trên bucket `syllabus`:
     → Nếu chưa có: "tạo" bằng cách upload placeholder rỗng rồi xoá
       (MinIO không có khái niệm folder thật; folder xuất hiện khi có object)
  2. Duyệt 001/<doc_type>/ cho từng loại tài liệu
  3. Với mỗi file, kiểm tra xem `rag-processed/<doc_type>/<filename>` đã tồn
     tại trên MinIO chưa
     → Nếu rồi: bỏ qua
     → Nếu chưa: upload lên đúng prefix
─────────────────────────────────────────────────────────────────────────────
"""

import io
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
    MINIO_PROCESSED_PREFIX,
    LOCAL_PROCESSED_DIR,
    DOCUMENT_TYPES,
)

# ── Helpers ──────────────────────────────────────────────────────────────────

def object_exists(client: Minio, bucket: str, object_name: str) -> bool:
    """Trả về True nếu object tồn tại trên MinIO."""
    try:
        client.stat_object(bucket, object_name)
        return True
    except S3Error as e:
        if e.code == "NoSuchKey":
            return False
        raise  # lỗi khác → ném lại


def prefix_has_objects(client: Minio, bucket: str, prefix: str) -> bool:
    """Kiểm tra xem prefix có ít nhất 1 object không."""
    objects = list(client.list_objects(bucket, prefix=prefix, recursive=False))
    return len(objects) > 0


def ensure_processed_prefix(client: Minio) -> None:
    """
    Đảm bảo prefix rag-processed/ và 3 thư mục con tồn tại trên MinIO.
    MinIO không cần tạo folder thật — chỉ cần upload 1 object có tên đúng
    pattern là folder tự hiện ra trong UI.
    Chúng ta tạo 1 .gitkeep ẩn rồi để nguyên (nhẹ, vô hại).
    """
    for doc_type in DOCUMENT_TYPES:
        keep_key = f"{MINIO_PROCESSED_PREFIX}/{doc_type}/.gitkeep"
        if not object_exists(client, MINIO_BUCKET, keep_key):
            client.put_object(
                MINIO_BUCKET,
                keep_key,
                data=io.BytesIO(b""),
                length=0,
                content_type="application/octet-stream",
            )
            print(f"  [INIT] Tạo thư mục: {MINIO_PROCESSED_PREFIX}/{doc_type}/")


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 60)
    print("LEVEL 2 — Upload từ 001/ → MinIO / rag-processed/")
    print("=" * 60)

    client = Minio(
        MINIO_ENDPOINT,
        access_key=MINIO_ACCESS_KEY,
        secret_key=MINIO_SECRET_KEY,
        secure=MINIO_SECURE,
    )

    if not client.bucket_exists(MINIO_BUCKET):
        print(f"[ERROR] Bucket '{MINIO_BUCKET}' không tồn tại trên MinIO!")
        sys.exit(1)

    # Đảm bảo cấu trúc thư mục trên MinIO
    print("\n[INFO] Kiểm tra / khởi tạo cấu trúc rag-processed/ trên MinIO...")
    ensure_processed_prefix(client)

    total_skipped  = 0
    total_uploaded = 0
    total_error    = 0

    for doc_type in DOCUMENT_TYPES:
        local_dir = LOCAL_PROCESSED_DIR / doc_type

        if not local_dir.exists():
            print(f"\n[WARN] Thư mục cục bộ không tồn tại: {local_dir}")
            continue

        docx_files = sorted(local_dir.glob("*.docx"))
        print(f"\n[INFO] {doc_type}: {len(docx_files)} file trong 001/")

        for local_path in docx_files:
            object_name = f"{MINIO_PROCESSED_PREFIX}/{doc_type}/{local_path.name}"

            # Kiểm tra tồn tại trên MinIO
            try:
                exists = object_exists(client, MINIO_BUCKET, object_name)
            except S3Error as e:
                print(f"  [ERROR] Không thể kiểm tra '{object_name}': {e}")
                total_error += 1
                continue

            if exists:
                print(f"  [SKIP] {local_path.name} (đã có trên MinIO)")
                total_skipped += 1
                continue

            # Upload
            try:
                file_size = local_path.stat().st_size
                with open(local_path, "rb") as f:
                    client.put_object(
                        MINIO_BUCKET,
                        object_name,
                        data=f,
                        length=file_size,
                        content_type=(
                            "application/vnd.openxmlformats-officedocument"
                            ".wordprocessingml.document"
                        ),
                    )
                print(f"  [OK]   {local_path.name}  →  {object_name}")
                total_uploaded += 1
            except (S3Error, OSError) as e:
                print(f"  [ERROR] Không thể upload '{local_path.name}': {e}")
                total_error += 1

    print("\n" + "=" * 60)
    print(f"Tổng kết:")
    print(f"  Đã có (bỏ qua)  : {total_skipped} file")
    print(f"  Upload thành công: {total_uploaded} file")
    print(f"  Lỗi             : {total_error} file")
    print("=" * 60)


if __name__ == "__main__":
    main()