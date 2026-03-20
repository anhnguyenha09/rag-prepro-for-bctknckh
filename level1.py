"""
level1.py
─────────────────────────────────────────────────────────────────────────────
Bước 1: Xử lý bảng biểu trong .docx → lưu vào 001/

Quy trình:
  1. Duyệt toàn bộ file .docx trong 000/<doc_type>/
  2. Với mỗi file, kiểm tra file tương ứng đã có trong 001/<doc_type>/ chưa
     → Nếu rồi: bỏ qua
     → Nếu chưa: xử lý và lưu vào 001/<doc_type>/
  3. Xử lý: mỗi Table trong docx được chuyển thành đoạn text dạng:
       | cột1 | cột2 | cột3 |
       | ---- | ---- | ---- |   ← dòng phân cách header
       | val1 | val2 | val3 |
     Sau đó table bị xoá, thay bằng đoạn văn bản ASCII đó.
  4. Kết quả là file .docx không còn bảng, lưu tại 001/<doc_type>/<filename>
─────────────────────────────────────────────────────────────────────────────
"""

import copy
import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.oxml  import OxmlElement
import lxml.etree as etree

from config import (
    LOCAL_RAW_DIR,
    LOCAL_PROCESSED_DIR,
    DOCUMENT_TYPES,
)

# ── Table → ASCII text ────────────────────────────────────────────────────────

def cell_text(cell) -> str:
    """Lấy toàn bộ text trong 1 ô, gộp các paragraph, strip khoảng trắng."""
    parts = []
    for para in cell.paragraphs:
        text = para.text.strip()
        if text:
            parts.append(text)
    return " ".join(parts)


def table_to_text(table) -> str:
    """
    Chuyển đổi 1 Table object thành chuỗi ASCII dùng ký tự | và -.
    Xử lý merged cells (hspan): lấy text của ô đầu tiên trong merge.
    """
    # Thu thập dữ liệu thô theo hàng / cột
    rows_data = []
    for row in table.rows:
        row_cells = []
        for cell in row.cells:
            row_cells.append(cell_text(cell))
        rows_data.append(row_cells)

    if not rows_data:
        return ""

    # Chuẩn hoá số cột (có thể merged cells làm lệch)
    max_cols = max(len(r) for r in rows_data)
    for r in rows_data:
        while len(r) < max_cols:
            r.append("")

    # Tính độ rộng tối đa cho mỗi cột
    col_widths = [0] * max_cols
    for row in rows_data:
        for ci, val in enumerate(row):
            col_widths[ci] = max(col_widths[ci], len(val), 4)

    def fmt_row(values: list) -> str:
        cells = [f" {v.ljust(col_widths[i])} " for i, v in enumerate(values)]
        return "|" + "|".join(cells) + "|"

    def separator_row() -> str:
        cells = [" " + "-" * col_widths[i] + " " for i in range(max_cols)]
        return "|" + "|".join(cells) + "|"

    lines = []
    for ri, row in enumerate(rows_data):
        lines.append(fmt_row(row))
        if ri == 0:                    # dòng phân cách sau header
            lines.append(separator_row())

    return "\n".join(lines)


# ── Insert paragraph after element ───────────────────────────────────────────

def insert_paragraph_after(ref_element, text: str, doc: Document):
    """
    Chèn 1 paragraph mới chứa `text` ngay sau `ref_element` trong body.
    Trả về element mới.
    """
    new_para = OxmlElement("w:p")
    new_r    = OxmlElement("w:r")
    new_t    = OxmlElement("w:t")
    new_t.text = text
    new_t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    new_r.append(new_t)
    new_para.append(new_r)
    ref_element.addnext(new_para)
    return new_para


# ── Process single file ───────────────────────────────────────────────────────

def process_docx(src_path: Path, dst_path: Path) -> None:
    """
    Đọc docx tại src_path, chuyển tất cả bảng thành text ASCII,
    lưu kết quả tại dst_path.
    """
    doc = Document(str(src_path))
    body = doc.element.body

    # Tìm tất cả phần tử <w:tbl> trực tiếp trong body
    # (bảng lồng nhau cũng được xử lý vì chúng nằm trong ô của bảng cha)
    tables_in_body = body.findall(qn("w:tbl"))

    if not tables_in_body:
        # Không có bảng, copy thẳng
        doc.save(str(dst_path))
        print(f"    (không có bảng) → {dst_path.name}")
        return

    converted = 0
    # Xử lý từ dưới lên để index không bị lệch khi xoá
    for tbl_elem in reversed(tables_in_body):
        # Lấy đối tượng Table tương ứng
        # python-docx wrap element → tìm trong doc.tables
        matching = [t for t in doc.tables if t._tbl is tbl_elem]
        if not matching:
            continue
        table = matching[0]

        ascii_text = table_to_text(table)

        # Chèn đoạn text vào vị trí của bảng
        insert_paragraph_after(tbl_elem, ascii_text, doc)

        # Xoá phần tử bảng khỏi XML
        tbl_elem.getparent().remove(tbl_elem)
        converted += 1

    doc.save(str(dst_path))
    print(f"    {converted} bảng chuyển đổi → {dst_path.name}")


# ── Main ─────────────────────────────────────────────────────────────────────

def ensure_local_dirs() -> None:
    for doc_type in DOCUMENT_TYPES:
        (LOCAL_PROCESSED_DIR / doc_type).mkdir(parents=True, exist_ok=True)


def main() -> None:
    print("=" * 60)
    print("LEVEL 1 — Xử lý bảng biểu: 000/ → 001/")
    print("=" * 60)

    ensure_local_dirs()

    total_skipped = 0
    total_processed = 0
    total_error = 0

    for doc_type in DOCUMENT_TYPES:
        src_dir = LOCAL_RAW_DIR       / doc_type
        dst_dir = LOCAL_PROCESSED_DIR / doc_type

        if not src_dir.exists():
            print(f"\n[WARN] Thư mục nguồn không tồn tại: {src_dir}")
            continue

        docx_files = sorted(src_dir.glob("*.docx"))
        print(f"\n[INFO] {doc_type}: {len(docx_files)} file trong 000/")

        for src_path in docx_files:
            dst_path = dst_dir / src_path.name

            if dst_path.exists():
                print(f"  [SKIP] {src_path.name} (đã có trong 001/)")
                total_skipped += 1
                continue

            print(f"  [PROC] {src_path.name}")
            try:
                process_docx(src_path, dst_path)
                total_processed += 1
            except Exception as e:
                print(f"  [ERROR] {src_path.name}: {e}")
                total_error += 1

    print("\n" + "=" * 60)
    print(f"Tổng kết:")
    print(f"  Đã có (bỏ qua) : {total_skipped} file")
    print(f"  Xử lý thành công: {total_processed} file")
    print(f"  Lỗi            : {total_error} file")
    print("=" * 60)


if __name__ == "__main__":
    main()