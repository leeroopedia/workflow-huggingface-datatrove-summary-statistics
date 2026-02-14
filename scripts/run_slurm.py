#!/usr/bin/env python3
"""
Run the summary statistics pipeline on a Slurm cluster.

This script demonstrates how to use the SlurmPipelineExecutor to run
the compute and merge stages as dependent Slurm jobs. The merge stage
automatically waits for the compute stage to complete.

Usage:
    python scripts/run_slurm.py /path/to/data 0.5 --tasks 500
    python scripts/run_slurm.py s3://bucket/dataset 0.1 --partition gpu
    python scripts/run_slurm.py --help

Note:
    This script requires a Slurm cluster environment with sbatch available.
"""

import argparse
import dataclasses
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datatrove.executor.slurm import SlurmPipelineExecutor
from datatrove.pipeline.filters.sampler_filter import SamplerFilter
from datatrove.pipeline.readers.jsonl import JsonlReader
from datatrove.pipeline.stats import DocStats, LineStats, StatsMerger, TopKConfig, WordStats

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
        "data_folder",
        type=str,
        help="Path to input JSONL data (local or S3)",
    )
    parser.add_argument(
        "sample_rate",
        type=float,
        help="Fraction of documents to sample (0.0-1.0)",
    )
    parser.add_argument(
        "--output-folder",
        type=str,
        default=None,
        help="Output folder for stats (default: s3://data/<experiment>)",
    )
    parser.add_argument(
        "--tasks",
        type=int,
        default=500,
        help="Number of parallel Slurm tasks (default: 500)",
    )
    parser.add_argument(
        "--partition",
        type=str,
        default="hopper-cpu",
        help="Slurm partition (default: hopper-cpu)",
    )
    parser.add_argument(
        "--time",
        type=str,
        default="24:00:00",
        help="Slurm time limit (default: 24:00:00)",
    )
    parser.add_argument(
        "--text-key",
        type=str,
        default="text",
        help="JSON key containing document text (default: text)",
    )
    parser.add_argument(
        "--glob-pattern",
        type=str,
        default=None,
        help="Glob pattern for file matching",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10000,
        help="Top-K groups to track during compute (default: 10000)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    experiment_name = args.data_folder.rstrip("/").replace("/", "_")
    logs_dir = f"/logs/{experiment_name}"
    output_folder = args.output_folder or f"s3://data/{experiment_name}"

    logger.info("Experiment: %s", experiment_name)
    logger.info("Data source: %s", args.data_folder)
    logger.info("Output: %s", output_folder)
    logger.info("Tasks: %d", args.tasks)

    top_k_config = TopKConfig(top_k_groups=["fqdn", "suffix"], top_k=args.top_k)

    # Stage 1: Compute statistics
    compute = SlurmPipelineExecutor(
        pipeline=[
            JsonlReader(
                args.data_folder,
                doc_progress=True,
                limit=-1,
                glob_pattern=args.glob_pattern,
                text_key=args.text_key,
            ),
            SamplerFilter(rate=args.sample_rate),
            WordStats(output_folder=output_folder, top_k_config=top_k_config),
            LineStats(output_folder=output_folder, top_k_config=top_k_config),
            DocStats(output_folder=output_folder, top_k_config=top_k_config),
        ],
        tasks=args.tasks,
        job_name=f"summary-stats-{experiment_name}",
        time=args.time,
        partition=args.partition,
        logging_dir=f"{logs_dir}-compute",
        qos="normal",
        mem_per_cpu_gb=2,
        cpus_per_task=1,
    )

    # Stage 2: Merge statistics (depends on compute)
    merger = SlurmPipelineExecutor(
        pipeline=[
            StatsMerger(
                input_folder=output_folder,
                output_folder=output_folder,
                remove_input=False,
                top_k_config=dataclasses.replace(top_k_config, top_k=int(args.top_k * 0.8)),
            ),
        ],
        tasks=args.tasks,
        job_name=f"merging-stats-{experiment_name}",
        time=args.time,
        partition=args.partition,
        logging_dir=f"{logs_dir}-merge",
        qos="normal",
        mem_per_cpu_gb=2,
        cpus_per_task=1,
        depends=compute,
    )

    # Submit both jobs (merge waits for compute automatically)
    merger.run()
    logger.info("Slurm jobs submitted. Merge stage depends on compute stage.")


if __name__ == "__main__":
    main()
