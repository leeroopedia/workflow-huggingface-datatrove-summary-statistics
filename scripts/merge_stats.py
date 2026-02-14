#!/usr/bin/env python3
"""
Merge per-shard statistics into consolidated metric files.

This script runs the merge stage of the summary statistics pipeline:
it reads per-shard JSON stat files written by the compute stage and
consolidates them into single metric.json files per stat per grouping.

Usage:
    python scripts/merge_stats.py --config config/default.yaml
    python scripts/merge_stats.py --output-folder stats_output
    python scripts/merge_stats.py --output-folder stats_output --merge-top-k 5000
    python scripts/merge_stats.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datatrove.executor import LocalPipelineExecutor

from src.utils.config import PipelineConfig, load_config
from src.utils.pipeline_builder import build_merger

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
        "--output-folder",
        type=str,
        default=None,
        help="Override: folder containing per-shard stats (same as compute output)",
    )
    parser.add_argument(
        "--merge-top-k",
        type=int,
        default=None,
        help="Override: top-k limit for merged output",
    )
    parser.add_argument(
        "--remove-input",
        action="store_true",
        default=None,
        help="Delete per-shard input files after merging",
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
    if args.output_folder is not None:
        config.output.folder = args.output_folder
    if args.merge_top_k is not None:
        config.merge.top_k = args.merge_top_k
    if args.remove_input is not None:
        config.merge.remove_input = args.remove_input
    if args.tasks is not None:
        config.execution.tasks = args.tasks

    logger.info("Starting summary statistics merge stage")
    logger.info("Stats folder: %s", config.output.folder)
    logger.info("Merge top-k: %d", config.merge.top_k)

    merger = build_merger(config, config.output.folder)

    executor = LocalPipelineExecutor(
        pipeline=[merger],
        tasks=config.execution.tasks,
        logging_dir=config.execution.logging_dir,
    )

    executor.run()
    logger.info("Merge stage completed successfully")


if __name__ == "__main__":
    main()
