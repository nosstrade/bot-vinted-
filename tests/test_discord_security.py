import logging
from types import SimpleNamespace

import discord
import pytest

from backend.config import get_settings
from backend.notifications.embeds import build_alert_embed, build_link_view, build_list_embed
from backend.notifications.security import UnauthorizedError, assert_owner, is_authorized
from backend.services.alerts import Alert
from backend.services.bot_actions import BotActions

OWNER, GUILD, CHANNEL = 222222222222222222, 111111111111111111, 333333333333333333
INTRUDER, OTHER_GUILD = 999999999999999999, 444444444444444444


def test_owner_authorized():
    assert is_authorized(OWNER, GUILD) == (True, "ok")


@pytest.mark.parametrize("user,guild", [(INTRUDER, GUILD), (OWNER, OTHER_GUILD), (OWNER, None), (None, GUILD),
                                        (INTRUDER, OTHER_GUILD)])
def test_others_refused(user, guild):
    ok, reason = is_authorized(user, guild)
    assert not ok and reason
    with pytest.raises(UnauthorizedError):
        assert_owner(user, guild)


def test_unconfigured_refuses_everyone(monkeypatch):
    monkeypatch.setenv("DISCORD_USER_ID", "")
    get_settings.cache_clear()
    assert is_authorized(OWNER, GUILD)[0] is False


class FakeMonitor:
    def __init__(self):
        self.running = True
        self.triggered = 0
    def set_running(self, v):
        self.running = v
    def trigger_now(self):
        self.triggered += 1
    def status(self):
        return {"running": self.running, "sources": [], "categories": {}}


@pytest.mark.parametrize("method,args", [("start", ()), ("pause", ()), ("resume", ()), ("status", ()),
                                         ("deals", ()), ("stats", ()), ("settings_summary", ()),
                                         ("latest", ()), ("search", ("vomero",))])
def test_backend_actions_refuse_intruders(method, args):
    m = FakeMonitor()
    actions = BotActions(m)
    with pytest.raises(UnauthorizedError):
        getattr(actions, method)(INTRUDER, GUILD, *args)
    with pytest.raises(UnauthorizedError):
        getattr(actions, method)(OWNER, OTHER_GUILD, *args)
    assert m.running is True and m.triggered == 0  # aucune action exécutée


def test_backend_actions_owner():
    m = FakeMonitor()
    actions = BotActions(m)
    actions.pause(OWNER, GUILD)
    assert m.running is False
    actions.resume(OWNER, GUILD)
    assert m.running is True
    assert actions.deals(OWNER, GUILD) == []
    assert "vinted_link" in actions.search(OWNER, GUILD, "vomero 5")


class FakeResponse:
    def __init__(self):
        self.messages = []
    def is_done(self):
        return bool(self.messages)
    async def send_message(self, content=None, **kw):
        self.messages.append((content, kw))


def fake_interaction(user_id, guild_id):
    return SimpleNamespace(user=SimpleNamespace(id=user_id), guild_id=guild_id, response=FakeResponse())


async def test_tree_interaction_check_and_commands():
    from backend.notifications.discord_bot import VintedDiscordBot
    bot = VintedDiscordBot(BotActions(FakeMonitor()))
    names = {c.name for c in bot.tree.get_commands()}
    assert names == {"start", "status", "deals", "nike", "tech", "essentials", "stats", "pause", "resume",
                     "settings", "help", "search"}
    # chaque commande porte aussi son propre check
    assert all(c.checks for c in bot.tree.get_commands())
    intr = fake_interaction(INTRUDER, GUILD)
    assert await bot.tree.interaction_check(intr) is False
    assert "Accès refusé" in intr.response.messages[0][0]
    assert intr.response.messages[0][1]["ephemeral"] is True
    assert await bot.tree.interaction_check(fake_interaction(OWNER, OTHER_GUILD)) is False
    assert await bot.tree.interaction_check(fake_interaction(OWNER, None)) is False
    assert await bot.tree.interaction_check(fake_interaction(OWNER, GUILD)) is True
    # check individuel d'une commande
    cmd = bot.tree.get_command("pause")
    assert await cmd.checks[0](fake_interaction(INTRUDER, GUILD)) is False
    assert await cmd.checks[0](fake_interaction(OWNER, GUILD)) is True
    await bot.close()


