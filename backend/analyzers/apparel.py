"""Logique partagée Nike Tech / Essentials : type de pièce, ensembles, lots, tailles."""
from __future__ import annotations

import re

from . import text_utils as tu

SET_WORDS = (r"\b(ensemble|survetement|tracksuit|set|complet|haut et bas|haut \+ bas|"
             r"veste et pantalon|veste \+ pantalon|hoodie \+ jogging|hoodie et jogging|"
             r"sweat et jogging|sweat \+ jogging|hoodie et pantalon|hoodie \+ pantalon|"
             r"jogging complet|tenue complete|full set|twin set|co-ord|coord)\b")
TOP_PATTERNS = {
    "veste": r"\b(veste|jacket|full zip|zip|windrunner|zippe|gilet)\b",
    "hoodie": r"\b(hoodie|capuche|pull a capuche|sweat a capuche|pullover hoodie)\b",
    "sweat": r"\b(crewneck|sweatshirt|sweat|col rond|pull)\b",
    "tshirt": r"\b(t-shirt|tshirt)\b",
    "long_sleeve": r"\b(long sleeve|manches longues|manche longue)\b",
    "knit": r"\b(knit|knitwear|maille|tricot)\b",
}
BOTTOM_PATTERNS = {
    "pantalon": r"\b(pantalon|jogging|jogger|bas de survetement)\b",
    "short": r"\b(short|shorts)\b",
}


def detect_pieces(text: str) -> tuple[list[str], list[str]]:
    tops = [k for k, p in TOP_PATTERNS.items() if re.search(p, text)]
    bottoms = [k for k, p in BOTTOM_PATTERNS.items() if re.search(p, text)]
    return tops, bottoms


def classify_product(title: str, text: str) -> dict:
    """Retourne product_type, is_set, is_lot, piece_count, sizes.

    Le titre est prioritaire ; la description sert à confirmer un ensemble.
    """
    pieces = tu.count_pieces(title) if re.search(r"\blot\b|\bx ?\d\b|\bpieces\b", title) else 1
    is_lot = bool(re.search(r"\blot\b", title)) or pieces >= 3
    set_word_title = bool(re.search(SET_WORDS, title))
    tops, bottoms = detect_pieces(title)
    d_tops, d_bottoms = detect_pieces(text)
    has_top_and_bottom = bool(tops and bottoms)
    # Description du type « vendu avec le pantalon assorti » : ensemble confirmé
    desc_confirms_set = bool(re.search(r"\b(avec|et) (le |la |son |sa )?(pantalon|jogging|veste|hoodie|sweat)\b.*\b(assorti|assortie|correspondant|du meme)\b|"
                                       r"\bvendus? ensemble\b|\bles deux\b|\bles 2\b", text))
    # « jogging » seul dans le titre avec mot ensemble => ensemble
    is_set = (set_word_title or has_top_and_bottom or (desc_confirms_set and (d_tops and d_bottoms)))
    # « ensemble » mentionné mais seulement un vêtement explicite + « vendu seul » => pas un ensemble
    if re.search(r"\b(vendu seul|vendue seule|seul|seule|uniquement|only)\b", title) and not has_top_and_bottom:
        is_set = False

    if is_lot and pieces >= 3:
        ptype = "lot"
    elif is_set:
        ptype = "ensemble"
        pieces = max(pieces, 2)
    elif re.search(r"\b(1/2 zip|half zip|demi zip|quarter zip|1/4 zip)\b", title):
        ptype = "sweat"
    elif tops:
        ptype = tops[0]
        if "veste" in tops and "hoodie" in tops:
            ptype = "veste"  # full zip hoodie = veste zippée
    elif bottoms:
        ptype = bottoms[0]
    elif d_tops or d_bottoms:
        ptype = (d_tops or d_bottoms)[0]
    else:
        ptype = "autre"

    size_top, size_bottom = tu.parse_piece_sizes(text)
    if ptype == "ensemble" and bool(size_top) != bool(size_bottom):
        # « hoodie + jogging taille M » : une seule taille citée -> elle vaut pour les deux pièces
        mentioned = {tu.canonical_clothing_size(m) for m in re.findall(rf"\b{tu._SZ}\b", text)} - {""}
        if len(mentioned) == 1:
            size_top = size_bottom = size_top or size_bottom
    return {"product_type": ptype, "is_set": ptype == "ensemble", "is_lot": ptype == "lot" or is_lot,
            "piece_count": pieces, "size_top": size_top, "size_bottom": size_bottom}
