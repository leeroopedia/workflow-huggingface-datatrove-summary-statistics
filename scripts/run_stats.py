#!/usr/bin/env python3
"""
Compute summary statistics on a text dataset.

This script runs the compute stage of the summary statistics pipeline:
it reads JSONL documents, optionally samples a subset, and computes
word-level, line-level, and document-level statistics. Per-shard results
are written as JSON files to the output folder.

Usage:
    python scripts/run_stats.py --config config/default.yaml
    python scripts/run_stats.py --data-folder data/input --output-folder stats_output
    python scripts/run_stats.py --data-folder s3://bucket/data --sample-rate 0.1
    python scripts/run_stats.py --help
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
        "--glob-pattern",
        type=str,
        default=None,
        help="Override: glob pattern for file matching",
    )
    parser.add_argument(
        "--tasks",
        type=int,
        default=None,
        help="Override: number of parallel tasks",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Override: max number of documents to read (-1 for unlimited)",
    )
    return parser.parse_args()


def apply_overrides(config: PipelineConfig, args: argparse.Namespace) -> PipelineConfig:
    """Apply command-line overrides to a loaded configuration."""
    if args.data_folder is not None:
        config.input.data_folder = args.data_folder
    if args.output_folder is not None:
        config.output.folder = args.output_folder
    if args.sample_rate is not None:
        config.sampling.rate = args.sample_rate
    if args.text_key is not None:
        config.input.text_key = args.text_key
    if args.glob_pattern is not None:
        config.input.glob_pattern = args.glob_pattern
    if args.tasks is not None:
        config.execution.tasks = args.tasks
    if args.limit is not None:
        config.input.limit = args.limit
    return config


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

    config = apply_overrides(config, args)

    logger.info("Starting summary statistics compute stage")
    logger.info("Input: %s", config.input.data_folder)
    logger.info("Output: %s", config.output.folder)
    if config.sampling.rate is not None:
        logger.info("Sample rate: %.2f", config.sampling.rate)

    # Build pipeline steps
    top_k_config = build_top_k_config(config)
    pipeline: list[PipelineStep] = [build_reader(config)]

    sampler = build_sampler(config)
    if sampler is not None:
        pipeline.append(sampler)

    pipeline.extend(build_stat_blocks(config, config.output.folder, top_k_config))

    # Execute
    executor = LocalPipelineExecutor(
        pipeline=pipeline,
        tasks=config.execution.tasks,
        logging_dir=config.execution.logging_dir,
    )

    executor.run()
    logger.info("Compute stage completed successfully")


if __name__ == "__main__":
    main()
