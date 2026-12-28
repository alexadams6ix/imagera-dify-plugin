"""The live model list: which models do a job, what they cost, how they stand in the menu.

Nothing about a model is written down in this plugin. The list and every schema come from the API, so a model that is added,
renamed or repriced there is right here within minutes.
"""

import time
from typing import Any

from imagera import Imagera

Model = dict[str, Any]

#: The list is the same for everybody and changes a few times a day.
KEEP_SECONDS = 300
_kept: tuple[float, list[Model]] | None = None

#: What a model starts from, in the words of the menu.
STARTS_FROM = {"text-to-video": "from text", "image-to-video": "from a picture"}


def list_models(client: Imagera) -> list[Model]:
    global _kept
    now = time.monotonic()
    if _kept is None or now - _kept[0] > KEEP_SECONDS:
        _kept = (now, client.models.list())
    return _kept[1]


def for_jobs(models: list[Model], jobs: tuple[str, ...]) -> list[Model]:
    return [m for m in models if set(jobs) & set(m.get("capabilities", ()))]


def lowest_usd(model: Model) -> float | None:
    """The price of the model's cheapest run, or None where the price depends on the file you send."""
    usd = (model.get("pricing") or {}).get("usd") or {}
    return float(usd["min"]) if isinstance(usd.get("min"), int | float) else None


def by_price(models: list[Model]) -> list[Model]:
    """Lowest starting price first; models without one stay out."""
    return sorted((m for m in models if lowest_usd(m) is not None), key=lambda m: lowest_usd(m) or 0)


def most_usd(price: dict[str, Any]) -> float:
    """The most a run can cost. A backup server may finish it at a higher price; the API then names that price too."""
    return float(price.get("held_usd") or price["usd"])


def dollars(usd: float) -> str:
    """$1.20, $0.27, $0.008: two decimals, more only where the price has them."""
    whole, _, cents = f"{usd:.4f}".partition(".")
    return f"${whole}.{cents.rstrip('0').ljust(2, '0')}"


def menu_label(model: Model, jobs: tuple[str, ...]) -> str:
    starts = [STARTS_FROM[job] for job in jobs if job in STARTS_FROM and job in model.get("capabilities", ())]
    usd = lowest_usd(model)
    price = f"from {dollars(usd)}" if usd is not None else "price depends on your file"
    return " · ".join([model["name"], *([" or ".join(starts)] if starts else []), price])
