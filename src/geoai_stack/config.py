"""Read the book's configuration from config/*.yaml.

Nothing in the notebooks hard-codes a policy value, a price, or a city value; it comes from
here, with its source and date recorded in the YAML file.

    regulation("some_key")   # config/regulations.yaml
    cost("some_key")         # config/economics.yaml
    city()                   # config/city.yaml, the Chennai case study
"""
from functools import lru_cache
from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config"


@lru_cache
def _load(name):
    return yaml.safe_load((CONFIG / name).read_text()) or {}


def regulation(key):
    """The value of one policy or licensing parameter from config/regulations.yaml."""
    return _load("regulations.yaml")["parameters"][key]["value"]


def cost(key):
    """The value of one price or cost assumption from config/economics.yaml."""
    return _load("economics.yaml")["parameters"][key]["value"]


def city():
    """The Chennai case-study values from config/city.yaml."""
    return _load("city.yaml")
