"""Analyse visuelle OPTIONNELLE, 100 % locale et gratuite (Pillow + NumPy).

Ce que fait réellement ce module :
- netteté (variance du Laplacien) -> photos floues ;
- luminosité / résolution ;
- couleurs dominantes -> comparaison avec la couleur annoncée (incohérence titre/photo) ;
- fond blanc uniforme sur l'unique photo -> possible photo « catalogue » générique.

Ce qu'il NE fait PAS : reconnaître un modèle précis ni certifier l'authenticité.
La reconnaissance de modèle s'appuie sur le texte ; un fournisseur de vision plus avancé
(modèle local type CLIP ou API) peut être branché via `VisionProvider`.
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field

import httpx
import numpy as np
from PIL import Image

log = logging.getLogger(__name__)

# Couleurs de référence (RGB) pour nommer les couleurs dominantes
REF_COLORS = {
    "noir": (20, 20, 20), "blanc": (240, 240, 240), "gris clair": (190, 190, 190),
    "gris": (128, 128, 128), "gris foncé": (70, 70, 72), "bleu marine": (25, 35, 70),
    "bleu": (40, 90, 190), "beige": (210, 190, 160), "kaki": (110, 110, 70), "vert": (40, 130, 60),
    "bordeaux": (110, 20, 40), "rouge": (200, 30, 30), "rose": (230, 150, 180), "orange": (240, 130, 30),
    "jaune": (240, 220, 50), "violet": (120, 60, 160), "marron": (100, 65, 40),
}
# Couleurs considérées compatibles (une nuance de gris reste « gris »)
COLOR_FAMILIES = {
    "gris": {"gris", "gris clair", "gris foncé", "gris chiné", "anthracite", "argent", "blanc", "noir"},
    "bleu": {"bleu", "bleu marine"}, "beige": {"beige", "marron", "blanc", "kaki"},
    "vert": {"vert", "kaki"}, "rouge": {"rouge", "bordeaux", "rose"},
}


def family(c: str) -> str:
    for fam, members in COLOR_FAMILIES.items():
        if c in members:
            return fam
    return c


@dataclass
class ImageReport:
    analyzed: int = 0
    blurry: int = 0
    sharpness: list[float] = field(default_factory=list)
    dominant_colors: list[str] = field(default_factory=list)
    generic_photo_suspected: bool = False
    color_mismatch: bool = False
    quality: float = 0.5   # 0..1
    confidence: str = "faible"   # élevée | moyenne | faible
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def nearest_color(rgb) -> str:
    r = np.array(rgb, dtype=float)
    return min(REF_COLORS, key=lambda k: float(np.sum((np.array(REF_COLORS[k]) - r) ** 2)))


def analyze_image(img: Image.Image) -> dict:
    img = img.convert("RGB")
    img.thumbnail((512, 512))
    arr = np.asarray(img, dtype=float)
    gray = arr.mean(axis=2)
    # Laplacien discret
    lap = (-4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:])
    sharp = float(lap.var())
    # Couleurs dominantes sur la zone centrale (le produit est souvent au centre)
    h, w = gray.shape
    center = img.crop((w // 5, h // 5, w - w // 5, h - h // 5)).quantize(colors=4, method=Image.Quantize.MEDIANCUT)
    palette = center.getpalette()[: 4 * 3]
    counts = sorted(center.getcolors() or [], reverse=True)
    dominant = []
    for count, idx in counts:
        name = nearest_color(palette[idx * 3: idx * 3 + 3])
        if name not in dominant:
            dominant.append(name)
    # Fond blanc uniforme sur les bords => photo studio/catalogue
    border = np.concatenate([arr[:5].reshape(-1, 3), arr[-5:].reshape(-1, 3),
                             arr[:, :5].reshape(-1, 3), arr[:, -5:].reshape(-1, 3)])
    white_ratio = float(np.mean(np.all(border > 235, axis=1)))
    return {"sharpness": round(sharp, 1), "dominant": dominant[:3], "white_border": round(white_ratio, 2),
            "size": img.size, "brightness": round(float(gray.mean()), 1)}


BLUR_THRESHOLD = 60.0


class VisionProvider:
    """Point d'extension : un fournisseur plus avancé peut surcharger `describe`."""
    name = "local"

    async def describe(self, images: list[Image.Image]) -> dict:
        return {}


async def _download(client: httpx.AsyncClient, url: str) -> Image.Image | None:
    try:
        r = await client.get(url, timeout=10)
        r.raise_for_status()
        if len(r.content) > 8_000_000:
            return None
        return Image.open(io.BytesIO(r.content))
    except Exception as exc:  # réseau, format…
        log.debug("Image non analysable %s : %s", url, exc)
        return None


def build_report(results: list[dict], announced_colors: list[str], photo_count: int) -> ImageReport:
    rep = ImageReport(analyzed=len(results))
    if not results:
        rep.notes.append("Aucune photo analysée")
        rep.quality = min(1.0, 0.25 + 0.15 * photo_count)  # estimation sur le nombre de photos
        return rep
    rep.sharpness = [r["sharpness"] for r in results]
    rep.blurry = sum(1 for r in results if r["sharpness"] < BLUR_THRESHOLD)
    for r in results:
        for c in r["dominant"]:
            if c not in rep.dominant_colors:
                rep.dominant_colors.append(c)
    if rep.blurry:
        rep.notes.append(f"{rep.blurry} photo(s) floue(s)")
    if photo_count <= 1 and results[0]["white_border"] > 0.9:
        rep.generic_photo_suspected = True
        rep.notes.append("Photo unique sur fond blanc uniforme : possible photo catalogue")
    if announced_colors:
        fams = {family(c) for c in rep.dominant_colors[:4]}
        if not any(family(c) in fams for c in announced_colors):
            rep.color_mismatch = True
            rep.notes.append(f"Couleur annoncée ({', '.join(announced_colors)}) non retrouvée sur les photos "
                             f"({', '.join(rep.dominant_colors[:3])})")
    sharp_ratio = 1 - rep.blurry / len(results)
    rep.quality = round(min(1.0, 0.3 * sharp_ratio + 0.1 * min(photo_count, 5) + 0.2 * (not rep.generic_photo_suspected)), 2)
    rep.confidence = "élevée" if len(results) >= 3 else "moyenne" if len(results) == 2 else "faible"
    return rep


async def analyze_photos(urls: list[str], announced_colors: list[str], max_photos: int = 4,
                         client: httpx.AsyncClient | None = None) -> ImageReport:
    own = client is None
    client = client or httpx.AsyncClient(follow_redirects=True, headers={"User-Agent": "personal-sourcing-assistant"})
    try:
        results = []
        for url in urls[:max_photos]:
            img = None
            if url.startswith(("http://", "https://")):
                img = await _download(client, url)
            else:
                try:
                    img = Image.open(url)
                except Exception:
                    img = None
            if img is not None:
                try:
                    results.append(analyze_image(img))
                except Exception as exc:
                    log.debug("Analyse image échouée : %s", exc)
        return build_report(results, announced_colors, len(urls))
    finally:
        if own:
            await client.aclose()


def photo_quality_without_download(photo_count: int) -> ImageReport:
    rep = build_report([], [], photo_count)
    rep.notes = [f"{photo_count} photo(s) — analyse visuelle désactivée"]
    return rep
