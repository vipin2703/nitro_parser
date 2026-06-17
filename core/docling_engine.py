"""
Docling engine: GPU par model weights (Heron Layout Parser + TableFormer) load
karta hai aur ek page-range batch ko raw parse karta hai.

Yeh module ProcessPoolExecutor ke worker processes ke andar chalta hai —
har worker apna khud ka GPU-resident converter instance load karta hai
(init_worker_engine), aur usi instance ko har batch ke liye reuse karta hai.
"""
import io

import torch
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.datamodel.settings import settings as docling_settings
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import PictureItem, SectionHeaderItem, TableItem, TextItem

from config import settings
from utils import file_handler, metrics

# Docling ka internal per-page batch size yahin se set hota hai (GPU memory ke hisab se).
docling_settings.perf.page_batch_size = settings.DOCLING_PAGE_BATCH_SIZE

# Har worker process ka apna khud ka converter instance (global, per-process, GPU-resident).
_global_converter = None


def init_worker_engine():
    """
    ProcessPoolExecutor initializer — model weights ko GPU memory mein
    SIRF EK BAAR load karta hai per worker process, har batch pe nahi
    (warna re-load se GPU time waste hota).
    """
    global _global_converter

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = settings.DO_OCR
    pipeline_options.generate_page_images = settings.GENERATE_PAGE_IMAGES
    pipeline_options.generate_table_images = settings.GENERATE_TABLE_IMAGES
    pipeline_options.generate_picture_images = settings.GENERATE_PICTURE_IMAGES

    _global_converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)}
    )
    print("🤖 [WORKER INITIALIZATION] Heron Model weights loaded successfully once (GPU).")


def _extract_prov(element):
    """element.prov se page number + confidence score nikalta hai (list/non-list safe)."""
    page_num = None
    element_score = 1.0

    if hasattr(element, "prov") and element.prov and isinstance(element.prov, list) and len(element.prov) > 0:
        page_num = element.prov[0].page_no
        element_score = getattr(element.prov[0], "score", 1.0)
    elif hasattr(element, "prov") and element.prov:
        page_num = getattr(element.prov, "page_no", None)
        element_score = getattr(element.prov, "score", 1.0)

    return page_num, element_score


def worker_task(pdf_path, start, end, batch_idx):
    """
    Ek page-range (batch) ko Docling se GPU par convert karta hai, structural
    tree items + images extract karta hai, aur PyMuPDF baseline ke against
    scoring/validation report banata hai.

    Yeh function ProcessPoolExecutor.submit() ke zariye worker process mein chalta hai.
    """
    global _global_converter

    try:
        print(f"🚀 Worker running Batch {batch_idx}: Pages {start} se {end}...")
        conversion_result = _global_converter.convert(pdf_path, page_range=(start, end))
        document = conversion_result.document

        batch_md_text = document.export_to_markdown()

        structural_items = []
        images_bytes_list = []
        docling_text_len = 0
        potential_misclassified_headings = []

        raw_text_len = file_handler.get_raw_text_length(pdf_path, start, end)

        for element, level in document.iterate_items():
            page_num, element_score = _extract_prov(element)

            item_data = {
                "level": level,
                "page_no": page_num,
                "confidence_score": element_score,
            }

            if isinstance(element, SectionHeaderItem):
                item_data["type"] = "Heading"
                item_data["text"] = element.text
                docling_text_len += len(element.text) if element.text else 0
                structural_items.append(item_data)

            elif isinstance(element, TextItem):
                item_data["type"] = "Paragraph"
                item_data["text"] = element.text
                docling_text_len += len(element.text) if element.text else 0

                if metrics.is_heading_misclassified(element.text, element_score):
                    potential_misclassified_headings.append({
                        "page_no": page_num,
                        "text": element.text,
                        "score": element_score,
                    })
                structural_items.append(item_data)

            elif isinstance(element, TableItem):
                item_data["type"] = "Table"
                item_data["text"] = "[Table Structure Data]"
                structural_items.append(item_data)

            elif isinstance(element, PictureItem):
                item_data["type"] = "Picture"
                item_data["text"] = "[Diagram/Image Element]"
                structural_items.append(item_data)

                image_obj = element.get_image(document)
                if image_obj:
                    img_byte_arr = io.BytesIO()
                    image_obj.save(img_byte_arr, format="PNG")
                    images_bytes_list.append(img_byte_arr.getvalue())
                    img_byte_arr.close()

        doc_confidence = getattr(conversion_result, "confidence", None)
        docling_scores = {
            "layout_score": getattr(doc_confidence, "layout_score", 1.0),
            "table_score": getattr(doc_confidence, "table_score", 1.0),
            "low_grade": str(getattr(doc_confidence, "low_grade", "GOOD")),
        }

        validation_report = metrics.build_validation_report(
            batch_idx, start, end, raw_text_len, docling_text_len,
            docling_scores, potential_misclassified_headings,
        )

        print(f"✅ Worker Finished -> Batch {batch_idx} | Status: {validation_report['status']}")
        metrics.print_validation_report(
            validation_report, start, end, len(structural_items), len(images_bytes_list)
        )

        return batch_idx, batch_md_text, images_bytes_list, structural_items, validation_report

    except Exception as e:
        print(f"❌ Worker Error in Batch {batch_idx}: {e}")
        err_report = {"batch_idx": batch_idx, "status": "FAILED", "error": str(e), "potential_heading_errors": []}
        return batch_idx, f"\n\n<!-- Error in Batch {batch_idx} -->\n\n", [], [], err_report

    finally:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
