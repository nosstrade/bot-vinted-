"""Normalisation de texte, correction des fautes de frappe et extraction d'attributs communs."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from rapidfuzz import fuzz, process

# --------------------------------------------------------------------------- normalisation

def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


# Abréviations / appellations alternatives -> forme canonique (appliquées sur tokens entiers)
ABBREVIATIONS: dict[str, str] = {
    "tek": "tech", "tec": "tech", "teck": "tech", "techfleece": "tech fleece",
    "nk": "nike", "nik": "nike", "nikee": "nike",
    "fog": "fear of god", "fearofgod": "fear of god", "feargod": "fear of god",
    "ess": "essentials", "essential": "essentials", "esential": "essentials",
    "essentiel": "essentials", "essentiels": "essentials",
    "jog": "jogging", "jogg": "jogging", "joggings": "jogging", "jogger": "jogging",
    "joggers": "jogging", "survet": "survetement", "surv": "survetement",
    "pant": "pantalon", "pants": "pantalon", "trousers": "pantalon", "sweatpants": "pantalon",
    "sweatpant": "pantalon", "bas": "pantalon",
    "hoody": "hoodie", "hoodies": "hoodie", "hood": "hoodie",
    "pega": "pegasus", "peg": "pegasus", "vapor": "vaporfly",
    "zoomx": "zoomx", "vapourfly": "vaporfly", "vaporfly": "vaporfly",
    "fullzip": "full zip", "zippe": "zip", "zippee": "zip", "zipper": "zip",
    "tshirt": "t-shirt", "tee": "t-shirt", "teeshirt": "t-shirt",
    "crew": "crewneck", "longsleeve": "long sleeve",
    "tracksuits": "tracksuit", "sets": "set",
    "p6000": "p-6000", "p6k": "p-6000",
}

# Vocabulaire de référence pour la correction floue des fautes d'orthographe.
VOCAB = {
    "nike", "tech", "fleece", "vomero", "pegasus", "vaporfly", "alphafly", "streakfly",
    "invincible", "infinity", "structure", "react", "initiator", "running", "turbo", "zoom",
    "essentials", "fear", "hoodie", "jogging", "pantalon", "survetement", "ensemble", "windrunner",
    "crewneck", "sweatshirt", "tracksuit", "veste", "jacket", "shorts", "vintage", "complet",
    "capuche", "knitwear", "plus", "silver", "boxy", "chaussures", "baskets", "sneakers",
}

_vocab_list = sorted(VOCAB)


@lru_cache(maxsize=20000)
def correct_token(tok: str) -> str:
    """Corrige une faute de frappe sur un token (ex : 'vomeor' -> 'vomero', 'esentials')."""
    if tok in VOCAB or len(tok) < 4 or tok.isdigit():
        return tok
    best = process.extractOne(tok, _vocab_list, scorer=fuzz.ratio, score_cutoff=80)
    if best and abs(len(best[0]) - len(tok)) <= 2:
        return best[0]
    return tok


def normalize(text: str) -> str:
    """Minuscule, sans accents, ponctuation simplifiée, chiffres séparés ('vomero5' -> 'vomero 5'),
    abréviations développées et fautes de frappe corrigées."""
    if not text:
        return ""
    t = strip_accents(text.lower())
    t = t.replace("&", " et ").replace("+", " + ")
    t = re.sub(r"[^\w\s/+.,-]", " ", t)
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)          # 42,5 -> 42.5
    t = re.sub(r"[,]", " ", t)
    # Concaténations courantes avant séparation lettres/chiffres
    t = re.sub(r"\bp\s?-?\s?6000\b", "p-6000", t)
    t = re.sub(r"(?<=[a-z])(?=\d)", " ", t)        # vomero5 -> vomero 5
    t = re.sub(r"(?<=\d)(?=[a-z])", " ", t)        # 5vomero -> 5 vomero
    t = t.replace("p- 6000", "p-6000").replace("p -6000", "p-6000")
    tokens = []
    for tok in t.split():
        tok = tok.strip(".-/")
        if not tok:
            continue
        exp = ABBREVIATIONS.get(tok)
        if exp:
            tokens.extend(exp.split())
            continue
        tokens.append(correct_token(tok))
    out = " ".join(tokens)
    # Fusions de mots séparés : "alpha fly" -> "alphafly", "zoom x" -> "zoomx", etc.
    for a, b in (("alpha fly", "alphafly"), ("vapor fly", "vaporfly"), ("streak fly", "streakfly"),
                 ("zoom x", "zoomx"), ("wind runner", "windrunner"), ("tech flece", "tech fleece"),
                 ("free run", "free run"), ("full zip", "full zip"), ("crew neck", "crewneck"),
                 ("sweat shirt", "sweatshirt"), ("t shirt", "t-shirt"), ("track suit", "tracksuit")):
        out = out.replace(a, b)
    return out


def contains_any(text: str, words) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def fuzzy_contains(text: str, phrase: str, threshold: int = 88) -> bool:
    if re.search(rf"\b{re.escape(phrase)}\b", text):
        return True
    return fuzz.partial_ratio(phrase, text) >= threshold and len(phrase) >= 5


# --------------------------------------------------------------------------- état
CONDITIONS = ["new_with_tags", "new_without_tags", "very_good", "good", "satisfactory"]
CONDITION_LABELS = {
    "new_with_tags": "Neuf avec étiquette", "new_without_tags": "Neuf sans étiquette",
    "very_good": "Très bon état", "good": "Bon état", "satisfactory": "Satisfaisant", "": "Non précisé",
}
CONDITION_SCORE = {"new_with_tags": 1.0, "new_without_tags": 0.92, "very_good": 0.8, "good": 0.6,
                   "satisfactory": 0.35, "": 0.55}
_CONDITION_PATTERNS = [
    ("new_with_tags", r"neuf avec (etiquette|etiquettes)|new with tags|\bnwt\b|jamais porte avec etiquette|avec etiquette"),
    ("new_without_tags", r"neuf sans etiquette|new without tags|\bnwot\b|jamais porte|(?<!comme )\bneuf\b|brand new|\bdeadstock\b"),
    ("very_good", r"tres bon etat|very good|excellent etat|comme neuf|like new|parfait etat|\btbe\b"),
    ("good", r"bon etat|good condition|\bbe\b|etat correct"),
    ("satisfactory", r"satisfaisant|etat moyen|use|usee|abime|a retoucher|pour pieces"),
]


def parse_condition(raw_condition: str, text: str) -> str:
    """Priorité au champ 'état' fourni par la source, sinon détection dans le texte."""
    for source in (normalize(raw_condition or ""), text):
        if not source:
            continue
        for key, pat in _CONDITION_PATTERNS:
            if re.search(pat, source):
                return key
    return ""


DEFECT_WORDS = {
    "tache": "tache", "taches": "taches", "trou": "trou", "trous": "trous", "dechire": "déchirure",
    "dechiree": "déchirure", "decousu": "décousu", "bouloche": "bouloches", "boulochage": "bouloches",
    "bouloches": "bouloches", "defaut": "défaut", "defauts": "défauts", "abime": "abîmé",
    "abimee": "abîmé", "jauni": "jauni", "jaunie": "jaunie", "decolle": "semelle décollée",
    "decollee": "semelle décollée", "fissure": "fissure", "craquele": "craquelé", "delave": "délavé",
    "stain": "tache", "hole": "trou", "damaged": "abîmé", "usure": "usure", "fermeture cassee": "fermeture cassée",
    "zip casse": "zip cassé", "reparer": "à réparer",
}
_NEGATED = re.compile(r"\b(aucun|aucune|sans|pas de|zero|0|no)\s+(\w+\s+)?$")


def find_defects(text: str) -> list[str]:
    found = []
    for w, label in DEFECT_WORDS.items():
        for m in re.finditer(rf"\b{re.escape(w)}\b", text):
            prefix = text[max(0, m.start() - 20):m.start()]
            if _NEGATED.search(prefix):
                continue
            if label not in found:
                found.append(label)
    return found


# --------------------------------------------------------------------------- couleurs
# Ordre important : expressions longues d'abord.
COLOR_PATTERNS: list[tuple[str, str]] = [
    ("gris chiné", r"gris chine|heather grey|heather gray|dark grey heather|grey heather|gris melange|chine"),
    ("gris foncé", r"gris fonce|dark grey|dark gray|charcoal|carbon heather"),
    ("gris clair", r"gris clair|light grey|light gray|pale grey|gris perle"),
    ("anthracite", r"anthracite|antracite"),
    ("bleu marine", r"bleu marine|\bmarine\b|navy|midnight navy|obsidian"),
    ("bleu", r"\bbleu\b|\bblue\b|\bciel\b|royal"),
    ("beige", r"\bbeige\b|\bsand\b|\btan\b|oatmeal|\bcreme\b|\bcream\b|\bbone\b|wheat|\bkhaki beige\b|desert sand|taupe|\bsand\b"),
    ("kaki", r"\bkaki\b|\bkhaki\b|olive|cargo khaki|sequoia|\bmoss\b|sycamore"),
    ("vert", r"\bvert\b|\bgreen\b|\bmint\b|\bsage\b"),
    ("bordeaux", r"bordeaux|burgundy|\bbrun rouge\b|night maroon|maroon|\bwine\b"),
    ("blanc", r"\bblanc\b|\bblanche\b|\bwhite\b|summit white|sail\b"),
    ("noir", r"\bnoir\b|\bnoire\b|\bblack\b|triple black|all black|jet black|stretch limo|off black"),
    ("argent", r"\bargent\b|\bsilver\b|metallic silver|chrome"),
    ("gris", r"\bgris\b|\bgrey\b|\bgray\b|\bwolf grey\b|\bcool grey\b|\bcement\b|\biron\b"),
    ("rouge", r"\brouge\b|\bred\b"),
    ("rose", r"\brose\b|\bpink\b"),
    ("orange", r"\borange\b"),
    ("jaune", r"\bjaune\b|\byellow\b|\bvolt\b"),
    ("violet", r"\bviolet\b|\bpurple\b|\bmauve\b"),
    ("marron", r"\bmarron\b|\bbrown\b|\bmarron glace\b|\bwood\b|\bchocolat\b"),
]


def parse_colors(raw_color: str, text: str) -> list[str]:
    found: list[str] = []
    for source in (normalize(raw_color or ""), text):
        for name, pat in COLOR_PATTERNS:
            if re.search(pat, source) and name not in found:
                # "gris" générique ignoré si une nuance de gris a déjà été trouvée
                if name == "gris" and any(f.startswith("gris") or f == "anthracite" for f in found):
                    continue
                if name == "bleu" and "bleu marine" in found:
                    continue
                found.append(name)
        if found:
            break
    return found


# --------------------------------------------------------------------------- tailles
CLOTHING_SIZES = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL"]
_SIZE_ALIASES = {"2xl": "XXL", "3xl": "XXXL", "xxxl": "XXXL", "xxl": "XXL", "xl": "XL", "l": "L",
                 "m": "M", "s": "S", "xs": "XS", "xxs": "XXS", "2xs": "XXS",
                 "small": "S", "medium": "M", "large": "L"}
_SZ = r"(xxxl|3xl|xxl|2xl|xl|xxs|2xs|xs|small|medium|large|s|m|l)"


def canonical_clothing_size(token: str) -> str:
    return _SIZE_ALIASES.get(token.lower().strip(), "")


def parse_clothing_size(raw_size: str, text: str) -> str:
    if raw_size:
        m = re.search(rf"\b{_SZ}\b", raw_size.lower())
        if m:
            return canonical_clothing_size(m.group(1))
    m = re.search(rf"\b(?:taille|size|tg|t)\s*:?\s*{_SZ}\b", text)
    if m:
        return canonical_clothing_size(m.group(1))
    m = re.search(rf"\b(?:en)\s+{_SZ}\b", text)
    if m:
        return canonical_clothing_size(m.group(1))
    # Taille isolée en majuscule dans le titre d'origine non disponible ici : on cherche xs/xl…
    m = re.search(r"\b(xxxl|3xl|xxl|2xl|xl|xs|xxs)\b", text)
    if m:
        return canonical_clothing_size(m.group(1))
    return ""


def trailing_size(title_norm: str) -> str:
    """Taille isolée en fin de titre : 'jogging nike tech noir m' -> 'M'."""
    m = re.search(rf"\b{_SZ}$", title_norm.strip())
    return canonical_clothing_size(m.group(1)) if m else ""


TOP_WORDS = r"(?:veste|haut|hoodie|sweat|sweatshirt|jacket|top|zip|capuche|crewneck|windrunner)"
BOTTOM_WORDS = r"(?:pantalon|jogging|bas|short|shorts)"


def parse_piece_sizes(text: str) -> tuple[str, str]:
    """Tailles séparées haut / bas dans un ensemble : 'veste M pantalon L'."""
    top = bottom = ""
    m = re.search(rf"\b{TOP_WORDS}\s*(?:en|taille|t|size|:)?\s*:?\s*{_SZ}\b", text)
    if m:
        top = canonical_clothing_size(m.group(1))
    m = re.search(rf"\b{BOTTOM_WORDS}\s*(?:en|taille|t|size|:)?\s*:?\s*{_SZ}\b", text)
    if m:
        bottom = canonical_clothing_size(m.group(1))
    return top, bottom


def parse_shoe_size(raw_size: str, text: str, model_numbers: set[str] | None = None) -> str:
    """Pointure EU (35–50, demi-pointures). Évite de confondre avec un numéro de modèle
    (ex : 'Pegasus 40' n'est pas une pointure 40)."""
    model_numbers = model_numbers or set()

    def valid(v: str) -> bool:
        try:
            f = float(v)
        except ValueError:
            return False
        return 35 <= f <= 50 and (f * 2).is_integer()

    if raw_size:
        m = re.search(r"(\d{2}(?:[.,]5)?)", raw_size)
        if m and valid(m.group(1).replace(",", ".")):
            return m.group(1).replace(",", ".")
        m = re.search(r"\b(\d{2})\s*(1/3|2/3)\b", raw_size)
        if m:
            return f"{m.group(1)} {m.group(2)}"
    m = re.search(r"\b(?:pointure|taille|size|eu|eur|p|t)\s*:?\s*(\d{2}(?:\.5)?)\b", text)
    if m and valid(m.group(1)):
        return m.group(1)
    m = re.search(r"\b(\d{2}(?:\.5)?)\s*(?:eu|eur|fr)\b", text)
    if m and valid(m.group(1)):
        return m.group(1)
    for m in re.finditer(r"\b(\d{2}(?:\.5)?)\b", text):
        v = m.group(1)
        if v in model_numbers or not valid(v):
            continue
        return v
    return ""


# --------------------------------------------------------------------------- divers
def parse_has_box(text: str) -> bool | None:
    if re.search(r"\b(sans|pas de|no|without)\s+(la\s+)?(boite|box)\b", text):
        return False
    if re.search(r"\b(boite|box|og box|boite d origine)\b", text):
        return True
    return None


def parse_years(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"\b(20[0-2]\d)\b", text)]


def count_pieces(text: str) -> int:
    m = re.search(r"\blot\s+(?:de\s+)?(\d{1,2})\b", text) or re.search(r"\b(\d{1,2})\s+(?:pieces|articles|vetements)\b", text)
    if m:
        return max(1, int(m.group(1)))
    m = re.search(r"\bx\s?(\d)\b", text)
    if m:
        return max(1, int(m.group(1)))
    return 1
