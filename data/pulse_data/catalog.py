"""Static catalogue of the invented channels, programmes and audience dimensions."""

from dataclasses import dataclass

PLATFORMS = ("live", "replay7")
AGE_GROUPS = ("4-14", "15-34", "35-49", "50-64", "65+")


@dataclass(frozen=True)
class Channel:
    """An invented TV channel."""

    channel_id: str
    name: str
    sort_order: int


@dataclass(frozen=True)
class Programme:
    """An invented programme, owned by one channel."""

    programme_id: int
    channel_id: str
    title: str
    genre: str


CHANNELS: tuple[Channel, ...] = (
    Channel("azur", "Azur 1", 1),
    Channel("mistral", "Mistral", 2),
    Channel("horizon", "Horizon", 3),
    Channel("pixel", "Pixel", 4),
    Channel("agora", "Agora Info", 5),
    Channel("stade", "Stade", 6),
    Channel("lumen", "Lumen", 7),
    Channel("cadence", "Cadence", 8),
)

_TITLES: dict[str, tuple[tuple[str, str], ...]] = {
    "azur": (
        ("Réveil Azur", "magazine"),
        ("Le Journal d'Azur", "news"),
        ("Les Quais", "drama"),
        ("Grand Soir", "entertainment"),
        ("Question Piège", "game"),
    ),
    "mistral": (
        ("Matin Mistral", "magazine"),
        ("Vent du Sud", "drama"),
        ("La Grande Table", "entertainment"),
        ("Enquêtes Locales", "documentary"),
        ("Soirée Cinéma", "film"),
    ),
    "horizon": (
        ("Terres Lointaines", "documentary"),
        ("Archives Vives", "documentary"),
        ("Atelier Science", "magazine"),
        ("Le Débat Horizon", "debate"),
    ),
    "pixel": (
        ("Les Boulons", "animation"),
        ("Mission Comète", "animation"),
        ("Club Pixel", "magazine"),
        ("Défi Récré", "game"),
    ),
    "agora": (
        ("Agora Direct", "news"),
        ("Le Point Éco", "news"),
        ("Face à Face", "debate"),
        ("Grand Reportage", "documentary"),
    ),
    "stade": (
        ("Avant-Match", "sport"),
        ("Le Direct Stade", "sport"),
        ("Troisième Mi-Temps", "debate"),
        ("Légendes", "documentary"),
    ),
    "lumen": (
        ("Film du Soir", "film"),
        ("Séance Classique", "film"),
        ("Courts Métrages", "film"),
        ("Hors Champ", "magazine"),
    ),
    "cadence": (
        ("Top Cadence", "music"),
        ("Scène Ouverte", "music"),
        ("Nuit Sonore", "music"),
        ("Portraits d'Artistes", "documentary"),
    ),
}

PROGRAMMES: tuple[Programme, ...] = tuple(
    Programme(channel.sort_order * 100 + rank, channel.channel_id, title, genre)
    for channel in CHANNELS
    for rank, (title, genre) in enumerate(_TITLES[channel.channel_id], start=1)
)
