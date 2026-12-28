"""Load config.yaml, with private or per-machine values from config.local.yaml on top.

config.yaml is committed; config.local.yaml is gitignored, so secrets go there.
"""
import os
import yaml
import tzsetup


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load(path: str = "config.yaml") -> dict:
    with open(path) as f:
        config = yaml.safe_load(f)
    local = os.path.join(os.path.dirname(os.path.abspath(path)), "config.local.yaml")
    if os.path.exists(local):
        with open(local) as f:
            config = _merge(config, yaml.safe_load(f) or {})
    tzsetup.apply(config)
    return config
