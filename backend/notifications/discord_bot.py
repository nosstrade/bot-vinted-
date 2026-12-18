"""Bot Discord privé (discord.py) — un seul utilisateur autorisé.

- commandes slash enregistrées UNIQUEMENT sur DISCORD_GUILD_ID ;
- toutes les interactions passent par `OwnerOnlyTree.interaction_check` + un check par commande
  + une vérification backend dans `BotActions` ;
- les alertes sont envoyées dans DISCORD_CHANNEL_ID (vérifié comme appartenant au serveur) ;
- reconnexion automatique (discord.py) + superviseur avec backoff ;
- les limites de fréquence HTTP de Discord sont gérées par discord.py (attente sur 429),
  et le service de notifications espace les envois.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Literal

import discord
from discord import app_commands

from ..config import Settings, get_settings
from ..services.alerts import Alert
from ..services.bot_actions import BotActions
from .embeds import (CATEGORY_TITLE, build_alert_embed, build_link_view, build_list_embed,
                     build_status_embed, euro)
from .security import UnauthorizedError, is_authorized

log = logging.getLogger(__name__)
CategoryChoice = Literal["nike_running", "nike_tech", "essentials"]
HELP_TEXT = """**Commandes (réservées à toi seul)**
`/start` démarrer la surveillance · `/pause` / `/resume`
`/status` état du bot · `/stats` statistiques
`/deals` meilleures opportunités · `/nike` `/tech` `/essentials` dernières annonces
`/search <texte>` rechercher dans les annonces collectées (+ lien Vinted à ouvrir toi-même)
`/settings` paramètres actuels (modifiables dans le dashboard)
Les scores sont indicatifs : aucune garantie de revente ni d'authenticité."""


def owner_only(settings_getter=get_settings):
    async def predicate(interaction: discord.Interaction) -> bool:
        ok, _ = is_authorized(interaction.user.id if interaction.user else None, interaction.guild_id,
                              settings_getter())
        return ok
    return app_commands.check(predicate)


class OwnerOnlyTree(app_commands.CommandTree):
    def __init__(self, client, settings: Settings):
        super().__init__(client)
        self.settings = settings

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        ok, reason = is_authorized(interaction.user.id if interaction.user else None, interaction.guild_id,
                                   self.settings)
        if not ok:
            log.warning("Interaction refusée (user=%s, guild=%s) : %s",
                        getattr(interaction.user, "id", None), interaction.guild_id, reason)
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message("⛔ Accès refusé : ce bot est privé.", ephemeral=True)
            except discord.HTTPException:
                pass
        return ok

    async def on_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure) or isinstance(getattr(error, "original", None), UnauthorizedError):
            msg = "⛔ Accès refusé."
        else:
            log.exception("Erreur de commande", exc_info=error)
            msg = "❌ Une erreur est survenue (voir les logs)."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.HTTPException:
            pass


