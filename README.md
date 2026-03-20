pip install -r requirements.txt

# Từng bước riêng lẻ:
python level0.py
python level1.py
python level2.py

# Hoặc cả 3 bước liên tiếp:
python run_pipeline.py



-----------------------
# RAG Pipeline — Tài liệu đào tạo

Pipeline 3 bước xử lý tài liệu `.docx` từ MinIO, chuẩn hoá bảng biểu, rồi
đẩy lại MinIO để phục vụ RAG.

---

## Cấu trúc thư mục

```
rag-pipeline/
│
├── .env                        # Cấu hình MinIO & đường dẫn (KHÔNG commit lên git)
├── .downloaded_hashes.json     # DB hash SHA-256 chống trùng (tự tạo khi chạy)
│
├── config.py                   # Loader cấu hình dùng chung cho cả 3 level
├── level0.py                   # Bước 0: Download MinIO rag-raw/ → 000/
├── level1.py                   # Bước 1: Xử lý bảng 000/ → 001/
├── level2.py                   # Bước 2: Upload 001/ → MinIO rag-processed/
├── run_pipeline.py             # Chạy cả 3 bước liên tiếp
│
├── requirements.txt
│
├── 000/                        # Thư mục tải xuống (tự tạo)
│   ├── syllabus/
│   ├── curriculum/
│   └── career_description/
│
└── 001/                        # Thư mục sau xử lý (tự tạo)
    ├── syllabus/
    ├── curriculum/
    └── career_description/
```

---

## Cấu trúc MinIO tương ứng

```
bucket: syllabus
│
├── rag-raw/
│   ├── syllabus/           ← nguồn đề cương
│   ├── curriculum/         ← nguồn chương trình đào tạo
│   └── career_description/ ← nguồn mô tả nghề nghiệp
│
└── rag-processed/          ← đích sau xử lý (tự tạo nếu chưa có)
    ├── syllabus/
    ├── curriculum/
    └── career_description/
```

---

## Cài đặt

```bash
cd rag-pipeline
pip install -r requirements.txt
```

---

## Cấu hình

Sửa file `.env` nếu cần thay đổi endpoint / credentials:

```env
MINIO_ENDPOINT=203.113.132.48:8008
MINIO_ACCESS_KEY=course2
MINIO_SECRET_KEY=course2-s3-uiauia
MINIO_SECURE=false

MINIO_BUCKET=syllabus
MINIO_RAW_PREFIX=rag-raw
MINIO_PROCESSED_PREFIX=rag-processed

LOCAL_RAW_DIR=000
LOCAL_PROCESSED_DIR=001

DOCUMENT_TYPES=syllabus,curriculum,career_description
```

---

## Chạy pipeline

### Chạy từng bước

```bash
python level0.py   # Download từ MinIO → 000/
python level1.py   # Xử lý bảng 000/ → 001/
python level2.py   # Upload 001/ → MinIO rag-processed/
```

### Chạy cả 3 bước 1 lần

```bash
python run_pipeline.py
```

---

## Chi tiết từng bước

### level0.py — Download
- Quét `rag-raw/syllabus/`, `rag-raw/curriculum/`, `rag-raw/career_description/`
- Tính SHA-256 từng object (stream, không load toàn bộ vào RAM)
- File chưa có hash → download vào `000/<doc_type>/`
- Hash lưu vào `.downloaded_hashes.json` để bỏ qua lần sau

### level1.py — Xử lý bảng
- Kiểm tra file đã có trong `001/` chưa → bỏ qua nếu rồi
- Với file mới: đọc docx bằng `python-docx`, tìm tất cả `<w:tbl>`
- Mỗi bảng được chuyển thành text ASCII:
  ```
  | cột A    | cột B    | cột C    |
  | -------- | -------- | -------- |
  | giá trị  | giá trị  | giá trị  |
  ```
- Xoá phần tử bảng khỏi XML, thay bằng đoạn văn bản
- Lưu docx mới vào `001/<doc_type>/`

### level2.py — Upload
- Tự tạo prefix `rag-processed/<doc_type>/` nếu chưa có trên MinIO
- Kiểm tra từng file trong `001/` đã tồn tại trên MinIO chưa
- Nếu chưa → upload với content-type docx chuẩn

---

## Lưu ý

- `000/` và `001/` KHÔNG cần commit lên git → thêm vào `.gitignore`
- `.downloaded_hashes.json` nên được giữ lại giữa các lần chạy để chống trùng
- Nếu cần reset và tải lại toàn bộ: xoá `.downloaded_hashes.json` và thư mục `000/`