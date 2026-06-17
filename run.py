"""
Entry point: CLI se PDF path + output directory leta hai aur pipeline run karta hai.

Usage:
    python run.py --pdf path/to/file.pdf --output path/to/output_dir
"""
import argparse

from pipeline import run_pipeline


def parse_args():
    parser = argparse.ArgumentParser(
        description="Nitro Parser - GPU-accelerated Docling PDF parsing pipeline "
                     "with scoring & confidence validation"
    )
    parser.add_argument("--pdf", required=True, help="Path to the input PDF file")
    parser.add_argument("--output", default="./output", help="Output directory (default: ./output)")
    return parser.parse_args()


def main():
    args = parse_args()
    run_pipeline(args.pdf, args.output)


# Windows par multiprocessing (spawn) ke liye __main__ guard zaroori hai.
if __name__ == "__main__":
    main()