class VintedDiscordBot(discord.Client):
    def __init__(self, actions: BotActions, settings: Settings | None = None):
        intents = discord.Intents.none()
        intents.guilds = True   # aucun intent privilégié nécessaire (pas de lecture des messages)
        super().__init__(intents=intents,
                         allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True))
        self.settings = settings or get_settings()
        self.actions = actions
        self.tree = OwnerOnlyTree(self, self.settings)
        self.connection_ok = False
        self.channel_ok = False
        register_commands(self.tree, self)

    # ------------------------------------------------------------- cycle de vie
    async def setup_hook(self):
        guild = discord.Object(id=self.settings.discord_guild_id)
        self.tree.copy_global_to(guild=guild)
        self.tree.clear_commands(guild=None)
        synced = await self.tree.sync(guild=guild)
        await self.tree.sync()  # supprime d'éventuelles commandes globales résiduelles
        log.info("%d commandes slash synchronisées sur le serveur privé", len(synced))

    async def on_ready(self):
        self.connection_ok = True
        guild = self.get_guild(self.settings.discord_guild_id)
        if guild is None:
            log.error("Le bot n'est pas membre du serveur DISCORD_GUILD_ID : invite-le d'abord.")
        for g in self.guilds:
            if g.id != self.settings.discord_guild_id:
                log.warning("Le bot est présent sur un serveur non autorisé (%s) : il le quitte.", g.id)
                await g.leave()
        ch = await self._channel()
        self.channel_ok = ch is not None
        log.info("Discord connecté en tant que %s (salon d'alertes %s)", self.user,
                 "OK" if self.channel_ok else "INTROUVABLE")

    async def on_guild_join(self, guild: discord.Guild):
        if guild.id != self.settings.discord_guild_id:
            log.warning("Ajout à un serveur non autorisé (%s) : départ immédiat.", guild.id)
            await guild.leave()

    async def on_disconnect(self):
        self.connection_ok = False
        log.warning("Discord déconnecté — reconnexion automatique en cours")

    async def on_resumed(self):
        self.connection_ok = True
        log.info("Connexion Discord rétablie")

    # ------------------------------------------------------------- envoi
    def is_ready(self) -> bool:  # type: ignore[override]
        return super().is_ready() and not self.is_closed()

    async def _channel(self):
        cid = self.settings.discord_channel_id
        ch = self.get_channel(cid)
        if ch is None:
            try:
                ch = await self.fetch_channel(cid)
            except (discord.NotFound, discord.Forbidden) as exc:
                log.error("Salon DISCORD_CHANNEL_ID inaccessible : %s", exc)
                return None
        if getattr(getattr(ch, "guild", None), "id", None) != self.settings.discord_guild_id:
            log.error("Le salon d'alertes n'appartient pas au serveur autorisé : envoi refusé.")
            return None
        return ch

    async def send_alert(self, alert: Alert) -> tuple[str, str]:
        if not self.is_ready():
            try:
                await asyncio.wait_for(self.wait_until_ready(), timeout=30)
            except asyncio.TimeoutError:
                raise ConnectionError("Discord non connecté")
        ch = await self._channel()
        if ch is None:
            raise RuntimeError("Salon d'alertes introuvable ou non autorisé")
        content = f"<@{self.settings.discord_user_id}>" if alert.priority else None
        kwargs = {"embed": build_alert_embed(alert)}
        view = build_link_view(alert.listing.get("url"))
        if view:
            kwargs["view"] = view
        msg = await ch.send(content=content, allowed_mentions=discord.AllowedMentions(
            users=[discord.Object(id=self.settings.discord_user_id)], everyone=False, roles=False), **kwargs)
        return str(ch.id), str(msg.id)


def _uid(i: discord.Interaction):
    return (i.user.id if i.user else None), i.guild_id


