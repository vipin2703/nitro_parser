"""
Central configuration for Nitro Parser.

Saare batch sizes, GPU pipeline toggles, aur validation thresholds yahin se
control hote hain — kahin bhi hardcoded magic numbers nahi hone chahiye.
"""

# ---------------------------------------------------------------------------
# Parallelism / Batching (GPU worker pool)
# ---------------------------------------------------------------------------
MAX_WORKERS = 2                 # Parallel worker processes. GPU VRAM ke hisab se tune karo
                                 # (2 workers tested stable on a 6GB VRAM laptop GPU).
PAGE_CHUNK_SIZE = 15             # Har worker ek call mein kitne PDF pages process karega.
DOCLING_PAGE_BATCH_SIZE = 4      # Docling ka internal per-page batch size
                                  # (docling.datamodel.settings.settings.perf.page_batch_size).

# ---------------------------------------------------------------------------
# Docling Pipeline Options
# ---------------------------------------------------------------------------
DO_OCR = False                   # PDF mein already text layer hai, OCR ki zarurat nahi.
GENERATE_PAGE_IMAGES = False
GENERATE_TABLE_IMAGES = False
GENERATE_PICTURE_IMAGES = True   # Diagrams/figures ko extract karne ke liye True.

# ---------------------------------------------------------------------------
# Validation / Scoring Thresholds
# ---------------------------------------------------------------------------
TEXT_DROP_ALERT_THRESHOLD = 0.15     # 15% se zyada text missing -> batch ko ALERT mark karo.
LAYOUT_SCORE_ALERT_THRESHOLD = 0.75  # Layout confidence isse kam ho to ALERT.
HEADING_MISCLASSIFY_LENGTH = 60      # Itne se chhote text ko heading-shift ka suspect treat karo.
HEADING_MISCLASSIFY_SCORE = 0.85     # Isse kam confidence score par flag karo.

# ---------------------------------------------------------------------------
# Output filenames / paths
# ---------------------------------------------------------------------------
MARKDOWN_FILENAME_SUFFIX = ".md"
TREE_JSON_FILENAME = "document_tree_nested.json"
VALIDATION_REPORT_FILENAME = "pipeline_validation_report.json"
IMAGES_SUBDIR = "extracted_images"
