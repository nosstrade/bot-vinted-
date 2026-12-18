"""Mots-clés de recherche et leurs variantes (sans espace, sans accents, fautes, abréviations, coloris).

Usages :
- générer des liens de recherche Vinted à ouvrir/sauvegarder manuellement (aucune requête automatique) ;
- documenter le vocabulaire reconnu par les analyseurs (qui corrigent les mêmes fautes).
"""
from __future__ import annotations

from ..analyzers.text_utils import strip_accents

DEFAULT_KEYWORDS: dict[str, list[str]] = {
    "nike_running": ["Nike Running", "Nike Run", "Nike Vomero", "Vomero 5", "Vomero Silver", "Nike Vomero 18",
                     "Nike Vomero Plus", "Nike Pegasus", "Nike Pegasus Turbo", "Nike Alphafly", "Nike Vaporfly",
                     "Nike Streakfly", "Nike Zoom Fly", "Nike Invincible", "Nike Structure", "Nike Free Run",
                     "Nike P-6000", "Nike Initiator", "Nike V2K Run", "Nike Running Homme", "Nike Running Femme",
                     "Nike Running Vintage", "Nike Running Old School", "Nike running rétro"],
    "nike_tech": ["Nike Tech", "Nike Tech Fleece", "Nike Tech Ensemble", "Nike Tech Jogging", "Nike Tech Homme",
                  "Nike Tech Femme", "Nike Tech Hoodie", "Nike Tech Pants", "Nike Tech Jacket",
                  "Nike Tech Windrunner", "Nike Tech Full Zip", "Nike Tech Vintage", "Nike Tech Old Season",
                  "Nike Tech Tracksuit", "Survêtement Nike Tech", "Nike Tech 1/2 Zip"],
    "essentials": ["Fear of God Essentials", "Essentials FOG", "FOG Essentials", "Essentials Hoodie",
                   "Essentials Tracksuit", "Essentials Jogging", "Essentials Ensemble", "Essentials Sweat",
                   "Essentials Pants", "Essentials 1977", "Fear Of God Set", "Essentials Crewneck",
                   "Essentials Shorts", "Essentials T-shirt"],
}

TYPO_MAP = {
    "vomero": ["vomeros", "vomer", "vommero"], "pegasus": ["pegasu", "pegazus", "pegasis"],
    "alphafly": ["alpha fly", "alfafly", "alphaflye"], "vaporfly": ["vapor fly", "vaporfli", "vapourfly"],
    "streakfly": ["streak fly", "streakfli"], "fleece": ["flece", "fleec", "fleace"], "tech": ["tek", "teck"],
    "essentials": ["essential", "esentials", "essentiel", "essentails"], "fear of god": ["fog", "fear god"],
    "hoodie": ["hoody", "hoodi"], "jogging": ["joging", "jogg"], "running": ["runing", "runnig"],
    "ensemble": ["ensembl", "ensemle"], "survêtement": ["survet", "survetement"],
}
COLORWAYS = {
    "nike_running": ["silver", "argent", "noir", "blanc", "gris"],
    "nike_tech": ["noir", "gris", "anthracite", "bleu marine", "beige", "kaki"],
    "essentials": ["taupe", "oatmeal", "noir", "gris", "beige", "moss"],
}


def variants(keyword: str, max_variants: int = 8) -> list[str]:
    base = keyword.strip()
    low = base.lower()
    out: list[str] = [base]

    def add(v: str):
        v = " ".join(v.split())
        if v and v.lower() not in {o.lower() for o in out}:
            out.append(v)

    add(strip_accents(low))
    add(low.replace(" ", ""))
    for word, typos in TYPO_MAP.items():
        if word in strip_accents(low) or word in low:
            for t in typos:
                add(strip_accents(low).replace(strip_accents(word), t))
    if low.startswith("nike "):
        add(low[5:])
    return out[:max_variants]


def all_queries(category: str, keywords: list[str] | None = None, with_colors: bool = False) -> list[str]:
    kws = keywords or DEFAULT_KEYWORDS.get(category, [])
    qs: list[str] = []
    for kw in kws:
        for v in variants(kw, 4):
            if v.lower() not in {q.lower() for q in qs}:
                qs.append(v)
    if with_colors:
        for kw in kws[:3]:
            for c in COLORWAYS.get(category, []):
                qs.append(f"{kw} {c}")
    return qs
