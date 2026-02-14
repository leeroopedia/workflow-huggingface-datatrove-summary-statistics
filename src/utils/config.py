"""
Configuration loader for the summary statistics pipeline.

Reads YAML configuration files and provides typed access to pipeline settings.
"""

import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class InputConfig:
    """Configuration for input data reading."""
    data_folder: str = "data/input"
    glob_pattern: Optional[str] = None
    text_key: str = "text"
    limit: int = -1


@dataclass
class SamplingConfig:
    """Configuration for document sampling."""
    rate: Optional[float] = 0.5
    seed: Optional[int] = None


@dataclass
class WordStatsConfig:
    """Configuration for word-level statistics."""
    enabled: bool = True
    language: str = "english"
    short_word_max_chars: list[int] = field(default_factory=lambda: [3])
    long_word_max_chars: list[int] = field(default_factory=lambda: [7])


@dataclass
class LineStatsConfig:
    """Configuration for line-level statistics."""
    enabled: bool = True
    short_line_max_chars: list[int] = field(default_factory=lambda: [10, 30])
    long_line_min_chars: list[int] = field(default_factory=lambda: [2000, 10000])


@dataclass
class DocStatsConfig:
    """Configuration for document-level statistics."""
    enabled: bool = True


@dataclass
class ParagraphStatsConfig:
    """Configuration for paragraph-level statistics."""
    enabled: bool = False
    short_paragraph_max_chars: list[int] = field(default_factory=lambda: [100])
    long_paragraph_max_chars: list[int] = field(default_factory=lambda: [1000])


@dataclass
class SentenceStatsConfig:
    """Configuration for sentence-level statistics."""
    enabled: bool = False
    language: str = "english"
    short_sentence_max_chars: list[int] = field(default_factory=lambda: [20])
    long_sentence_max_chars: list[int] = field(default_factory=lambda: [75])


@dataclass
class TopKConfigSettings:
    """Configuration for top-k metric filtering."""
    top_k: int = 10000
    top_k_groups: list[str] = field(default_factory=lambda: ["fqdn", "suffix"])


@dataclass
class OutputConfig:
    """Configuration for output paths."""
    folder: str = "stats_output"


@dataclass
class MergeConfig:
    """Configuration for the statistics merging stage."""
    remove_input: bool = False
    top_k: int = 8000


@dataclass
class ExecutionConfig:
    """Configuration for pipeline execution."""
    tasks: int = 1
    logging_dir: str = "logs"


@dataclass
class StatsConfig:
    """Aggregated configuration for all stat modules."""
    word_stats: WordStatsConfig = field(default_factory=WordStatsConfig)
    line_stats: LineStatsConfig = field(default_factory=LineStatsConfig)
    doc_stats: DocStatsConfig = field(default_factory=DocStatsConfig)
    paragraph_stats: ParagraphStatsConfig = field(default_factory=ParagraphStatsConfig)
    sentence_stats: SentenceStatsConfig = field(default_factory=SentenceStatsConfig)


@dataclass
class PipelineConfig:
    """Top-level pipeline configuration."""
    input: InputConfig = field(default_factory=InputConfig)
    sampling: SamplingConfig = field(default_factory=SamplingConfig)
    stats: StatsConfig = field(default_factory=StatsConfig)
    top_k: TopKConfigSettings = field(default_factory=TopKConfigSettings)
    output: OutputConfig = field(default_factory=OutputConfig)
    merge: MergeConfig = field(default_factory=MergeConfig)
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)


def _dict_to_dataclass(cls, data: dict):
    """Recursively convert a dict to a dataclass instance, ignoring unknown keys."""
    if data is None:
        return cls()
    field_names = {f.name for f in cls.__dataclass_fields__.values()}
    filtered = {k: v for k, v in data.items() if k in field_names}
    return cls(**filtered)


def load_config(config_path: str) -> PipelineConfig:
    """Load pipeline configuration from a YAML file.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        A PipelineConfig instance with all settings populated.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(path) as f:
        raw = yaml.safe_load(f) or {}

    stats_raw = raw.get("stats", {})
    stats_config = StatsConfig(
        word_stats=_dict_to_dataclass(WordStatsConfig, stats_raw.get("word_stats")),
        line_stats=_dict_to_dataclass(LineStatsConfig, stats_raw.get("line_stats")),
        doc_stats=_dict_to_dataclass(DocStatsConfig, stats_raw.get("doc_stats")),
        paragraph_stats=_dict_to_dataclass(ParagraphStatsConfig, stats_raw.get("paragraph_stats")),
        sentence_stats=_dict_to_dataclass(SentenceStatsConfig, stats_raw.get("sentence_stats")),
    )

    config = PipelineConfig(
        input=_dict_to_dataclass(InputConfig, raw.get("input")),
        sampling=_dict_to_dataclass(SamplingConfig, raw.get("sampling")),
        stats=stats_config,
        top_k=_dict_to_dataclass(TopKConfigSettings, raw.get("top_k")),
        output=_dict_to_dataclass(OutputConfig, raw.get("output")),
        merge=_dict_to_dataclass(MergeConfig, raw.get("merge")),
        execution=_dict_to_dataclass(ExecutionConfig, raw.get("execution")),
    )

    return config
