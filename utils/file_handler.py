"""
PyMuPDF (fitz) bindings + disk I/O helpers (Markdown / JSON / image saving).

Koi bhi raw file system ya PDF-binding operation yahin se hona chahiye, taaki
core/docling_engine.py sirf parsing logic pe focus kare.
"""
import json

import fitz  # PyMuPDF


def get_total_pages(pdf_path):
    """PDF mein total pages ki count return karta hai."""
    doc = fitz.open(pdf_path)
    total = len(doc)
    doc.close()
    return total


def get_raw_text_length(pdf_path, start, end):
    """
    PyMuPDF se ek page-range (1-indexed, inclusive) ka raw text length nikalta hai.
    Yeh Docling ke extracted text ke against baseline check ke liye use hota hai
    (text-drop ratio scoring).
    """
    doc = fitz.open(pdf_path)
    raw_text_len = 0
    for p_idx in range(start - 1, min(end, len(doc))):
        raw_text_len += len(doc[p_idx].get_text().strip())
    doc.close()
    return raw_text_len


def save_markdown(path, markdown_parts):
    """Sorted markdown batches ko ek single .md file mein joint karke likhta hai."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(markdown_parts))


def save_json(path, data):
    """Kisi bhi serializable data structure ko pretty-printed JSON ke roop mein save karta hai."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def save_images(images_dir, images_bytes_list, start_index=1):
    """
    Saari extracted pictures (raw PNG bytes) ko disk par save karta hai.
    Return: next available index (agar future mein continuation chahiye ho).
    """
    idx = start_index
    for img_bytes in images_bytes_list:
        filename = f"picture_{idx}.png"
        with open(images_dir / filename, "wb") as img_file:
            img_file.write(img_bytes)
        idx += 1
    return idx
