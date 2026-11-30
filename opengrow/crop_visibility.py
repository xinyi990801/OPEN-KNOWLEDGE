"""Public visibility for crops without finished artwork.

The data stays in the database and in the manifest; only public browsing hides
these crops until their artwork is delivered and verified.
"""
from __future__ import annotations

from .crop_art import registry


def hidden_keys():
    return {
        key for key, row in registry().items()
        if row.get("status") in ("pending", "review_required")
    }


def visible_qs(qs):
    keys = hidden_keys()
    return qs.exclude(pk__in=keys) if keys else qs


def is_visible(key):
    return key not in hidden_keys()
