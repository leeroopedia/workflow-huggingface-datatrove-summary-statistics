#!/usr/bin/env python3
"""
Run the complete summary statistics pipeline (compute + merge).

This script executes both stages sequentially: first computing per-shard
statistics from the input dataset, then merging them into consolidated
metric files.

Usage:
    python scripts/run_pipeline.py --config config/default.yaml
    python scripts/run_pipeline.py --data-folder data/input --output-folder stats_output
    python scripts/run_pipeline.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datatrove.executor import LocalPipelineExecutor
from datatrove.pipeline.base import PipelineStep

from src.utils.config import PipelineConfig, load_config
from src.utils.pipeline_builder import (
    build_merger,
    build_reader,
    build_sampler,
    build_stat_blocks,
    build_top_k_config,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to YAML configuration file (default: config/default.yaml)",
    )
    parser.add_argument(
        "--data-folder",
        type=str,
        default=None,
        help="Override: path to input JSONL data folder",
    )
    parser.add_argument(
        "--output-folder",
        type=str,
        default=None,
        help="Override: path for output statistics",
    )
    parser.add_argument(
        "--sample-rate",
        type=float,
        default=None,
        help="Override: fraction of documents to sample (0.0-1.0)",
    )
    parser.add_argument(
        "--text-key",
        type=str,
        default=None,
        help="Override: JSON key containing document text",
    )
    parser.add_argument(
        "--tasks",
        type=int,
        default=None,
        help="Override: number of parallel tasks",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Load config
    if args.config:
        config = load_config(args.config)
    else:
        config_path = Path(__file__).resolve().parent.parent / "config" / "default.yaml"
        if config_path.exists():
            config = load_config(str(config_path))
        else:
            config = PipelineConfig()

    # Apply overrides
    if args.data_folder is not None:
        config.input.data_folder = args.data_folder
    if args.output_folder is not None:
        config.output.folder = args.output_folder
    if args.sample_rate is not None:
        config.sampling.rate = args.sample_rate
    if args.text_key is not None:
        config.input.text_key = args.text_key
    if args.tasks is not None:
        config.execution.tasks = args.tasks

    output_folder = config.output.folder

    # ── Stage 1: Compute Statistics ──
    logger.info("=" * 60)
    logger.info("Stage 1: Computing summary statistics")
    logger.info("Input: %s", config.input.data_folder)
    logger.info("Output: %s", output_folder)
    logger.info("=" * 60)

    top_k_config = build_top_k_config(config)
    compute_pipeline: list[PipelineStep] = [build_reader(config)]

    sampler = build_sampler(config)
    if sampler is not None:
        compute_pipeline.append(sampler)

    compute_pipeline.extend(build_stat_blocks(config, output_folder, top_k_config))

    compute_executor = LocalPipelineExecutor(
        pipeline=compute_pipeline,
        tasks=config.execution.tasks,
        logging_dir=f"{config.execution.logging_dir}/compute",
    )
    compute_executor.run()
    logger.info("Compute stage completed")

    # ── Stage 2: Merge Statistics ──
    logger.info("=" * 60)
    logger.info("Stage 2: Merging per-shard statistics")
    logger.info("=" * 60)

    merger = build_merger(config, output_folder)

    merge_executor = LocalPipelineExecutor(
        pipeline=[merger],
        tasks=config.execution.tasks,
        logging_dir=f"{config.execution.logging_dir}/merge",
    )
    merge_executor.run()

    logger.info("=" * 60)
    logger.info("Pipeline completed successfully")
    logger.info("Merged statistics written to: %s", output_folder)
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
