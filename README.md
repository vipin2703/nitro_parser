# Nitro Parser

GPU-accelerated, multi-process PDF parsing pipeline built on top of [Docling](https://github.com/DS4SD/docling). It converts PDFs into clean Markdown, a fully nested JSON document tree (heading → children hierarchy), and extracts embedded images — while running a parallel scoring/validation engine that flags batches where layout detection, table structure recognition, or text extraction look unreliable.

## Why this exists

Standard PDF-to-Markdown pipelines silently drop text, misclassify headings as paragraphs, or mangle table structures, and you usually find out only after the broken output has already reached your RAG/LLM pipeline. Nitro Parser adds a confidence/validation layer on top of Docling's own layout and table models, cross-checked against a PyMuPDF raw-text baseline, so a bad batch gets flagged immediately instead of silently corrupting downstream data.

## ⚡ Requires a GPU

This pipeline is built to run on an **NVIDIA GPU** and is **not intended to run on CPU**. Docling's layout model and TableFormer (table-structure recognition) are loaded once per worker process directly onto CUDA, and `torch.cuda.empty_cache()` is called after every batch to keep VRAM usage in check across parallel workers. Developed and tested on an RTX 4050 (6GB VRAM) with CUDA 12.8.

It will technically still run on CPU (Docling falls back automatically), but it will be drastically slower, and the worker-pool sizing in `config/settings.py` is tuned around GPU VRAM limits, not CPU core counts.

## Requires Python 3.14.5

This project strictly targets **Python 3.14.5**, specifically the **free-threaded (no-GIL) build**. One nuance worth knowing: the heavy parsing parallelism here already runs across separate OS processes via `ProcessPoolExecutor`, so each worker already has its own interpreter regardless of GIL status — but the no-GIL build keeps the project on CPython's forward-looking runtime and leaves room for thread-based extensions (concurrent I/O, post-processing) later without reintroducing GIL contention.

## Architecture

```
nitro_parser/
│
├── config/
│   ├── __init__.py
│   └── settings.py          # Batch size, pipeline toggles, validation thresholds
│
├── core/
│   ├── __init__.py
│   ├── docling_engine.py    # GPU model init + per-batch raw parsing (worker task)
│   └── tree_builder.py      # Stack-based flat -> nested document tree builder
│
├── utils/
│   ├── __init__.py
│   ├── metrics.py           # Text-drop ratio, heading-misclassification scoring
│   └── file_handler.py      # PyMuPDF bindings + Markdown/JSON/image I/O
│
├── pipeline.py               # Orchestrator: chunking + ProcessPoolExecutor coordination
├── run.py                    # CLI entry point
├── requirements.txt
└── README.md
```

## How it works

1. **Chunking** — `pipeline.py` reads the total page count via PyMuPDF and splits the PDF into fixed-size page ranges (default 15 pages/batch, configurable).
2. **Parallel GPU workers** — Each batch is submitted to a `ProcessPoolExecutor`. Every worker process loads the Docling model weights onto the GPU exactly once (`init_worker_engine`), then reuses that same instance for every batch it's assigned.
3. **Structural extraction** — `docling_engine.worker_task` walks Docling's document tree (`iterate_items`), classifying every element as Heading / Paragraph / Table / Picture, capturing per-element page numbers and confidence scores, and pulling out embedded images as PNG bytes.
4. **Scoring & validation** — For every batch, `utils/metrics.py` compares Docling's extracted text length against a PyMuPDF raw-text baseline (text-drop ratio), reads Docling's own layout/table confidence scores, and flags short, low-confidence text elements as potential heading→paragraph misclassifications. A batch is marked `ALERT` if text drop exceeds 15%, layout confidence drops below 0.75, or Docling grades the page "POOR" — all configurable in `config/settings.py`.
5. **Tree assembly** — `core/tree_builder.py` merges every batch's flat element list (in original page order) into one nested JSON tree using a stack-based parent/child algorithm keyed on heading level.
6. **Output** — Markdown, nested tree JSON, validation report JSON, and all extracted images get written to disk.

## Installation

```bash
git clone <your-repo-url>
cd nitro_parser

# Make sure you're on Python 3.14.5 (free-threaded build)
python --version

pip install -r requirements.txt
```

PyTorch needs the CUDA 12.8 wheel index specifically (these wheels aren't on default PyPI):

```bash
pip install torch==2.11.0+cu128 torchvision==0.26.0+cu128 --extra-index-url https://download.pytorch.org/whl/cu128
```

## Usage

```bash
python run.py --pdf "/path/to/document.pdf" --output "./output"
```

| Flag | Required | Default | Description |
|---|---|---|---|
| `--pdf` | Yes | — | Path to the input PDF |
| `--output` | No | `./output` | Base output directory |

## Output

```
output/<pdf_name>/
├── <pdf_name>.md                     # Full document as Markdown
├── document_tree_nested.json         # Nested heading -> children structure
├── pipeline_validation_report.json   # Per-batch confidence/scoring report
└── extracted_images/
    ├── picture_1.png
    ├── picture_2.png
    └── ...
```

## Configuration

All tunables live in `config/settings.py`:

- `MAX_WORKERS` / `PAGE_CHUNK_SIZE` — parallelism and batch size; tune down for lower-VRAM GPUs.
- `DOCLING_PAGE_BATCH_SIZE` — Docling's own internal per-page batching.
- `DO_OCR`, `GENERATE_PICTURE_IMAGES`, etc. — Docling pipeline options.
- `TEXT_DROP_ALERT_THRESHOLD`, `LAYOUT_SCORE_ALERT_THRESHOLD`, `HEADING_MISCLASSIFY_*` — validation thresholds.

## License

Not specified — add a `LICENSE` file of your choice before publishing (MIT is a common pick for a project like this).
