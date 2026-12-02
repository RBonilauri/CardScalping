# Worker CardScalping (cœur) — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** un worker Python qui, toutes les 60 s, lit les listings Pokémon TCG de sites marchands, détecte les nouveaux produits scellés et les retours en stock, et publie les événements (sur la console dans ce plan).

**Architecture :** une `Source` par site renvoie des `ProductSnapshot` ; un moteur de détection compare à un état SQLite local et produit des `Event` ; un `Publisher` les diffuse. Un suivi de santé par site gère backoff et alerte `SITE_DOWN`. La publication Firebase et l'app font l'objet du plan 2, le déploiement Oracle du plan 3.

**Tech Stack :** Python 3.12, `httpx` (async), `selectolax` (HTML), `pytest` + `pytest-asyncio`, `sqlite3` (stdlib), `tomllib` (stdlib). Playwright n'est **pas** ajouté dans ce plan (seulement si le repérage montre qu'une source retenue en a besoin).

**Spec :** `docs/superpowers/specs/2026-12-01-cardscalping-design.md`

## Global Constraints

- Alerte seulement : aucun ajout au panier, aucune connexion à un compte marchand.
- Aucun contournement anti-robot (captcha, proxies, empreinte). Site bloquant → « non supporté » dans `docs/sites.md`.
- ≤ 1 requête de listing par site et par minute ; backoff exponentiel sur 403/429/5xx, plafond 15 min.
- Périmètre : **scellé uniquement** ; accessoires exclus (protège-cartes, sleeves, classeur, portfolio, deckbox, tapis de jeu).
- Premier passage d'une source = amorçage silencieux (aucune alerte).
- Anti-clignotement : pas de second `BACK_IN_STOCK` pour un même produit dans les 30 min.
- `SITE_DOWN` après 5 échecs consécutifs.
- Changements de prix : stockés, jamais notifiés.
- Aucun appel réseau dans les tests : fixtures enregistrées dans `worker/tests/fixtures/`.
- Pas de secrets dans le dépôt.
- Commits en français, `type: résumé`, sur une branche (pas `main`).

## Review Focus

