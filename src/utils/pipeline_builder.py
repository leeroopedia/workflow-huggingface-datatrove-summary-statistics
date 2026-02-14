"""
Pipeline builder that constructs datatrove pipeline steps from configuration.

Translates the YAML-based PipelineConfig into concrete datatrove pipeline
components (readers, filters, stat blocks, and merger).
"""

import logging
from typing import Optional

from datatrove.pipeline.filters.sampler_filter import SamplerFilter
from datatrove.pipeline.readers.jsonl import JsonlReader
from datatrove.pipeline.stats import DocStats, LineStats, StatsMerger, TopKConfig, WordStats
from datatrove.pipeline.stats.paragraph_stats import ParagraphStats
from datatrove.pipeline.stats.sentence_stats import SentenceStats

from src.utils.config import PipelineConfig

logger = logging.getLogger(__name__)


def build_top_k_config(config: PipelineConfig) -> TopKConfig:
    """Build a TopKConfig from pipeline settings.

    Args:
        config: The pipeline configuration.

    Returns:
        A TopKConfig instance for use in stat blocks.
    """
    return TopKConfig(
        top_k_groups=config.top_k.top_k_groups,
        top_k=config.top_k.top_k,
    )


def build_reader(config: PipelineConfig) -> JsonlReader:
    """Build a JsonlReader from pipeline settings.

    Args:
        config: The pipeline configuration.

    Returns:
        A configured JsonlReader instance.
    """
    return JsonlReader(
        data_folder=config.input.data_folder,
        doc_progress=True,
        limit=config.input.limit,
        glob_pattern=config.input.glob_pattern,
        text_key=config.input.text_key,
    )


def build_sampler(config: PipelineConfig) -> Optional[SamplerFilter]:
    """Build an optional SamplerFilter from pipeline settings.

    Args:
        config: The pipeline configuration.

    Returns:
        A SamplerFilter instance if sampling is configured, None otherwise.
    """
    if config.sampling.rate is not None and config.sampling.rate < 1.0:
        return SamplerFilter(
            rate=config.sampling.rate,
            seed=config.sampling.seed,
        )
    return None


def build_stat_blocks(config: PipelineConfig, output_folder: str, top_k_config: TopKConfig) -> list:
    """Build the list of statistics pipeline blocks based on configuration.

    Args:
        config: The pipeline configuration.
        output_folder: Where to write per-shard stats files.
        top_k_config: Top-K configuration for stat blocks.

    Returns:
        A list of stat block instances to include in the pipeline.
    """
    blocks = []

    if config.stats.word_stats.enabled:
        logger.info("Adding WordStats block")
        blocks.append(
            WordStats(
                output_folder=output_folder,
                top_k_config=top_k_config,
                language=config.stats.word_stats.language,
                short_word_max_chars_threshold=config.stats.word_stats.short_word_max_chars,
                long_word_max_chars_threshold=config.stats.word_stats.long_word_max_chars,
            )
        )

    if config.stats.line_stats.enabled:
        logger.info("Adding LineStats block")
        blocks.append(
            LineStats(
                output_folder=output_folder,
                top_k_config=top_k_config,
                max_k_chars_per_line_tresholds=config.stats.line_stats.short_line_max_chars,
                min_k_chars_per_line_thresholds=config.stats.line_stats.long_line_min_chars,
            )
        )

    if config.stats.doc_stats.enabled:
        logger.info("Adding DocStats block")
        blocks.append(
            DocStats(
                output_folder=output_folder,
                top_k_config=top_k_config,
            )
        )

    if config.stats.paragraph_stats.enabled:
        logger.info("Adding ParagraphStats block")
        blocks.append(
            ParagraphStats(
                output_folder=output_folder,
                top_k_config=top_k_config,
                short_paragraph_max_chars_threshold=config.stats.paragraph_stats.short_paragraph_max_chars,
                long_paragraph_max_chars_threshold=config.stats.paragraph_stats.long_paragraph_max_chars,
            )
        )

    if config.stats.sentence_stats.enabled:
        logger.info("Adding SentenceStats block")
        blocks.append(
            SentenceStats(
                output_folder=output_folder,
                top_k_config=top_k_config,
                language=config.stats.sentence_stats.language,
                short_sentence_max_chars_threshold=config.stats.sentence_stats.short_sentence_max_chars,
                long_sentence_max_chars_threshold=config.stats.sentence_stats.long_sentence_max_chars,
            )
        )

    if not blocks:
        raise ValueError("No statistics modules are enabled. Enable at least one in config.")

    return blocks


def build_merger(config: PipelineConfig, output_folder: str) -> StatsMerger:
    """Build a StatsMerger from pipeline settings.

    Args:
        config: The pipeline configuration.
        output_folder: Folder containing per-shard stats files from the compute stage.

    Returns:
        A configured StatsMerger instance.
    """
    merge_top_k = TopKConfig(
        top_k_groups=config.top_k.top_k_groups,
        top_k=config.merge.top_k,
    )

    return StatsMerger(
        input_folder=output_folder,
        output_folder=output_folder,
        remove_input=config.merge.remove_input,
        top_k_config=merge_top_k,
    )