def register_commands(tree: app_commands.CommandTree, bot: VintedDiscordBot):
    actions = bot.actions
    check = owner_only(lambda: bot.settings)

    @tree.command(name="start", description="Démarrer l'assistant de sourcing")
    @check
    async def start(i: discord.Interaction):
        st = actions.start(*_uid(i))
        await i.response.send_message("▶️ Surveillance démarrée.", embed=build_status_embed(st), ephemeral=True)

    @tree.command(name="status", description="État du bot")
    @check
    async def status(i: discord.Interaction):
        st = actions.status(*_uid(i))
        await i.response.send_message(embed=build_status_embed(st), ephemeral=True)

    @tree.command(name="pause", description="Mettre la surveillance en pause")
    @check
    async def pause(i: discord.Interaction):
        actions.pause(*_uid(i))
        await i.response.send_message("⏸️ Surveillance en pause.", ephemeral=True)

    @tree.command(name="resume", description="Reprendre la surveillance")
    @check
    async def resume(i: discord.Interaction):
        actions.resume(*_uid(i))
        await i.response.send_message("▶️ Surveillance reprise.", ephemeral=True)

    @tree.command(name="deals", description="Meilleures opportunités (7 derniers jours)")
    @app_commands.describe(categorie="Filtrer par catégorie", limite="Nombre d'annonces (max 15)")
    @check
    async def deals(i: discord.Interaction, categorie: CategoryChoice | None = None, limite: int = 10):
        items = actions.deals(*_uid(i), category=categorie, limit=limite)
        await i.response.send_message(embed=build_list_embed("🏆 Meilleures opportunités", items,
                                                             "Aucune opportunité pour le moment."), ephemeral=True)

    async def _latest(i: discord.Interaction, cat: str, limite: int):
        items = actions.latest(*_uid(i), category=cat, limit=limite)
        await i.response.send_message(embed=build_list_embed(f"🆕 Dernières annonces {CATEGORY_TITLE[cat]}", items),
                                      ephemeral=True)

    @tree.command(name="nike", description="Dernières annonces Nike Running")
    @check
    async def nike(i: discord.Interaction, limite: int = 10):
        await _latest(i, "nike_running", limite)

    @tree.command(name="tech", description="Dernières annonces Nike Tech")
    @check
    async def tech(i: discord.Interaction, limite: int = 10):
        await _latest(i, "nike_tech", limite)

    @tree.command(name="essentials", description="Dernières annonces Fear of God Essentials")
    @check
    async def essentials(i: discord.Interaction, limite: int = 10):
        await _latest(i, "essentials", limite)

    @tree.command(name="stats", description="Statistiques")
    @check
    async def stats(i: discord.Interaction, jours: int = 7):
        st = actions.stats(*_uid(i), days=max(1, min(jours, 365)))
        e = discord.Embed(title=f"📈 Statistiques ({st['period_days']} j)", color=0x22C55E)
        e.add_field(name="Analysées", value=str(st["analyzed"]))
        e.add_field(name="Annonces retenues", value=str(st["listings"]))
        e.add_field(name="Opportunités", value=f"{st['opportunities']} ({st['opportunity_rate']} %)")
        for k, n in st["per_category"].items():
            p = st["prices"].get(k)
            e.add_field(name=CATEGORY_TITLE[k], value=f"{n} annonces" + (f"\nmédiane {euro(p['median'])}" if p else ""))
        e.add_field(name="Ensembles", value=str(st["sets_detected"]))
        e.add_field(name="Baisses de prix", value=str(st["price_drops"]))
        e.add_field(name="Alertes envoyées", value=str(st["alerts"]["sent"]))
        if st["top_models"]:
            e.add_field(name="Modèles les plus vus", inline=False,
                        value="\n".join(f"{m['model']} — {m['count']}" for m in st["top_models"][:5]))
        e.set_footer(text=st["note"])
        await i.response.send_message(embed=e, ephemeral=True)

    @tree.command(name="settings", description="Paramètres actuels")
    @check
    async def settings_cmd(i: discord.Interaction):
        cfg = actions.settings_summary(*_uid(i))
        e = discord.Embed(title="⚙️ Paramètres", color=0x52525B,
                          description="Modifiables depuis le dashboard (page Paramètres).")
        m = cfg["monitoring"]
        e.add_field(name="Surveillance", value=f"{'active' if m['running'] else 'pause'} · toutes les {m['interval_seconds']} s")
        n = cfg["notifications"]
        e.add_field(name="Notifications", value=f"{'on' if n['enabled'] else 'off'} · max {n['max_per_hour']}/h · mention ≥ {n['priority_mention_score']}")
        for k, c in cfg["categories"].items():
            prices = ", ".join(f"{t} {v:.0f}€" for t, v in list(c["max_prices"].items())[:6])
            e.add_field(name=f"{'✅' if c['enabled'] else '⛔'} {CATEGORY_TITLE[k]}", inline=False,
                        value=f"Score min {c['min_score']} · tailles {', '.join(c['sizes']) or 'toutes'}\nPrix max : {prices}")
        await i.response.send_message(embed=e, ephemeral=True)

    @tree.command(name="help", description="Aide")
    @check
    async def help_cmd(i: discord.Interaction):
        await i.response.send_message(HELP_TEXT, ephemeral=True)

    @tree.command(name="search", description="Recherche manuelle dans les annonces collectées")
    @app_commands.describe(texte="Ex : vomero 5 silver", categorie="Catégorie (optionnel)")
    @check
    async def search(i: discord.Interaction, texte: str, categorie: CategoryChoice | None = None):
        res = actions.search(*_uid(i), query=texte[:100], category=categorie)
        e = build_list_embed(f"🔎 « {texte[:80]} »", res["results"], "Aucune annonce collectée ne correspond.")
        e.add_field(name="Ouvrir la recherche sur Vinted (manuellement)", value=res["vinted_link"][:1024], inline=False)
        e.set_footer(text=res["note"])
        await i.response.send_message(embed=e, ephemeral=True)


async def run_bot_forever(bot: VintedDiscordBot, token: str, on_new_bot=None):
    """Superviseur : relance le client en cas de coupure (hors erreur d'authentification)."""
    delay = 5
    while True:
        try:
            await bot.start(token, reconnect=True)
            return
        except discord.LoginFailure:
            log.error("Token Discord invalide : vérifie DISCORD_BOT_TOKEN dans .env (bot non démarré).")
            await bot.close()
            return
        except discord.PrivilegedIntentsRequired:
            log.error("Intents privilégiés requis : non attendu (le bot n'en utilise aucun).")
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.error("Bot Discord arrêté (%s) — redémarrage dans %ss", type(exc).__name__, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)
            if bot.is_closed():
                bot = VintedDiscordBot(bot.actions, bot.settings)
                if on_new_bot:
                    on_new_bot(bot)
