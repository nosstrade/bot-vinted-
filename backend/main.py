"""Point d'entrée : API + dashboard + surveillance + bot Discord dans un seul processus.

Lancement : python -m backend.main
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .analyzers.price_analyzer import seed_reference_prices
from .api import routes, settings as settings_routes
from .app_settings import load_config
from .config import ROOT_DIR, get_settings
from .database import init_db, session_scope
from .logging_setup import setup_logging
from .scheduler import Monitor
from .services.notification_service import NotificationService
from .state import state

log = logging.getLogger("vinted_bot")
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


async def start_discord(notifications: NotificationService, monitor: Monitor) -> asyncio.Task | None:
    s = get_settings()
    if not s.discord_configured:
        missing = [k for k in ("DISCORD_BOT_TOKEN", "DISCORD_GUILD_ID", "DISCORD_USER_ID", "DISCORD_CHANNEL_ID")
                   if not getattr(s, k.lower())]
        log.warning("Discord non configuré (%s manquant) : alertes journalisées uniquement.", ", ".join(missing))
        return None
    from .notifications.discord_bot import VintedDiscordBot, run_bot_forever
    from .services.bot_actions import BotActions

    def attach(bot):
        state.discord = bot
        notifications.set_notifier(bot)

    bot = VintedDiscordBot(BotActions(monitor, s), s)
    attach(bot)
    return asyncio.create_task(run_bot_forever(bot, s.discord_bot_token, on_new_bot=attach), name="discord-bot")


def bootstrap() -> None:
    setup_logging()
    init_db()
    with session_scope() as s:
        n = seed_reference_prices(s)
        if n:
            log.info("%d prix de référence initiaux créés", n)
    load_config(force=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    bootstrap()
    s = get_settings()
    if not s.dashboard_password or not s.secret_key:
        log.warning("DASHBOARD_PASSWORD / SECRET_KEY manquants : le dashboard refusera les connexions.")
    notifications = NotificationService()
    monitor = Monitor(notifications)
    state.monitor, state.notifications = monitor, notifications
    discord_task = await start_discord(notifications, monitor)
    await notifications.requeue_pending()
    notifications.start()
    if app.state.autostart_monitor:
        monitor.start()
    log.info("Assistant démarré — dashboard sur http://%s:%s", s.dashboard_host, s.dashboard_port)
    try:
        yield
    finally:
        await monitor.stop()
        if notifications._worker:
            notifications._worker.cancel()
        if state.discord:
            await state.discord.close()
        if discord_task:
            discord_task.cancel()


def create_app(autostart_monitor: bool = True) -> FastAPI:
    s = get_settings()
    app = FastAPI(title="Vinted Sourcing Bot", version="1.0.0", lifespan=lifespan,
                  docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.autostart_monitor = autostart_monitor
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Ingest-Key"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return resp

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception("Erreur non gérée sur %s", request.url.path)
        return JSONResponse({"detail": "Erreur interne"}, status_code=500)

    app.include_router(routes.public)
    app.include_router(routes.router)
    app.include_router(settings_routes.router)

    if FRONTEND_DIST.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            if path.startswith("api/"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            f = (FRONTEND_DIST / path).resolve()
            if path and f.is_file() and FRONTEND_DIST.resolve() in f.parents:
                return FileResponse(f)
            return FileResponse(FRONTEND_DIST / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        async def no_front():
            return {"message": "Frontend non construit : cd frontend && npm install && npm run build",
                    "api_docs": "/api/docs"}
    return app


app = create_app()


def run():
    import uvicorn
    s = get_settings()
    uvicorn.run("backend.main:app", host=s.dashboard_host, port=s.dashboard_port, log_level=s.log_level.lower(),
                proxy_headers=False)


if __name__ == "__main__":
    run()
