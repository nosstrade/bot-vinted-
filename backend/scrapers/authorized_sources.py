"""Sources de données AUTORISÉES.

1. `FileImportSource`  : dépose des fichiers JSON/CSV dans data/inbox/ (export, saisie, autre outil
   autorisé). Les fichiers traités sont déplacés dans data/processed/.
2. `HttpJsonSource`    : flux JSON d'un fournisseur que tu as le droit d'utiliser (URL + token).
3. `ManualQueueSource` : annonces envoyées via le dashboard (formulaire / capture d'une annonce
   ouverte dans ton navigateur) ou via POST /api/ingest.
4. `DemoSource`        : jeu de données de démonstration (data/samples/) — clairement étiqueté.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import shutil
from datetime import datetime
from pathlib import Path

import httpx

from ..config import ROOT_DIR, get_settings
from .base_scraper import BaseSource, RawListing
from .vinted_client import from_record

log = logging.getLogger(__name__)


def parse_payload(content: bytes | str, filename: str = "data.json", source: str = "vinted") -> tuple[list[RawListing], list[str]]:
    """Parse un JSON (liste ou {"items": [...]}) ou un CSV. Retourne (annonces, erreurs)."""
    text = content.decode("utf-8-sig") if isinstance(content, bytes) else content
    if filename.lower().endswith(".csv"):
        records = list(csv.DictReader(io.StringIO(text)))
    else:
        data = json.loads(text)
        records = data.get("items", data.get("listings", [data])) if isinstance(data, dict) else data
    out, errors = [], []
    for i, rec in enumerate(records):
        try:
            out.append(from_record(rec, source=source))
        except Exception as exc:
            errors.append(f"ligne {i + 1}: {exc}")
    return out, errors


class FileImportSource(BaseSource):
    name = "file_import"
    description = "Fichiers JSON/CSV déposés dans data/inbox/"

    def __init__(self, inbox: Path | None = None, processed: Path | None = None):
        d = get_settings().data_dir
        self.inbox = inbox or d / "inbox"
        self.processed = processed or d / "processed"

    def is_configured(self) -> bool:
        return True

    async def fetch(self, limit: int = 200) -> list[RawListing]:
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.processed.mkdir(parents=True, exist_ok=True)
        items: list[RawListing] = []
        for path in sorted(self.inbox.iterdir()):
            if path.suffix.lower() not in (".json", ".csv") or len(items) >= limit:
                continue
            try:
                parsed, errors = parse_payload(path.read_bytes(), path.name)
                items.extend(parsed)
                for e in errors:
                    log.warning("%s : %s", path.name, e)
                dest = self.processed / f"{datetime.now():%Y%m%d_%H%M%S}_{path.name}"
                shutil.move(str(path), dest)
                log.info("Import %s : %d annonces (%d erreurs)", path.name, len(parsed), len(errors))
            except Exception as exc:
                log.error("Fichier %s illisible : %s", path.name, exc)
                shutil.move(str(path), self.processed / f"ERREUR_{path.name}")
        return items[:limit]


class HttpJsonSource(BaseSource):
    name = "authorized_feed"
    description = "Flux JSON d'un fournisseur autorisé (AUTHORIZED_FEED_URL)"

    def __init__(self, url: str | None = None, token: str | None = None,
                 transport: httpx.AsyncBaseTransport | None = None):
        s = get_settings()
        self.url = url if url is not None else s.authorized_feed_url
        self.token = token if token is not None else s.authorized_feed_token
        self.transport = transport

    def is_configured(self) -> bool:
        return bool(self.url)

    async def fetch(self, limit: int = 200) -> list[RawListing]:
        if not self.is_configured():
            return []
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        async with httpx.AsyncClient(timeout=20, transport=self.transport) as client:
            r = await client.get(self.url, headers=headers)
            if r.status_code == 429:
                log.warning("Flux autorisé : limite de fréquence atteinte (429), nouvel essai au prochain cycle")
                return []
            r.raise_for_status()
            items, errors = parse_payload(r.text, "feed.json", source="vinted")
            for e in errors:
                log.warning("Flux autorisé : %s", e)
            return items[:limit]


class ManualQueueSource(BaseSource):
    name = "manual"
    description = "Annonces ajoutées via le dashboard ou POST /api/ingest"

    def __init__(self):
        self.queue: asyncio.Queue[RawListing] = asyncio.Queue()

    def is_configured(self) -> bool:
        return True

    def push(self, items: list[RawListing]):
        for it in items:
            self.queue.put_nowait(it)

    async def fetch(self, limit: int = 200) -> list[RawListing]:
        out = []
        while not self.queue.empty() and len(out) < limit:
            out.append(self.queue.get_nowait())
        return out


class DemoSource(BaseSource):
    name = "demo"
    description = "Jeu de données de démonstration (data/samples/sample_listings.json)"

    def __init__(self, path: Path | None = None):
        self.path = path or ROOT_DIR / "data" / "samples" / "sample_listings.json"
        self._done = False

    def is_configured(self) -> bool:
        return self.path.exists()

    async def fetch(self, limit: int = 200) -> list[RawListing]:
        if self._done or not self.is_configured():
            return []
        self._done = True
        items, _ = parse_payload(self.path.read_bytes(), self.path.name, source="demo")
        return items[:limit]
