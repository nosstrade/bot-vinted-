"""Contrôle d'accès Discord : UN SEUL utilisateur autorisé (DISCORD_USER_ID) sur UN serveur.

Ce contrôle est appliqué à trois niveaux :
1. `OwnerOnlyTree.interaction_check` : toute interaction (commande, bouton) est filtrée ;
2. un `app_commands.check` sur chaque commande ;
3. côté backend, chaque action appelle `assert_owner()` avant d'agir.
Un salon privé seul n'est PAS considéré comme suffisant.
"""
from __future__ import annotations

import logging

from ..config import Settings, get_settings

log = logging.getLogger(__name__)


class UnauthorizedError(PermissionError):
    pass


def is_authorized(user_id: int | None, guild_id: int | None, settings: Settings | None = None) -> tuple[bool, str]:
    s = settings or get_settings()
    if not s.discord_user_id:
        return False, "DISCORD_USER_ID non configuré : toutes les commandes sont refusées"
    if user_id is None or int(user_id) != int(s.discord_user_id):
        return False, "utilisateur non autorisé"
    if not s.discord_guild_id:
        return False, "DISCORD_GUILD_ID non configuré"
    if guild_id is None:
        return False, "commandes refusées en message privé"
    if int(guild_id) != int(s.discord_guild_id):
        return False, "serveur non autorisé"
    return True, "ok"


def assert_owner(user_id: int | None, guild_id: int | None, settings: Settings | None = None) -> None:
    ok, reason = is_authorized(user_id, guild_id, settings)
    if not ok:
        log.warning("Accès Discord refusé (user=%s, guild=%s) : %s", user_id, guild_id, reason)
        raise UnauthorizedError(reason)
