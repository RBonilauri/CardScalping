"""Cycle de surveillance : interroge les sources, filtre, détecte, publie. Boucle toutes les ~60 s."""
from __future__ import annotations

import asyncio
import logging
import os
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from .detection import detect
from .filters import FilterRules, is_sealed_tcg, load_rules
from .health import HealthTracker
from .http import SiteError, make_client
from .models import Event, ProductSnapshot
from collections.abc import Callable, Mapping

from .firebase_publisher import FirebaseGateway, FirestorePublisher
from .publisher import ConsolePublisher, Publisher
from .sources import SOURCES, Source
from .state import StateStore

log = logging.getLogger("cardscalping")

SOURCE_TIMEOUT_S = 45
LOOP_INTERVAL_S = 60
LOOP_JITTER_S = 5
DEFAULT_FILTERS = Path(__file__).resolve().parent.parent / "config" / "filters.toml"


@dataclass
class Settings:
    priority_keywords: list[str]
    enabled_sites: set[str] | None = None  # None = tous

    def is_enabled(self, source_id: str) -> bool:
        if self.enabled_sites is None:
            return True
        # "leclerc" active tous les magasins "leclerc:<magasin>".
        return source_id in self.enabled_sites or source_id.split(":", 1)[0] in self.enabled_sites


async def _fetch(source: Source, client: httpx.AsyncClient | None) -> list[ProductSnapshot]:
    return await asyncio.wait_for(source.fetch(client), timeout=SOURCE_TIMEOUT_S)


async def run_cycle(
    sources: Sequence[Source],
    client: httpx.AsyncClient | None,
    store: StateStore,
    health: HealthTracker,
    rules: FilterRules,
    publisher: Publisher,
    settings: Settings,
    now: datetime,
) -> list[Event]:
    active = [s for s in sources if settings.is_enabled(s.id) and health.can_run(s.id, now)]
    results = await asyncio.gather(*(_fetch(s, client) for s in active), return_exceptions=True)

    events: list[Event] = []
    for source, result in zip(active, results, strict=True):
        if isinstance(result, BaseException) and not isinstance(result, Exception):
            raise result  # CancelledError, KeyboardInterrupt… : ne pas avaler
        if isinstance(result, Exception):
            _fail(source.id, result, health, now, events)
            continue
        snapshots = [s for s in result if is_sealed_tcg(s.title, rules, s.category)]
        if not snapshots:
            if store.count_for_site(source.id) > 0:
                # Mise en page cassée / listing vide : ne pas faire passer tout le catalogue en rupture.
                _fail(source.id, SiteError("listing vide"), health, now, events)
                continue
            if not store.is_seeded(source.id):
                # Pas d'amorçage sur une liste vide, sinon le 1er vrai listing déclencherait une avalanche de NEW.
                health.record_success(source.id, now)
                continue
        complete = getattr(source, "listing_is_complete", True)
        events.extend(detect(store, source.id, snapshots, now, settings.priority_keywords, complete))
        health.record_success(source.id, now)

    if events:
        await publisher.publish(events)
    return events


def _fail(site_id: str, error: Exception, health: HealthTracker, now: datetime, events: list[Event]) -> None:
    if isinstance(error, TimeoutError):
        error = SiteError(f"délai dépassé ({SOURCE_TIMEOUT_S} s)")
    log.warning("source %s en échec : %r", site_id, error)
    down = health.record_failure(site_id, error, now)
    if down is not None:
        events.append(down)


def _settings_from_env() -> Settings:
    raw = os.environ.get("CARDSCALPING_PRIORITY", "")
    return Settings(priority_keywords=[k.strip() for k in raw.split(",") if k.strip()])


def _admin_gateway(key_path: str) -> FirebaseGateway:
    from .firebase_admin_gateway import AdminGateway  # import tardif : lib optionnelle

    return AdminGateway(key_path)


def make_publisher(
    env: Mapping[str, str],
    gateway_factory: Callable[[str], FirebaseGateway] = _admin_gateway,
) -> Publisher:
    kind = env.get("CARDSCALPING_PUBLISHER", "console")
    if kind == "console":
        return ConsolePublisher()
    if kind == "firebase":
        key = env.get("CARDSCALPING_FIREBASE_KEY")
        if not key:
            raise SystemExit("CARDSCALPING_PUBLISHER=firebase exige CARDSCALPING_FIREBASE_KEY (chemin de la clé de compte de service)")
        return FirestorePublisher(gateway_factory(key))
    raise SystemExit(f"CARDSCALPING_PUBLISHER inconnu : {kind!r} (console ou firebase)")


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    store = StateStore(os.environ.get("CARDSCALPING_DB", "cardscalping.db"))
    rules = load_rules(Path(os.environ.get("CARDSCALPING_FILTERS", DEFAULT_FILTERS)))
    settings = _settings_from_env()
    health = HealthTracker()
    publisher = make_publisher(os.environ)
    log.info("démarrage : %d source(s), mots-clés prioritaires %s", len(SOURCES), settings.priority_keywords)
    async with make_client() as client:
        while True:
            await run_cycle(SOURCES, client, store, health, rules, publisher, settings, datetime.now(UTC))
            await asyncio.sleep(LOOP_INTERVAL_S + random.uniform(-LOOP_JITTER_S, LOOP_JITTER_S))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("arrêt demandé")
