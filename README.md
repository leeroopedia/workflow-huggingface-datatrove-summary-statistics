# Datatrove Summary Statistics

> Compute comprehensive text dataset statistics — word, line, document, paragraph, and sentence metrics — using HuggingFace Datatrove's distributed pipeline framework.

## Overview

### What is this?

A two-stage pipeline that profiles text datasets by computing summary statistics at multiple granularities (words, lines, documents, paragraphs, sentences). It reads JSONL data, computes metrics in parallel across shards, and merges results into consolidated JSON files for downstream analysis.

### Why use this?

Understanding a dataset's characteristics is essential before training language models or after applying data processing pipelines. Without this workflow, you'd need to write custom scripts to measure word distributions, line lengths, duplicate ratios, and other quality indicators — and then figure out how to aggregate results across large distributed datasets. This pipeline handles all of that using Datatrove's battle-tested statistics framework.

### When to use this?

Use this workflow when you need to:
- Profile a text dataset before or after filtering/cleaning
- Compare datasets by their statistical fingerprints
- Monitor data quality across processing stages
- Generate per-domain (FQDN/suffix) breakdowns of dataset metrics

**Example use cases:**
- Profiling a Common Crawl dump after text extraction to understand word/line distributions
- Comparing FineWeb dataset quality before and after deduplication
- Auditing a multilingual corpus for document length and whitespace anomalies
- Generating per-domain statistics to identify low-quality sources

---

## Quick Start

### Prerequisites

- Python 3.10+
- Access to JSONL-formatted text data (local or S3)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-huggingface-datatrove-summary-statistics.git
cd workflow-huggingface-datatrove-summary-statistics
pip install -r requirements.txt
```

### Basic Usage

```bash
# Run the full pipeline (compute + merge) with default config
python scripts/run_pipeline.py --data-folder /path/to/jsonl/data --output-folder stats_output

# Or run stages separately
python scripts/run_stats.py --data-folder /path/to/data --output-folder stats_output
python scripts/merge_stats.py --output-folder stats_output

# Use a custom config file
python scripts/run_pipeline.py --config config/default.yaml
```

---

## Project Structure

```
workflow-huggingface-datatrove-summary-statistics/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml              # Pipeline configuration (stats modules, top-k, I/O)
├── src/
│   ├── __init__.py
│   ├── stats/                     # Statistics module documentation
│   │   └── __init__.py
│   ├── readers/                   # Reader module documentation
│   │   └── __init__.py
│   └── utils/
│       ├── __init__.py
│       ├── config.py              # YAML config loader with typed dataclasses
│       └── pipeline_builder.py    # Builds datatrove pipeline from config
├── scripts/
│   ├── run_pipeline.py            # Full pipeline: compute + merge
│   ├── run_stats.py               # Compute stage only
│   ├── merge_stats.py             # Merge stage only
│   └── run_slurm.py              # Slurm cluster submission
└── tests/
    ├── __init__.py
    └── test_config.py             # Configuration loading tests
```

**Why this structure?** This is a data processing pipeline, so we separate configuration (`config/`), pipeline construction logic (`src/utils/`), and entry points (`scripts/`). The `scripts/` directory provides three entry points: the full pipeline, and each stage independently — useful when running on Slurm where compute and merge are separate jobs.

---

## Configuration

All settings are controlled via `config/default.yaml`. Command-line flags override config values.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `input.data_folder` | Path to JSONL input data (local, S3, GCS) | `data/input` |
| `input.text_key` | JSON key containing document text | `text` |
| `sampling.rate` | Fraction of documents to process (0.0-1.0) | `0.5` |
| `sampling.seed` | Random seed for reproducible sampling | `null` |
| `stats.word_stats.enabled` | Compute word-level metrics | `true` |
| `stats.line_stats.enabled` | Compute line-level metrics | `true` |
| `stats.doc_stats.enabled` | Compute document-level metrics | `true` |
| `stats.paragraph_stats.enabled` | Compute paragraph-level metrics | `false` |
| `stats.sentence_stats.enabled` | Compute sentence-level metrics | `false` |
| `top_k.top_k` | Max groups tracked per metric during compute | `10000` |
| `top_k.top_k_groups` | Groupings to apply top-k filtering | `[fqdn, suffix]` |
| `merge.top_k` | Top-k limit for merged output | `8000` |
| `merge.remove_input` | Delete per-shard files after merging | `false` |
| `execution.tasks` | Number of parallel tasks | `1` |

---

## Detailed Usage

### Step-by-Step Guide

#### Step 1: Prepare Input Data

Your data should be in JSONL format (one JSON object per line) with a text field:

```json
{"text": "Document content here...", "url": "https://example.com/page", "id": "doc-001"}
```

The `url` field is optional but enables per-domain (FQDN/suffix) statistics breakdowns.

#### Step 2: Compute Statistics

The compute stage reads documents, optionally samples a subset, and runs each enabled statistics module. Results are written as per-shard JSON files:

```bash
python scripts/run_stats.py \
    --data-folder s3://my-bucket/dataset \
    --output-folder s3://my-bucket/stats \
    --sample-rate 0.1 \
    --tasks 100