1. **Listing vide ou mise en page cassée** : une source qui renvoie 0 produit alors que le site en avait au passage précédent doit être traitée comme un **échec**, pas faire passer tout le catalogue en indisponible. → test `test_empty_listing_after_non_empty_is_failure` (Tâche 5).
2. **Produit absent du listing** (beaucoup de sites masquent les ruptures) : il est marqué indisponible, pour qu'à son retour on émette `BACK_IN_STOCK`. → test `test_absent_product_then_back_is_back_in_stock` (Tâche 3).
3. **Titres avec accents, casse, ponctuation variables** (« Coffret Dresseur d'Élite », « ETB », « Display 36 boosters ») : le filtre et les mots-clés prioritaires doivent les reconnaître. → tests paramétrés Tâche 2.
4. **Même produit qui clignote** dispo/indispo à chaque minute : une seule alerte par fenêtre de 30 min. → `test_back_in_stock_flicker_suppressed` (Tâche 3).
5. **Une source qui plante ou dépasse le délai** ne doit pas bloquer les autres ni arrêter la boucle. → `test_cycle_isolates_failing_source` (Tâche 5).

---

## Structure des fichiers

```
worker/
  pyproject.toml
  cardscalping/
    __init__.py
    models.py        # ProductSnapshot, Event, EventType
    filters.py       # is_sealed_tcg, matches_priority, normalize
    state.py         # StateStore (SQLite)
    detection.py     # detect()
    health.py        # HealthTracker
    http.py          # fetch_text, BlockedError, SiteError
    publisher.py     # Publisher, ConsolePublisher
    runner.py        # run_cycle, main
    sources/
      __init__.py    # Source protocol, registry
      <site>.py      # une par site
  config/filters.toml
  tests/
    fixtures/<site>/listing.html|json
    test_*.py
docs/sites.md
```

---

### Tâche 1 : Squelette du package et modèles

**Files :**
- Create : `worker/pyproject.toml`, `worker/cardscalping/__init__.py`, `worker/cardscalping/models.py`, `.gitignore`
- Test : `worker/tests/test_models.py`

**Interfaces :**
- Produces :
  ```python
  @dataclass(frozen=True)
  class ProductSnapshot:
      site_id: str; external_id: str; title: str; url: str
      price_cents: int | None; available: bool
      image_url: str | None = None; preorder: bool = False
      @property
      def key(self) -> str  # f"{site_id}__{external_id}"

  class EventType(StrEnum): NEW = "NEW"; BACK_IN_STOCK = "BACK_IN_STOCK"; SITE_DOWN = "SITE_DOWN"

  @dataclass(frozen=True)
  class Event:
      type: EventType; site_id: str; created_at: datetime  # UTC aware
      product: ProductSnapshot | None = None; priority: bool = False; message: str | None = None
  ```

- [ ] **Step 1 : test** — `test_snapshot_key` : `ProductSnapshot("fnac","123","t","u",None,True).key == "fnac__123"`.
- [ ] **Step 2 :** `cd worker && pip install -e .[dev] && pytest tests/test_models.py -v` → FAIL (import).
- [ ] **Step 3 :** `pyproject.toml` (deps : `httpx`, `selectolax` ; extra `dev` : `pytest`, `pytest-asyncio` ; `asyncio_mode = "auto"`), `models.py`. `.gitignore` : `.venv/`, `__pycache__/`, `*.db`, `.env`, `*service-account*.json`.
- [ ] **Step 4 :** `pytest -v` → PASS.
- [ ] **Step 5 :** commit `chore: squelette du worker et modèles`.

### Tâche 2 : Filtre « scellé TCG » et mots-clés prioritaires

**Files :**
- Create : `worker/cardscalping/filters.py`, `worker/config/filters.toml`
- Test : `worker/tests/test_filters.py`

**Interfaces :**
- Produces :
  ```python
  def normalize(text: str) -> str            # minuscules, sans accents, ponctuation → espace, espaces compactés
  @dataclass(frozen=True)
  class FilterRules: include: tuple[str, ...]; exclude: tuple[str, ...]
  def load_rules(path: Path) -> FilterRules   # lit filters.toml, normalise les motifs
  def is_sealed_tcg(title: str, rules: FilterRules) -> bool
  def matches_priority(title: str, keywords: Sequence[str]) -> bool
  ```
  `is_sealed_tcg` : vrai si le titre normalisé contient « pokemon » **et** au moins un motif `include` **et** aucun motif `exclude` (correspondance par mot entier / séquence de mots sur le texte normalisé).

`filters.toml` (valeurs de départ) :
```toml
include = ["booster", "display", "etb", "coffret", "coffret dresseur d elite", "tripack", "tri pack", "pokebox", "mini tin", "tin", "deck", "blister", "bundle", "collection premium", "pack"]
exclude = ["peluche", "figurine", "jeu video", "switch", "puzzle", "t shirt", "sweat", "casquette", "protege cartes", "sleeves", "classeur", "portfolio", "deckbox", "deck box", "tapis", "album", "lego", "funko"]
```

- [ ] **Step 1 : tests** (paramétrés) :
  - `is_sealed_tcg` vrai : `"Pokémon - Coffret Dresseur d'Élite EV09"`, `"POKEMON Display 36 boosters Écarlate et Violet"`, `"Pokemon JCC : Tripack Aventures Ensemble"`, `"Pokémon ETB Flammes Fantasmagoriques"`.
  - faux : `"Peluche Pikachu 30 cm"`, `"Pokémon Écarlate - Nintendo Switch"`, `"Classeur Pokémon 9 cases"`, `"Protège-cartes Pokémon x65"`, `"Booster Yu-Gi-Oh"` (pas de « pokemon »).
  - `matches_priority("Pokémon Display 36 boosters", ["display"])` vrai ; `matches_priority("Coffret Dresseur d'Élite", ["ETB", "dresseur d'elite"])` vrai ; `matches_priority("Mini tin", ["display"])` faux.
- [ ] **Step 2 :** `pytest tests/test_filters.py -v` → FAIL.
- [ ] **Step 3 :** implémenter (`unicodedata.normalize("NFKD")` pour les accents ; correspondance sur `f" {norm} "` contre `f" {motif} "`).
- [ ] **Step 4 :** PASS.
- [ ] **Step 5 :** commit `feat: filtre produits scellés et mots-clés prioritaires`.

### Tâche 3 : État SQLite et moteur de détection

**Files :**
- Create : `worker/cardscalping/state.py`, `worker/cardscalping/detection.py`
- Test : `worker/tests/test_detection.py`

**Interfaces :**
- Consumes : `ProductSnapshot`, `Event`, `EventType` (T1) ; `matches_priority` (T2).
- Produces :
  ```python
  @dataclass(frozen=True)
  class StoredProduct: key: str; available: bool; price_cents: int | None; last_back_in_stock_alert: datetime | None

  class StateStore:
      def __init__(self, path: str | Path)               # ":memory:" accepté ; crée les tables
      def is_seeded(self, site_id: str) -> bool
      def mark_seeded(self, site_id: str) -> None
      def get(self, key: str) -> StoredProduct | None
      def keys_for_site(self, site_id: str) -> set[str]
      def upsert(self, snap: ProductSnapshot, now: datetime) -> None
      def set_available(self, key: str, available: bool) -> None
      def set_back_in_stock_alert(self, key: str, at: datetime) -> None
      def count_for_site(self, site_id: str) -> int

  BACK_IN_STOCK_COOLDOWN = timedelta(minutes=30)

  def detect(store: StateStore, site_id: str, snapshots: list[ProductSnapshot],
             now: datetime, priority_keywords: Sequence[str]) -> list[Event]
  ```
  Règles de `detect` : si le site n'est pas amorcé → tout enregistrer, `mark_seeded`, renvoyer `[]`. Sinon, pour chaque snapshot : inconnu → `NEW` ; connu indispo → maintenant dispo, et pas d'alerte depuis < 30 min → `BACK_IN_STOCK` (+ `set_back_in_stock_alert`). Toujours `upsert` (prix mis à jour, sans événement). Clés connues du site absentes des snapshots → `set_available(key, False)`. `priority = matches_priority(title, keywords)`. Les snapshots reçus sont supposés déjà filtrés (T5).

- [ ] **Step 1 : tests** (avec `now` explicite, store `":memory:"`) :
  - `test_first_pass_is_silent` : 3 produits au 1er passage → `[]` ; 2e passage identique → `[]`.
  - `test_new_product_emits_new` : après amorçage, un 4e produit → un `NEW` avec ce produit.
  - `test_back_in_stock` : produit indispo puis dispo → un `BACK_IN_STOCK`.
  - `test_back_in_stock_flicker_suppressed` : dispo→indispo→dispo à t, t+1 min, t+2 min puis encore à t+10 min → un seul `BACK_IN_STOCK` ; à t+31 min (après une nouvelle rupture) → un second.
  - `test_absent_product_then_back_is_back_in_stock` : produit dispo, absent au passage suivant, revient dispo → `BACK_IN_STOCK`.
  - `test_price_change_no_event` : même produit, prix 4999 → 5499 → `[]`, et `store.get(key).price_cents == 5499`.
  - `test_priority_flag` : NEW « Display 36 boosters » avec `["display"]` → `priority is True`.
- [ ] **Step 2 :** FAIL.
- [ ] **Step 3 :** implémenter `state.py` (une table `products(key PK, site_id, available, price_cents, last_bis_alert)`, une table `seeded(site_id PK)`) puis `detect`.
- [ ] **Step 4 :** PASS.
- [ ] **Step 5 :** commit `feat: état SQLite et détection nouveautés / retours en stock`.

### Tâche 4 : HTTP poli et suivi de santé

**Files :**
- Create : `worker/cardscalping/http.py`, `worker/cardscalping/health.py`
- Test : `worker/tests/test_http.py`, `worker/tests/test_health.py`

**Interfaces :**
- Produces :
  ```python
  class SiteError(Exception): ...
  class BlockedError(SiteError): status: int        # 403, 429
  def make_client() -> httpx.AsyncClient             # User-Agent Chrome desktop courant, Accept-Language fr-FR, timeout 20 s, follow_redirects
  async def fetch_text(client: httpx.AsyncClient, url: str) -> str   # 403/429 → BlockedError ; autre ≥400 ou erreur réseau → SiteError

  FAILURES_BEFORE_DOWN = 5
  BACKOFF_START = timedelta(minutes=1); BACKOFF_MAX = timedelta(minutes=15)
  class HealthTracker:
      def can_run(self, site_id: str, now: datetime) -> bool
      def record_success(self, site_id: str, now: datetime) -> None
      def record_failure(self, site_id: str, error: Exception, now: datetime) -> Event | None   # SITE_DOWN exactement au 5e échec consécutif
      def snapshot(self, site_id: str) -> dict   # last_ok, last_error, consecutive_failures (pour le plan 2)
  ```
  Backoff : seulement pour `BlockedError` et `SiteError` d'un statut 5xx ; délai = `BACKOFF_START * 2**(n-1)` plafonné à 15 min, où n = échecs consécutifs ; un succès remet à zéro.

- [ ] **Step 1 : tests**
  - `test_fetch_text_403_raises_blocked` / `test_fetch_text_500_raises_site_error` / `test_fetch_text_ok` avec `httpx.MockTransport`.
  - `test_site_down_on_fifth_failure` : 4 échecs → `None`, 5e → `Event(SITE_DOWN)`, 6e → `None`.
  - `test_backoff_doubles_and_caps` : après 1 échec 429 à t, `can_run(t+59s)` faux, `can_run(t+61s)` vrai ; après 6 échecs, délai = 15 min (pas 32).
  - `test_success_resets` : échecs puis succès → `can_run` vrai, compteur à 0.
- [ ] **Step 2 :** FAIL.  - [ ] **Step 3 :** implémenter.  - [ ] **Step 4 :** PASS.
- [ ] **Step 5 :** commit `feat: client HTTP poli et suivi de santé des sites`.

### Tâche 5 : Protocole Source, publisher console et cycle

**Files :**
- Create : `worker/cardscalping/sources/__init__.py`, `worker/cardscalping/publisher.py`, `worker/cardscalping/runner.py`
- Test : `worker/tests/test_runner.py`

**Interfaces :**
- Consumes : T1–T4.
- Produces :
  ```python
  class Source(Protocol):
      id: str
      async def fetch(self, client: httpx.AsyncClient) -> list[ProductSnapshot]
  SOURCES: list[Source]   # registre, rempli en Tâche 7

  class Publisher(Protocol):
      async def publish(self, events: list[Event]) -> None
  class ConsolePublisher: ...   # une ligne lisible par événement : [HH:MM:SS] TYPE site — titre — prix € — url (★ si priorité)

  @dataclass
  class Settings: priority_keywords: list[str]; enabled_sites: set[str] | None = None  # None = tous
  SOURCE_TIMEOUT_S = 45

  async def run_cycle(sources: Sequence[Source], client, store: StateStore, health: HealthTracker,
                      rules: FilterRules, publisher: Publisher, settings: Settings, now: datetime) -> list[Event]
  async def main() -> None    # boucle infinie : run_cycle puis sleep(60 + uniform(-5, 5)) ; Ctrl+C propre
  ```
  `run_cycle` : sources activées et `health.can_run` lancées en parallèle (`asyncio.gather`, chacune sous `asyncio.wait_for(SOURCE_TIMEOUT_S)`) ; snapshots filtrés par `is_sealed_tcg` ; **liste vide alors que `store.count_for_site(id) > 0` → traitée comme `SiteError("listing vide")`** ; exception → `health.record_failure` (et l'éventuel `SITE_DOWN` ajouté aux événements) ; succès → `detect` + `record_success`. Un seul `publish` par cycle avec tous les événements. Point d'entrée : `python -m cardscalping.runner` ; mots-clés prioritaires lus depuis la variable d'env `CARDSCALPING_PRIORITY` (séparés par des virgules), base `CARDSCALPING_DB` (défaut `cardscalping.db`).

- [ ] **Step 1 : tests** (sources factices en mémoire, publisher qui enregistre) :
  - `test_cycle_isolates_failing_source` : une source lève, une autre dépasse le délai (délai patché à 0,1 s), une troisième fonctionne → la 3e produit ses événements, les deux autres comptent un échec.
  - `test_empty_listing_after_non_empty_is_failure` : source amorcée avec 3 produits, puis renvoie `[]` → aucun produit passé indispo, un échec enregistré.
  - `test_non_tcg_filtered` : une peluche dans les snapshots n'est jamais stockée ni annoncée.
  - `test_disabled_site_skipped` : `enabled_sites={"a"}` → la source `b` n'est pas appelée.
- [ ] **Step 2 :** FAIL.  - [ ] **Step 3 :** implémenter.  - [ ] **Step 4 :** PASS.
- [ ] **Step 5 :** commit `feat: cycle de surveillance et publication console`.

### Tâche 6 : Repérage des sites

> Nécessite un accès réel aux sites (navigateur de Pickles, Claude in Chrome ou WebFetch). Le bac à sable cloud bloque les requêtes directes vers ces sites.

**Files :**
- Create : `docs/sites.md`

Pour chacun des 12 sites (Fnac, Cultura, JouéClub, Smyths Toys, Toys"R"Us, Micromania, King Jouet, La Grande Récré, Maison de la Presse, Leclerc, Carrefour, Auchan), une section avec :
- URL du listing Pokémon TCG (catégorie ou recherche « pokemon », tri par nouveautés si possible) ;
- méthode : API JSON interne (URL + paramètres) / JSON-LD / HTML (sélecteurs du titre, prix, dispo, lien, identifiant) / navigateur requis ;
- comment se lit la disponibilité (et si les ruptures sont masquées) ; pagination (nb de produits par page) ;
- protections observées (Cloudflare, DataDome, captcha) → statut **supporté / navigateur requis / non supporté** ;
- grandes surfaces : comment choisir un magasin/drive, et **2–3 magasins du Val-de-Marne (94) proposés** avec leur identifiant — à faire valider par Pickles ;
- Maison de la Presse : vend-elle les cartes en ligne ? sinon « retiré ».

En tête du fichier : tableau récapitulatif site → statut → méthode → ordre d'implémentation (les plus simples d'abord).

- [ ] **Step 1 :** remplir la fiche de chaque site ; pour chaque site supporté, enregistrer une réponse réelle du listing dans `worker/tests/fixtures/<site_id>/` (HTML ou JSON brut, tronqué à ce qui est utile).
- [ ] **Step 2 :** faire valider par Pickles les magasins proposés pour Leclerc/Carrefour/Auchan.
- [ ] **Step 3 :** commit `docs: repérage des sites et fixtures`.

### Tâche 7 : Sources — une par site supporté (gabarit répété)

Répéter pour chaque site marqué « supporté » dans `docs/sites.md`, dans l'ordre d'implémentation du tableau. **Commencer par les deux plus simples ; à l'issue des deux, lancer le worker en local (`python -m cardscalping.runner`) et vérifier à la main qu'un cycle complet tourne.** Les sites « navigateur requis » sont reportés à un plan ultérieur (ajout de Playwright).

**Files (par site) :**
- Create : `worker/cardscalping/sources/<site_id>.py`
- Modify : `worker/cardscalping/sources/__init__.py` (ajout au registre `SOURCES`)
- Test : `worker/tests/test_source_<site_id>.py`

**Interfaces :**
- Consumes : `Source`, `ProductSnapshot`, `fetch_text`.
- Produces : une classe `<Site>Source` avec `id = "<site_id>"` (grandes surfaces : `id = "<enseigne>:<magasin>"`, une instance par magasin), plus une fonction pure `parse_listing(raw: str) -> list[ProductSnapshot]` testée sur la fixture.

- [ ] **Step 1 : test** — `parse_listing(fixture)` renvoie ≥ 1 produit ; pour un produit nommé de la fixture : `external_id`, `title`, `url` absolue, `price_cents` et `available` égaux aux valeurs lues à la main dans la fixture ; aucun produit sans `external_id` ni `url`.
- [ ] **Step 2 :** FAIL.
- [ ] **Step 3 :** implémenter `parse_listing` selon la méthode de `docs/sites.md`, et `fetch` = `fetch_text(url)` + `parse_listing` (une seule requête ; pagination seulement si la fiche l'exige, documentée).
- [ ] **Step 4 :** PASS (et toute la suite : `pytest -v`).
- [ ] **Step 5 :** commit `feat: source <site>`.

### Tâche 8 : Documentation d'usage

**Files :**
- Modify : `README.md` (section « Démarrage » : installation du worker, variables d'env, lancement local), `CLAUDE.md` (section « Commandes » : `cd worker && pip install -e .[dev]`, `pytest -v`, `python -m cardscalping.runner`).

- [ ] **Step 1 :** rédiger ; vérifier chaque commande en l'exécutant.
- [ ] **Step 2 :** commit `docs: démarrage du worker`.

---

## Suite

- **Plan 2** : `FirestorePublisher` (écritures sur changement, `sites/`, `status/worker`, lecture `config/settings`), FCM topic `alerts`, app Flutter Android.
- **Plan 3** : déploiement Oracle (systemd, `deploy.sh`), Playwright si des sources l'exigent, purge des événements à 90 jours.
