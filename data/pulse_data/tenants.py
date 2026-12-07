"""The invented client organisations and which channels each one owns."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Organisation:
    """A client organisation of the application."""

    org_id: str
    name: str


ORGANISATIONS: tuple[Organisation, ...] = (
    Organisation("boreal", "Groupe Boréal"),
    Organisation("sextant", "Réseau Sextant"),
)

# Two channels belong to nobody (competitors), so that "market minus my channels" is not the
# other organisation's exact total. It can still be estimated: see docs/adr/0001.
CHANNEL_OWNERS: dict[str, str | None] = {
    "azur": "boreal",
    "mistral": "sextant",
    "horizon": "boreal",
    "pixel": "boreal",
    "agora": "sextant",
    "stade": None,
    "lumen": "sextant",
    "cadence": None,
}