```

Output structure:
```
stats_output/
├── summary/
│   ├── n_words/00000.json
│   ├── avg_word_length/00000.json
│   ├── n_lines/00000.json
│   └── length/00000.json
├── fqdn/
│   └── ...
├── suffix/
│   └── ...
└── histogram/
    └── ...
```

#### Step 3: Merge Statistics

The merge stage consolidates per-shard files into final metric files:

```bash
python scripts/merge_stats.py \
    --output-folder s3://my-bucket/stats \
    --merge-top-k 5000
```

Output:
```
stats_output/
├── summary/
│   ├── n_words/metric.json         # Consolidated metric
│   ├── avg_word_length/metric.json
│   └── ...
└── ...
```

Each `metric.json` contains a `MetricStatsDict` with per-key aggregates: `total`, `n`, `mean`, `variance`, `min`, `max`.

### Available Statistics Modules

| Module | Metrics | Description |
|--------|---------|-------------|
| **WordStats** | `n_words`, `avg_word_length`, `avg_words_per_line`, `short_word_ratio_*`, `long_word_ratio_*`, `type_token_ratio`, `stop_word_ratio`, `capitalized_word_ratio`, `uppercase_word_ratio` | Word-level distributions and ratios |
| **LineStats** | `n_lines`, `avg_line_length`, `short_line_ratio_*`, `long_line_ratio_*`, `bullet_point_lines_ratio`, `line_duplicates`, `line_char_duplicates` | Line-level metrics including duplicate detection |
| **DocStats** | `length`, `white_space_ratio`, `non_alpha_digit_ratio`, `digit_ratio`, `uppercase_ratio`, `elipsis_ratio`, `punctuation_ratio` | Document-level character composition |
| **ParagraphStats** | `n_paragraphs`, `avg_paragraph_length`, `short_paragraph_ratio_*`, `long_paragraph_ratio_*`, `paragraph_duplicates` | Paragraph-level structure metrics |
| **SentenceStats** | `n_sentences`, `avg_sentence_length`, `short_sentence_ratio_*`, `long_sentence_ratio_*` | Sentence-level length distributions |

### Stat Groupings

Each metric is computed across four groupings:

- **summary**: Global aggregates across all documents
- **fqdn**: Per-domain breakdowns (e.g., `en.wikipedia.org`)
- **suffix**: Per-TLD breakdowns (e.g., `com`, `org`)
- **histogram**: Value-based distribution (rounded to `histogram_round_digits`)

### Slurm Cluster Execution

For large-scale datasets, use the Slurm script:

```bash
python scripts/run_slurm.py \
    s3://my-bucket/common-crawl-dump \
    0.5 \
    --tasks 500 \
    --partition hopper-cpu \
    --time 24:00:00
```

The compute and merge jobs are submitted together, with the merge job automatically depending on the compute job's completion.

### Advanced Options

```bash
# Process only specific files
python scripts/run_stats.py --data-folder data/ --glob-pattern "*.jsonl.gz"

# Use a different text field
python scripts/run_stats.py --data-folder data/ --text-key "content"

# Limit number of documents (useful for testing)
python scripts/run_stats.py --data-folder data/ --limit 1000

# Disable sampling (process all documents)
python scripts/run_stats.py --data-folder data/ --sample-rate 1.0
```

---

## Development

### Running Tests

```bash
python -m pytest tests/ -v
```

### Code Style

This project follows the conventions of the [Datatrove](https://github.com/huggingface/datatrove) library.

---

## References

- [HuggingFace Datatrove](https://github.com/huggingface/datatrove) — The underlying data processing framework
- [Datatrove Statistics Module](https://github.com/huggingface/datatrove/tree/main/src/datatrove/pipeline/stats) — Source implementation of the statistics blocks
- [FineWeb Dataset](https://huggingface.co/datasets/HuggingFaceFW/fineweb) — Example of a dataset profiled using this statistics pipeline

---

## License

This project follows the licensing terms of the [Datatrove](https://github.com/huggingface/datatrove) library (Apache 2.0).
