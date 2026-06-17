"""
Main Orchestrator: PDF ko page-batches mein todta hai, ProcessPoolExecutor ke
zariye GPU workers par parallel parse karwata hai, aur final outputs
(markdown, nested JSON tree, validation report, images) disk pe likhta hai.
"""
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from config import settings
from core import docling_engine, tree_builder
from utils import file_handler


def _build_batches(total_pages, chunk_size):
    """Total pages ko fixed-size (1-indexed, inclusive) page-range batches mein todta hai."""
    batches = []
    for start in range(1, total_pages + 1, chunk_size):
        end = min(start + chunk_size - 1, total_pages)
        batches.append((start, end))
    return batches


def run_pipeline(pdf_path, output_dir):
    """
    Pura pipeline run karta hai: chunking -> parallel GPU parsing -> tree build
    -> disk output. `pdf_path` aur `output_dir` caller (run.py / CLI) se aate hain.
    """
    pdf_path = Path(pdf_path)
    output_base_dir = Path(output_dir)

    master_folder = output_base_dir / pdf_path.stem
    master_folder.mkdir(parents=True, exist_ok=True)
    images_output_dir = master_folder / settings.IMAGES_SUBDIR
    images_output_dir.mkdir(parents=True, exist_ok=True)

    md_output_path = master_folder / f"{pdf_path.stem}{settings.MARKDOWN_FILENAME_SUFFIX}"
    json_tree_path = master_folder / settings.TREE_JSON_FILENAME
    validation_log_path = master_folder / settings.VALIDATION_REPORT_FILENAME

    print("--- ⚡ NITRO PARSER: GPU-Accelerated Tree Engine + Validation Scoring ---")
    start_time = time.time()

    total_pages = file_handler.get_total_pages(pdf_path)
    print(f"ℹ️ Total Pages to Process: {total_pages}")

    batches = _build_batches(total_pages, settings.PAGE_CHUNK_SIZE)

    results_map = {}
    all_images_payload = []
    flat_master_list = []
    master_validation_reports = []

    with ProcessPoolExecutor(
        max_workers=settings.MAX_WORKERS, initializer=docling_engine.init_worker_engine
    ) as executor:
        futures = {
            executor.submit(docling_engine.worker_task, pdf_path, start, end, idx): idx
            for idx, (start, end) in enumerate(batches, 1)
        }

        for future in as_completed(futures):
            batch_idx, md_text, images_list, tree_items, validation_report = future.result()
            results_map[batch_idx] = (md_text, tree_items)
            all_images_payload.extend(images_list)
            master_validation_reports.append(validation_report)
            print(f"📥 Captured Batch {batch_idx} data stream.")

    sorted_markdown_parts = []
    for i in sorted(results_map.keys()):
        md_part, tree_part = results_map[i]
        sorted_markdown_parts.append(md_part)
        flat_master_list.extend(tree_part)

    print("\n🌲 Flat nodes ko secure nested parent-child layout mein compile kiya ja raha hai...")
    nested_tree_structure = tree_builder.build_nested_tree(flat_master_list)

    file_handler.save_markdown(md_output_path, sorted_markdown_parts)
    file_handler.save_json(json_tree_path, nested_tree_structure)
    file_handler.save_json(validation_log_path, master_validation_reports)
    file_handler.save_images(images_output_dir, all_images_payload)

    end_time = time.time()
    print("\n🔥 [NITRO TREE PROCESSING COMPLETE]")
    print(f"⏱️ TOTAL TIME: {end_time - start_time:.2f} Seconds! 🏎️💨")
    print(f"🌳 Exact Nested Tree Path: {json_tree_path}")
    print(f"📋 Scores Audit Report saved at: {validation_log_path}")

    return {
        "markdown_path": md_output_path,
        "tree_path": json_tree_path,
        "validation_report_path": validation_log_path,
        "images_dir": images_output_dir,
    }
