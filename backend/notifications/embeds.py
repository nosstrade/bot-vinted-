"""Construction des embeds Discord (fonctions pures, testables sans connexion)."""
from __future__ import annotations

from datetime import datetime

import discord

from ..analyzers.authenticity_analyzer import RISK_LABELS
from ..services.alerts import Alert

GREEN, LIME, BLUE, ORANGE, RED, GREY = 0x22C55E, 0x84CC16, 0x3B82F6, 0xF59E0B, 0xEF4444, 0x52525B
CATEGORY_EMOJI = {"nike_running": "👟", "nike_tech": "🧥", "essentials": "🖤"}
CATEGORY_TITLE = {"nike_running": "NIKE RUNNING", "nike_tech": "NIKE TECH", "essentials": "ESSENTIALS"}


def euro(v: float | None) -> str:
    if v is None:
        return "—"
    return f"{v:,.0f} €".replace(",", " ") if float(v).is_integer() else f"{v:,.2f} €".replace(",", " ").replace(".", ",")


def color_for(alert: Alert) -> int:
    l = alert.listing
    if l.get("risk_level") == "high" or alert.alert_type == "verify":
        return RED
    if alert.alert_type == "price_drop":
        return BLUE
    if l.get("risk_level") == "verify":
        return ORANGE
    return GREEN if l.get("score", 0) >= 75 else LIME


def score_bar(score: int) -> str:
    filled = round(score / 10)
    return "█" * filled + "░" * (10 - filled)


def build_alert_embed(alert: Alert) -> discord.Embed:
    l = alert.listing
    cat = l.get("category", "")
    title = f"{alert.emoji} {alert.headline} — {CATEGORY_TITLE.get(cat, cat.upper())}"
    e = discord.Embed(title=title[:256], url=l.get("url") or None, color=color_for(alert),
                      description=f"**{l.get('model_name') or l.get('title')}**\n{(l.get('title') or '')[:200]}")
    is_shoe = cat == "nike_running"
    if alert.alert_type == "price_drop" and alert.old_price:
        pct = (alert.old_price - l["price"]) / alert.old_price * 100
        e.add_field(name="Prix", value=f"~~{euro(alert.old_price)}~~ → **{euro(l['price'])}** (−{pct:.0f} %)")
    else:
        e.add_field(name="Prix", value=f"**{euro(l.get('price'))}**")
    e.add_field(name="Prix comparable", value=euro(l.get("comparable_median")))
    gap = l.get("price_gap_pct")
    e.add_field(name="Écart estimé", value=f"{gap:+.0f} %" if gap is not None else "—")
    if is_shoe:
        e.add_field(name="Pointure", value=l.get("size") or "—")
        if l.get("generation"):
            e.add_field(name="Génération", value=l["generation"])
        e.add_field(name="Boîte", value={True: "Oui", False: "Non"}.get(l.get("has_box"), "—"))
    else:
        e.add_field(name="Produit", value=l.get("product_type_label") or "—")
        sz = l.get("size") or "—"
        if l.get("is_set") and (l.get("size_top") or l.get("size_bottom")):
            sz = f"Haut {l.get('size_top') or '?'} · Bas {l.get('size_bottom') or '?'}"
        e.add_field(name="Taille", value=sz)
        e.add_field(name="Ensemble complet", value="✅ OUI" if l.get("is_set") else "Non")
        if l.get("generation"):
            e.add_field(name="Génération / collection", value=l["generation"])
    e.add_field(name="Couleur", value=l.get("color") or "—")
    e.add_field(name="État", value=l.get("condition_label") or "Non précisé")
    score = int(l.get("score", 0))
    e.add_field(name="Score", value=f"**{score}/100** · {l.get('score_label', '')}\n`{score_bar(score)}`", inline=False)
    risk = l.get("risk_level", "low")
    signals = l.get("risk_signals") or []
    risk_txt = RISK_LABELS.get(risk, risk)
    if signals and risk != "low":
        risk_txt += "\n" + "\n".join(f"• {s['explanation']}" for s in signals[:3])
    e.add_field(name="Risque", value=risk_txt[:1024], inline=False)
    src = l.get("comparable_source") or ""
    if src:
        e.add_field(name="Base de comparaison",
                    value=f"{src}" + (f" — {l['comparable_count']} annonce(s)" if l.get("comparable_count") else ""),
                    inline=False)
    if l.get("photo"):
        e.set_image(url=l["photo"])
    pub = l.get("published_at") or l.get("first_seen")
    if pub:
        try:
            e.timestamp = datetime.fromisoformat(pub)
        except ValueError:
            pass
    e.set_footer(text=f"{CATEGORY_EMOJI.get(cat, '')} {l.get('category_label', '')} · score indicatif, "
                      "aucune garantie de revente · publication")
    return e


def build_link_view(url: str | None) -> discord.ui.View | None:
    if not url or not url.startswith("https://"):
        return None
    view = discord.ui.View(timeout=None)
    view.add_item(discord.ui.Button(label="VOIR L'ANNONCE", style=discord.ButtonStyle.link, url=url, emoji="🔗"))
    return view


def build_list_embed(title: str, items: list[dict], empty: str = "Aucune annonce.") -> discord.Embed:
    e = discord.Embed(title=title[:256], color=GREY)
    if not items:
        e.description = empty
        return e
    lines = []
    for l in items[:15]:
        gap = f" ({l['price_gap_pct']:+.0f} %)" if l.get("price_gap_pct") is not None else ""
        size = f" · {l['size']}" if l.get("size") else ""
        flag = " 🧩" if l.get("is_set") else ""
        risk = " ⚠️" if l.get("risk_level") in ("verify", "high") else ""
        name = (l.get("model_name") or l.get("title") or "")[:60]
        link = f"[{name}]({l['url']})" if l.get("url") else name
        lines.append(f"**{l.get('score', 0)}** · {link} · {euro(l.get('price'))}{gap}{size}{flag}{risk}")
    e.description = "\n".join(lines)[:4000]
    return e


def build_status_embed(st: dict, discord_ok: bool = True) -> discord.Embed:
    e = discord.Embed(title="📊 État de l'assistant", color=GREEN if st.get("running") else ORANGE)
    e.add_field(name="Surveillance", value="▶️ Active" if st.get("running") else "⏸️ En pause")
    e.add_field(name="Fréquence", value=f"{st.get('interval_seconds')} s")
    e.add_field(name="Dernier cycle", value=st.get("last_run") or "—")
    cats = st.get("categories", {})
    e.add_field(name="Catégories", value="\n".join(f"{'✅' if v else '⛔'} {CATEGORY_TITLE.get(k, k)}" for k, v in cats.items()) or "—")
    srcs = st.get("sources", [])
    e.add_field(name="Sources", value="\n".join(f"{'✅' if s['configured'] else '⚪'} {s['name']}" for s in srcs) or "—")
    e.add_field(name="Annonces en base", value=str(st.get("total_listings", "—")))
    if st.get("last_error"):
        e.add_field(name="Dernière erreur", value=st["last_error"][:500], inline=False)
    return e
