"""Tests for configuration loading and parsing."""

import tempfile
from pathlib import Path

import yaml

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils.config import PipelineConfig, load_config


def test_load_default_config():
    """Test loading the default configuration file."""
    config_path = Path(__file__).resolve().parent.parent / "config" / "default.yaml"
    config = load_config(str(config_path))

    assert config.input.data_folder == "data/input"
    assert config.input.text_key == "text"
    assert config.sampling.rate == 0.5
    assert config.stats.word_stats.enabled is True
    assert config.stats.line_stats.enabled is True
    assert config.stats.doc_stats.enabled is True
    assert config.stats.paragraph_stats.enabled is False
    assert config.stats.sentence_stats.enabled is False
    assert config.top_k.top_k == 10000
    assert config.merge.top_k == 8000


def test_load_custom_config():
    """Test loading a custom configuration with overrides."""
    custom = {
        "input": {
            "data_folder": "/custom/path",
            "text_key": "content",
            "limit": 100,
        },
        "sampling": {
            "rate": 0.1,
            "seed": 42,
        },
        "stats": {
            "word_stats": {"enabled": False},
            "line_stats": {"enabled": True},
            "doc_stats": {"enabled": True},
        },
        "top_k": {
            "top_k": 5000,
            "top_k_groups": ["fqdn"],
        },
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(custom, f)
        f.flush()
        config = load_config(f.name)

    assert config.input.data_folder == "/custom/path"
    assert config.input.text_key == "content"
    assert config.input.limit == 100
    assert config.sampling.rate == 0.1
    assert config.sampling.seed == 42
    assert config.stats.word_stats.enabled is False
    assert config.top_k.top_k == 5000
    assert config.top_k.top_k_groups == ["fqdn"]


def test_default_config_values():
    """Test that PipelineConfig has sensible defaults."""
    config = PipelineConfig()

    assert config.input.data_folder == "data/input"
    assert config.sampling.rate == 0.5
    assert config.output.folder == "stats_output"
    assert config.execution.tasks == 1


def test_missing_config_file():
    """Test that loading a missing file raises FileNotFoundError."""
    try:
        load_config("/nonexistent/path.yaml")
        assert False, "Should have raised FileNotFoundError"
    except FileNotFoundError:
        pass


if __name__ == "__main__":
    test_load_default_config()
    test_load_custom_config()
    test_default_config_values()
    test_missing_config_file()
    print("All tests passed!")
