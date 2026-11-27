"""Category rules: (category, regex) checked in order against the cleaned description.

These are the generic rules shared by everyone: national chains and common patterns in Mexican
bank statements. Your own merchants (the taquería of your street, your gym) go in
data/reglas.toml, checked after these and never leaving your computer:

    [[reglas]]
    categoria = "Restaurantes y bares"
    patron = "TAQUERIA EL GÜERO|LA ESQUINA"

The first rule that matches wins, so put specific rules before generic ones (e.g. "UBER EATS"
before "UBER"). Patterns are case-insensitive. To override a generic rule for one merchant, use
a manual label (`finn label`): it beats every rule.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

# Categories that are "gasto hormiga" candidates (small, frequent, easy to cut)
DISCRETIONARY = {
    "Restaurantes y bares",
    "Delivery",
    "Café y antojos",
    "Tiendas de conveniencia",
    "Streaming y apps",
    "Entretenimiento y eventos",
    "Compras",
    "Viajes",
}

RULES: list[tuple[str, str]] = [
    # ── Debt restructuring (balance moved to installments; not new spending) ──
    ("Reestructura a meses", r"TRASP(ASO|\.)? A PROMOC|ABONO POR TRASP"),
    # ── Delivery ──
    ("Delivery", r"UBER ?EATS|RAPPI|DIDI ?FOOD|APP FOODS|SERV UBER EATS"),
    # ── Transport ──
    ("Transporte", r"UBER|DIDI|CABIFY|BOLT|METRO|ECOBICI|MUEVE CIUDAD|AUTOB|NAYAX|INDRIVE"),
    ("Casetas y estacionamiento", r"TELEVIA|PASE |IAVE|PARCO|PARKEO|ESTACIONAM|KIGO|PARKLAND"),
    (
        "Gasolina y auto",
        r"GASOL|GASO |\bGAS\b|GAS S |PMX|PEMEX|SERVGASOL|OXXO GAS|LLANT|REFACC"
        r"|^SERVS? |^SERVICIOS? |^ESTACION \d",
    ),
    # ── AI / software / work tools ──
    (
        "Software e IA",
        r"ANTHROPIC|CLAUDE|OPENAI|CHATGPT|MIDJOURNEY|PERPLEXITY|SUNO|MIRO|ADOBE|VERCEL"
        r"|SUPABASE|GOOGLE CLOUD|MICROSOFT|GOOGLE|NOTION|CANVA|GITHUB|DROPBOX",
    ),
    ("Publicidad", r"FACEBOOK|FACEBK|META ADS|TIKTOK MEXICO"),
    # ── Subscriptions & digital entertainment ──
    (
        "Streaming y apps",
        r"NETFLIX|SPOTIFY|VIX|PARAMOUNT|HBO|HELPHBOMAX|DISNEY|AUDIBLE|ITUNES"
        r"|APPLE\.COM|PRIME VIDEO|YOUTUBE|WHOOP|CRUNCHYROLL|DEEZER|BLIM|TWITCH|XBOX|PLAYSTATION"
        r"|NINTENDO|STEAM",
    ),
    (
        "Telefonía e internet",
        r"TELCEL|BAIT|VIRGIN|HOLAFLY|TELMEX|IZZI|TOTALPLAY|AT&T|MOVISTAR|UNEFON|MEGACABLE",
    ),
    # ── Travel ──
    (
        "Viajes",
        r"TRIP\.COM|VIVA ?AEROBUS|VIVATDA|AEROMEXICO|VOLARIS|AIRBNB|BOOKING|HOTEL|HILTON"
        r"|MOTEL|SUITES|PRIMERA PLUS|ETN|AUTOTRANSPO|MUNDO JOVEN|HERTZ|RESERVAMOS|FLIX\b"
        r"|AEROPUERTO|EXPEDIA|DESPEGAR|BESTDAY|FIESTA AMERICANA|CITY EXPRESS|\bADO\b|OMNIBUS"
        r"|ESTRELLA DE ORO",
    ),
    # ── Entertainment & events ──
    (
        "Entretenimiento y eventos",
        r"CINEPOLIS|CINEMEX|TICKET|EVENTO|OVG|STAREVENT|SIX FLAGS|KIDZANIA|MUSEO|BOLICHE",
    ),
    # ── Groceries ──
    (
        "Súper y despensa",
        r"WALMART|COSTCO|CHEDRAUI|SORIANA|SUPERAMA|LA COMER|CITY MARKET|HEB"
        r"|SAMS|BODEGA AURRERA|ABARROTE|ABAROTE|^ABTS|ABARR|MINI ?SUPER|CREMERIA|NETO"
        r"|MISCELANEA|^MISC |SUPER ?C|LA EUROPEA|EXTRA K|SUPER 24|PESCADERIA|FRESKO|SUMESA"
        r"|CALIMAX|CASA LEY|ALSUPER|TIENDAS 3B|\b3B\b",
    ),
    ("Tiendas de conveniencia", r"OXXO|7 ELEVEN|CIRCLE K|EXTRA\b|KIOSKO|MODELORAMA"),
    # ── Coffee & treats ──
    (
        "Café y antojos",
        r"STARBUCKS|CAF[EÉ]|COFFEE|HELAD|HAAGEN|NUTRISA|DULC|GLOBO|PANADER|CIELITO"
        r"|ELOTES|SWEET|DELI\b|ITALIAN COFFEE|DUNKIN|KRISPY|TIM HORTONS|PUNTA DEL CIELO|YOGEN",
    ),
    # ── Restaurants & bars ──
    (
        "Restaurantes y bares",
        r"\bREST|TACO|TAQUER|BAR\b|BARRA|ROOFTOP|SUSHI|PIZZ|BIRRI|CARNITAS"
        r"|BARBACOA|MC ?DONALD|SUBWAY|WINGSTOP|WINGS|SIRLOIN|CANTINA|MEZCAL|FISHER|SANBORN"
        r"|MOCHOMOS|CERVECER|FONDA|TORTAS|LECHON|BURGER|TERRAZA|ALIM Y BEBI|LA VAKA|VIPS|TOKS"
        r"|CHILIS|APPLEBEE|DOMINO|LITTLE CAESAR|CARLS JR|KFC|POPEYES|ITALIANNI|BEER FACTORY",
    ),
    # ── Health, wellness, pets ──
    (
        "Salud y bienestar",
        r"FARM|F AHORRO|FAR GUAD|MEDIC|HOSPITAL [^V]|DOCTOR|DENTAL|LAB |GYM|GOLDS|PELUQ"
        r"|SALUD|COSMETICOS|OPTICA|SIMILARES|BENAVIDES|SAN PABLO|CHOPO|SMART ?FIT|SPORTS ?WORLD"
        r"|FITNESS",
    ),
    ("Mascotas", r"VETER|PET|HOSPITAL VETERINARIO|MAS ?KOTA|\+KOTA"),
    # ── Shopping ──
    (
        "Compras",
        r"MACSTORE|APPLE|AMAZON|MERCADO ?LIBRE|MELIMAS|LIVERPOOL|MINISO|NIKE|HOME DEPOT"
        r"|TIKTOK SHOP|PALACIO|ZARA|H&M|BOUT|NOVEDADES|FERRE|ELECTRO|ALIEXPRESS|FERR\b"
        r"|COPPEL|ELEKTRA|SEARS|SUBURBIA|SHEIN|TEMU|BEST ?BUY|STEREN|OFFICE ?DEPOT|OFFICEMAX"
        r"|GANDHI|EL SOTANO|INNOVASPORT|DECATHLON|DEPORTES MARTI|C&A|PULL ?& ?BEAR|BERSHKA"
        r"|PRICE ?SHOES|ADIDAS|WALDO",
    ),
    # ── Government & taxes ──
    ("Gobierno e impuestos", r"GOB |SAT |TESORERIA|GOBIERNO|PREDIAL|TENENCIA"),
    # ── Generic payment rails: we can't tell what was bought ──
    ("Mercado Pago (sin detalle)", r"^MERCADO ?PAGO|MERPAGO\*AGREGADOR|^MERPAGO$|AGREGADOR"),
]

# Merchant names that look like a person (MERPAGO*MARIAISABELGA): payments to people
PERSON_RAIL = re.compile(r"^(MERPAGO|MERCADOPAGO|CLIP MX|MEXPAGO)\*[A-Z]+$")

USER_RULES = Path("data/reglas.toml")

_COMPILED = [(cat, re.compile(pat, re.IGNORECASE)) for cat, pat in RULES]
_USER: list[tuple[str, re.Pattern[str]]] = []


def load_user_rules(path: Path = USER_RULES) -> int:
    """Load your own rules (checked after the generic ones). Returns how many were loaded."""
    _USER.clear()
    if not path.is_file():
        return 0
    with path.open("rb") as f:
        data = tomllib.load(f)
    for rule in data.get("reglas", []):
        try:
            _USER.append((rule["categoria"], re.compile(rule["patron"], re.IGNORECASE)))
        except (KeyError, re.error) as e:
            raise ValueError(f"Regla inválida en {path}: {rule!r} ({e})") from e
    return len(_USER)


def match_category(clean_desc: str) -> str | None:
    """Return the first matching category: generic rules first, then yours."""
    for category, regex in (*_COMPILED, *_USER):
        if regex.search(clean_desc):
            return category
    return None