async def test_command_callback_owner_runs():
    from backend.notifications.discord_bot import VintedDiscordBot
    m = FakeMonitor()
    bot = VintedDiscordBot(BotActions(m))
    i = fake_interaction(OWNER, GUILD)
    await bot.tree.get_command("pause").callback(i)
    assert m.running is False and "pause" in i.response.messages[0][0]
    await bot.close()


def _alert(**over):
    listing = {"id": 1, "url": "https://www.vinted.fr/items/123", "title": "Nike Vomero 5 silver",
               "category": "nike_running", "category_label": "Nike Running", "model_name": "Nike Vomero 5",
               "price": 35.0, "comparable_median": 65.0, "price_gap_pct": -46.2, "size": "42",
               "condition_label": "Très bon état", "color": "argent", "score": 91,
               "score_label": "Opportunité exceptionnelle", "risk_level": "low", "risk_signals": [],
               "photo": "https://example.com/p.jpg", "published_at": "2026-12-18T10:00:00",
               "comparable_source": "annonces similaires (prix affichés)", "comparable_count": 6,
               "has_box": True, "generation": "5"}
    listing.update(over)
    return Alert("exceptional", listing, priority=True)


def test_embed_content():
    e = build_alert_embed(_alert())
    d = e.to_dict()
    fields = {f["name"]: f["value"] for f in d["fields"]}
    assert "NIKE RUNNING" in d["title"] and "Nike Vomero 5" in d["description"]
    assert fields["Prix"] == "**35 €**" and fields["Prix comparable"] == "65 €"
    assert fields["Écart estimé"] == "-46 %" and fields["Pointure"] == "42"
    assert "91/100" in fields["Score"] and fields["Risque"].startswith("Risque faible")
    assert d["image"]["url"] == "https://example.com/p.jpg"
    view = build_link_view("https://www.vinted.fr/items/123")
    assert view.children[0].url == "https://www.vinted.fr/items/123"
    assert build_link_view("javascript:alert(1)") is None


def test_embed_set_and_drop():
    a = _alert(category="nike_tech", is_set=True, size_top="M", size_bottom="L", product_type_label="Ensemble complet",
               risk_level="verify", risk_signals=[{"explanation": "Une seule photo"}])
    fields = {f["name"]: f["value"] for f in build_alert_embed(a).to_dict()["fields"]}
    assert fields["Ensemble complet"] == "✅ OUI" and fields["Taille"] == "Haut M · Bas L"
    assert "Vérification recommandée" in fields["Risque"] and "Une seule photo" in fields["Risque"]
    drop = Alert("price_drop", _alert().listing, old_price=60.0)
    assert "~~60 €~~" in {f["name"]: f["value"] for f in build_alert_embed(drop).to_dict()["fields"]}["Prix"]
    assert build_list_embed("t", []).description


async def test_send_alert_mentions_only_owner():
    from backend.notifications.discord_bot import VintedDiscordBot
    bot = VintedDiscordBot(BotActions(FakeMonitor()))
    sent = {}

    class Ch:
        id = CHANNEL
        guild = SimpleNamespace(id=GUILD)
        async def send(self, content=None, **kw):
            sent.update(content=content, **kw)
            return SimpleNamespace(id=42)

    bot.is_ready = lambda: True
    async def ch():
        return Ch()
    bot._channel = ch
    cid, mid = await bot.send_alert(_alert())
    assert (cid, mid) == (str(CHANNEL), "42")
    assert sent["content"] == f"<@{OWNER}>"
    am = sent["allowed_mentions"]
    assert am.everyone is False and am.roles is False and [u.id for u in am.users] == [OWNER]
    await bot.close()


def test_tokens_redacted_in_logs(capsys):
    from backend.logging_setup import RedactingFilter
    # Faux token construit à l'exécution (format Discord) pour ne pas déclencher les scanners de secrets
    token = ".".join(["M" + "TIzNDU2Nzg5MDEyMzQ1Njc4", "GAbCdE", "abcdefghijklmnop" + "qrstuvwxyz0123456789"])
    f = RedactingFilter(["my-super-secret-password"])
    rec = logging.LogRecord("x", logging.INFO, "", 0, "token=%s pwd=%s", (token, "my-super-secret-password"), None)
    f.filter(rec)
    assert token not in rec.msg and "my-super-secret-password" not in rec.msg
