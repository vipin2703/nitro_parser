"""
Scoring engine: text-drop ratio calculation, heading-misclassification
detection, aur per-batch validation report banane/print karne ka logic.
"""
from config import settings


def is_heading_misclassified(text, score):
    """
    Chhota text + low confidence score = possible case jahan Docling ne
    ek heading ko paragraph bana diya ho (heading -> paragraph shift).
    """
    return bool(text) and len(text) < settings.HEADING_MISCLASSIFY_LENGTH and score < settings.HEADING_MISCLASSIFY_SCORE


def compute_text_drop_ratio(raw_text_len, docling_text_len):
    """PyMuPDF baseline ke against Docling ne kitna text 'drop' kiya, woh ratio (0-1)."""
    if raw_text_len <= 0:
        return 0.0
    return max(0.0, (raw_text_len - docling_text_len) / raw_text_len)


def build_validation_report(batch_idx, start, end, raw_text_len, docling_text_len,
                             docling_scores, potential_heading_errors):
    """Ek batch ke saare scoring signals ko ek single validation report dict mein assemble karta hai."""
    text_drop_ratio = compute_text_drop_ratio(raw_text_len, docling_text_len)

    status = "ALERT" if (
        text_drop_ratio > settings.TEXT_DROP_ALERT_THRESHOLD
        or docling_scores["layout_score"] < settings.LAYOUT_SCORE_ALERT_THRESHOLD
        or docling_scores["low_grade"] == "POOR"
    ) else "OK"

    return {
        "batch_idx": batch_idx,
        "pages_processed": (end - start) + 1,
        "layout_confidence_score": docling_scores["layout_score"],
        "table_confidence_score": docling_scores["table_score"],
        "lowest_page_grade": docling_scores["low_grade"],
        "text_missing_percentage": round(text_drop_ratio * 100, 2),
        "potential_heading_errors": potential_heading_errors,
        "status": status,
    }


def print_validation_report(report, start, end, structural_items_count, images_count):
    """Live terminal scoring monitor — har batch ke baad real-time audit print karta hai."""
    print(f"\n==================================================")
    print(f"📊 [BATCH {report['batch_idx']} SCORES AUDIT REPORT] - Pages {start} to {end}")
    print(f"==================================================")
    print(f"📂 Total Extracted Structural Elements : {structural_items_count}")
    print(f"🖼️ Images/Pictures Harvested            : {images_count}")
    print(f"📐 Heron Layout Confidence Score        : {report['layout_confidence_score']:.4f}")
    print(f"🪟 Table Transformer Structure Score    : {report['table_confidence_score']:.4f}")
    print(f"📉 Docling Lowest Page Grade Detected   : {report['lowest_page_grade']}")
    print(f"🚫 PyMuPDF Text Missing Drop Ratio      : {report['text_missing_percentage']}%")

    heading_errors = report["potential_heading_errors"]
    if heading_errors:
        print(f"\n⚠️ [WARNING] Detected {len(heading_errors)} suspect text elements "
              f"(Potential Heading -> Paragraph Shifts):")
        for idx, suspect in enumerate(heading_errors, 1):
            clean_text = suspect["text"][:50].replace("\n", " ")
            if len(suspect["text"]) > 50:
                clean_text += "..."
            print(f"   [{idx}] Page {suspect['page_no']} | Score: {suspect['score']:.4f} | Text: \"{clean_text}\"")
    else:
        print("✨ Heading Classifications: 100% Stable (No low-score ambiguous short text found).")

    if report["status"] == "ALERT":
        print("🚨 [STATUS ALERT]: High data drop or unstable layout detected in this batch!")
    else:
        print("✅ [STATUS OK]: Batch structural sanity verified successfully.")
    print(f"==================================================\n")
