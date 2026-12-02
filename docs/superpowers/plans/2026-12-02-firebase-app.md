# Firebase + app Android (Flux + push) — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** publier les événements du worker dans Firestore + FCM, et fournir une app Android minimale (connexion, écran Flux, notifications push) dont l'APK est compilé par GitHub Actions, pour tester les alertes depuis le téléphone de Pickles.

**Architecture :** `FirestorePublisher` (worker) écrit `products/{key}` + `events/{auto}` et envoie un message FCM au topic `alerts`, via une interface `FirebaseGateway` (fake en test, Admin SDK en prod). L'app Flutter lit `events` en temps réel, s'abonne au topic `alerts` et ouvre l'URL produit au toucher d'une notification. Flutter n'est pas installable dans l'environnement de développement de Claude : analyse, tests et build APK tournent dans GitHub Actions.

**Tech Stack :** worker : `firebase-admin` (extra optionnel `firebase`). App : Flutter stable, `firebase_core`, `cloud_firestore`, `firebase_auth`, `firebase_messaging`, `flutter_local_notifications`, `url_launcher`.

**Spec :** `docs/superpowers/specs/2026-12-01-cardscalping-design.md` (§5.2, §5.3, §5.4)

## Prérequis (côté Pickles, non automatisables)

Projet Firebase `cardscalping` créé (Firestore, Authentication **e-mail/mot de passe**, app Android `com.pickles.cardscalping`), utilisateur créé dans la console Authentication, `google-services.json` fourni (commité dans `app/google-services.json` : ce fichier identifie l'app, il n'est pas secret), clé de compte de service gardée sur le PC de Pickles (`CARDSCALPING_FIREBASE_KEY`, jamais dans le dépôt).

## Global Constraints

- Android uniquement ; package `com.pickles.cardscalping`.
- Firestore Spark ≈ 50 000 lectures / 20 000 écritures par jour : le worker n'écrit que sur événement (aucune écriture pour un produit inchangé).
- Topic FCM `alerts` ; canaux Android `priority` « Alertes prioritaires » (importance max), `alerts` « Alertes » (haute), `system` « Système » (basse, pour `SITE_DOWN`).
- Un toucher sur une notification ouvre directement l'URL produit.
- Alerte seulement : aucune action d'achat. Coût 0 €/mois.
- Pas de secrets dans le dépôt (clé de compte de service, `.env`).
- Aucun appel réseau dans les tests (worker : fake gateway ; app : faux repositories).
- Commits en français, `type: résumé`, sur la branche `feat/app-firebase`.

## Décisions de ce plan (à valider par Pickles)

- Connexion **e-mail/mot de passe** au lieu de Google (spec §8) : évite SHA-1, clé de signature fixe et client OAuth web. Les règles Firestore restent limitées à l'UID de Pickles, donc personne d'autre ne peut lire ni écrire, même avec un compte créé librement.
- Reporté à un plan suivant : heartbeat `status/worker`, `sites/{id}`, `config/settings`, écrans Dispo/Sites/Réglages, purge 90 jours. `products/{key}` est écrit à l'événement seulement.
- L'APK est signé en debug (suffisant pour tester ; une mise à jour par-dessus une autre version de CI peut exiger de désinstaller l'ancienne).

## Review Focus

1. **`SITE_DOWN` (pas de produit)** : ne doit planter ni le publisher ni l'app ; canal `system`, pas d'URL. → `test_site_down_has_no_product_fields` (T1), `test_event_item_without_product` (T4).
2. **Firebase indisponible pour un événement** : les autres événements du lot partent quand même et le cycle continue. → `test_gateway_failure_on_one_event_does_not_block_others` (T1).
3. **Prix ou image absents** : la carte du Flux s'affiche (« prix ? », image de remplacement). → `test_feed_card_without_price_or_image` (T5).
4. **Permission de notification refusée (Android 13+)** : le Flux reste utilisable. → `test_permission_denied_does_not_block_feed` (T6).
5. **Titre très long** : pas de débordement d'écran. → `test_feed_card_long_title_no_overflow` (T5).

---

## Structure des fichiers

```
worker/cardscalping/firebase_publisher.py   # FirebaseGateway, mapping pur, FirestorePublisher
worker/cardscalping/firebase_admin_gateway.py  # AdminGateway (firebase-admin), non testé hors-ligne
worker/cardscalping/runner.py               # make_publisher(env) + câblage
worker/tests/test_firebase_publisher.py, test_make_publisher.py
firebase/firestore.rules                    # règles (UID de Pickles)
docs/firebase.md                            # guide de configuration
.github/workflows/app-apk.yml               # analyse + tests + APK debug
app/pubspec.yaml, app/google-services.json
app/tool/prepare_android.py                 # patch idempotent du projet Android généré
app/lib/main.dart, app.dart
app/lib/models/event_item.dart
app/lib/data/event_repository.dart, auth_service.dart
app/lib/push/push_service.dart, channels.dart
app/lib/ui/login_screen.dart, feed_screen.dart, event_card.dart
app/test/...                                # un fichier par unité ci-dessus
```

`app/android/` n'est pas commité : le workflow le génère (`flutter create`) puis le patche.

---

### Tâche 1 : Mapping événement → documents + FCM, `FirestorePublisher`

**Files:**
- Create: `worker/cardscalping/firebase_publisher.py`
- Test: `worker/tests/test_firebase_publisher.py`

**Interfaces:**
- Consumes: `Event`, `EventType`, `ProductSnapshot` (`models.py`).
- Produces:
  - `class FirebaseGateway(Protocol)` : `async set_document(path: str, data: dict, merge: bool = False) -> None` ; `async add_document(collection: str, data: dict) -> str` ; `async send_to_topic(topic: str, notification: dict, data: dict[str, str], android_channel: str) -> None`.
  - `product_document(event: Event) -> dict | None` : champs `site_id, title, url, price_cents, available, preorder, image_url, category, last_change` (+ `first_seen` si `NEW`) ; `None` sans produit.
  - `event_document(event: Event) -> dict` : `type, site_id, priority, created_at, message`, plus `product` (sous-dict avec `key, title, url, price_cents, preorder, image_url`) si présent.
  - `build_push(event: Event) -> tuple[dict, dict[str, str], str]` : (notification `{title, body}`, data `{type, site_id, url, product_key, priority}` toutes valeurs `str`, `""` si absent, canal `priority|alerts|system`). Titres : « Nouveau » / « Retour en stock » ; corps = titre produit + prix ; `SITE_DOWN` → canal `system`, corps = `event.message`.
  - `class FirestorePublisher` : `__init__(gateway: FirebaseGateway, topic: str = "alerts")`, `async publish(events: list[Event]) -> None` (satisfait `Publisher`).

- [ ] **Step 1: Tests (rouges)** dans `test_firebase_publisher.py`, avec un `FakeGateway` qui enregistre les appels :
  - `test_new_event_writes_product_event_and_push` : un `NEW` prioritaire → 1 `set_document("products/<key>", merge=True)` avec `first_seen`, 1 `add_document("events", …)`, 1 push canal `priority`, `data["url"]` = URL produit.
  - `test_back_in_stock_has_no_first_seen_and_uses_alerts_channel`.
  - `test_site_down_has_no_product_fields` : aucun `set_document`, `event_document` sans clé `product`, canal `system`, `data["url"] == ""`.
  - `test_gateway_failure_on_one_event_does_not_block_others` : le gateway lève sur le 1er événement, le 2e est quand même écrit et poussé ; `publish` ne lève pas ; l'erreur est loguée (`logging`).
  - `test_price_none_is_rendered_as_prix_inconnu_in_body`.
- [ ] **Step 2:** `cd worker && ../.venv/bin/python -m pytest tests/test_firebase_publisher.py -v` → Expected : FAIL (module absent).
- [ ] **Step 3:** Implémenter les signatures ci-dessus. Prix formaté comme `publisher._format_price` (le réutiliser, ne pas dupliquer). Ordre par événement : produit, événement, push ; toute exception → `logger.exception` puis événement suivant.
- [ ] **Step 4:** même commande → Expected : PASS ; puis `pytest -q` complet → tout vert.
- [ ] **Step 5: Commit** `feat: FirestorePublisher (mapping documents et push FCM)`.

---

### Tâche 2 : Gateway Admin SDK, câblage du runner, règles et guide

**Files:**
- Create: `worker/cardscalping/firebase_admin_gateway.py`, `firebase/firestore.rules`, `docs/firebase.md`
- Modify: `worker/cardscalping/runner.py`, `worker/pyproject.toml` (extra `firebase = ["firebase-admin>=6"]`), `README.md`, `CLAUDE.md` (variables d'env)
- Test: `worker/tests/test_make_publisher.py`

**Interfaces:**
- Consumes: `FirestorePublisher`, `ConsolePublisher`, `FirebaseGateway`.
- Produces:
  - `class AdminGateway` (implémente `FirebaseGateway`) : `__init__(key_path: str)` ; appels `firebase-admin` synchrones exécutés via `asyncio.to_thread`.
  - `make_publisher(env: Mapping[str, str], gateway_factory: Callable[[str], FirebaseGateway] = AdminGateway) -> Publisher` dans `runner.py` : `CARDSCALPING_PUBLISHER` absent ou `console` → `ConsolePublisher` ; `firebase` → `FirestorePublisher(gateway_factory(env["CARDSCALPING_FIREBASE_KEY"]))` ; `firebase` sans clé → `SystemExit` avec message clair ; autre valeur → `SystemExit`.

- [ ] **Step 1: Tests (rouges)** : `test_default_is_console`, `test_firebase_uses_factory_with_key_path` (factory factice, vérifie le chemin passé et le type retourné), `test_firebase_without_key_exits`, `test_unknown_publisher_exits`.
- [ ] **Step 2:** `pytest tests/test_make_publisher.py -v` → Expected : FAIL.
- [ ] **Step 3:** Implémenter `make_publisher`, l'utiliser dans `main()` à la place de `ConsolePublisher()` ; `AdminGateway` importe `firebase_admin` **à l'intérieur de `__init__`** (le worker en mode console ne doit pas exiger la lib). Écrire `firebase/firestore.rules` (lecture/écriture seulement si `request.auth.uid == "REMPLACER_PAR_UID"`) et `docs/firebase.md` (création du projet, utilisateur, copie de l'UID dans les règles, clé de service, lancement du worker avec `CARDSCALPING_PUBLISHER=firebase`, vérification : un document `events` apparaît dans la console).
- [ ] **Step 4:** `pytest -q` → Expected : tout vert (61 + nouveaux).
- [ ] **Step 5: Commit** `feat: câblage Firebase du worker, règles Firestore et guide`.

---

### Tâche 3 : Squelette app + CI (APK debug)

**Files:**
- Create: `app/pubspec.yaml`, `app/lib/main.dart`, `app/lib/app.dart`, `app/tool/prepare_android.py`, `.github/workflows/app-apk.yml`, `app/analysis_options.yaml`
- Modify: `.gitignore` (`app/android/`, `app/build/`, `app/.dart_tool/`), `CLAUDE.md` (section App)
- Test: `app/test/app_smoke_test.dart`

**Interfaces:**
- Produces: `class CardScalpingApp extends StatelessWidget` (`app.dart`) construit avec `AuthService` et `EventRepository` (T4/T5) injectés ; `tool/prepare_android.py <dossier_android>` idempotent : applique le plugin `com.google.gms.google-services`, `minSdk 23`, `coreLibraryDesugaring` (+ dépendance `desugar_jdk_libs`), permission `POST_NOTIFICATIONS`, copie `app/google-services.json` dans `android/app/`.

- [ ] **Step 1: Test (rouge)** `app_smoke_test.dart` : `test_app_shows_login_when_signed_out` (faux `AuthService` non connecté → l'écran de connexion est affiché).
- [ ] **Step 2:** pousser la branche ; le workflow lance `flutter test` → Expected : échec (écran absent). *(Pas de Flutter local : la boucle passe par `gh run watch`.)*
- [ ] **Step 3:** Workflow `app-apk.yml` (déclencheurs : `push` sur `app/**`, `workflow_dispatch`) : `subosito/flutter-action@v2` (stable) → dans `app/` : `flutter create --platforms=android --org com.pickles --project-name cardscalping .` → `python3 tool/prepare_android.py android` → `flutter pub get` → `flutter analyze` → `flutter test` → `flutter build apk --debug` → `upload-artifact` (`cardscalping-debug.apk`). Écrire `prepare_android.py` (le script lève une erreur explicite si un motif attendu est introuvable, pour qu'un changement du modèle Flutter fasse échouer la CI visiblement plutôt que produire un APK sans push). Écrire le squelette + `LoginScreen` minimal.
- [ ] **Step 4:** CI verte, artefact APK présent (`gh run download`) → Expected : job `build` ✔.
- [ ] **Step 5: Commit** `feat: squelette app Flutter et CI de build APK`.

---

### Tâche 4 : Modèle `EventItem`, repository et authentification

**Files:**
- Create: `app/lib/models/event_item.dart`, `app/lib/data/event_repository.dart`, `app/lib/data/auth_service.dart`
- Test: `app/test/event_item_test.dart`, `app/test/auth_service_test.dart`

**Interfaces:**
- Produces:
  - `enum EventType { newProduct, backInStock, siteDown }` ; `class EventItem` (immuable) : `id, type, siteId, priority, createdAt, message?, product?` avec `EventProduct{key,title,url,priceCents?,preorder,imageUrl?}` ; `factory EventItem.fromMap(String id, Map<String, dynamic>)` (champs `created_at` en `Timestamp` ou `DateTime`).
  - `abstract interface class EventRepository { Stream<List<EventItem>> watchEvents({int limit = 100}); }` + implémentation Firestore (`events` trié par `created_at` décroissant).
  - `abstract interface class AuthService { Stream<bool> get signedIn; Future<void> signIn(String email, String password); Future<void> signOut(); }` + implémentation `firebase_auth`. `signIn` convertit les erreurs Firebase en `AuthFailure(message en français)`.

- [ ] **Step 1: Tests (rouges)** : `test_event_item_from_map_new_product` (valeurs de `event_document` de T1) ; `test_event_item_without_product` (`SITE_DOWN`) ; `test_event_item_unknown_type_is_ignored_safely` (type inconnu → `fromMap` renvoie `null`/lève une exception typée gérée par le repository, qui saute l'élément) ; `test_sign_in_wrong_password_gives_french_message`.
- [ ] **Step 2:** push → CI : Expected FAIL.
- [ ] **Step 3:** Implémenter selon les signatures.
- [ ] **Step 4:** CI verte.
- [ ] **Step 5: Commit** `feat: modèle d'événement, repository Firestore et authentification`.

---

### Tâche 5 : Écran Connexion + écran Flux

**Files:**
- Create: `app/lib/ui/login_screen.dart`, `feed_screen.dart`, `event_card.dart` ; Modify: `app.dart`
- Test: `app/test/feed_screen_test.dart`, `login_screen_test.dart`

**Interfaces:**
- Consumes: `EventRepository`, `AuthService`, `EventItem`, `UrlOpener = Future<void> Function(Uri)` (injecté, défaut `url_launcher`).
- Produces: `FeedScreen({required EventRepository repository, required UrlOpener openUrl})`, `EventCard(EventItem item, VoidCallback? onTap)` : badge « Nouveau » / « Retour en stock » / « Précommande » (si `preorder`), site, prix (« prix ? » si absent), temps écoulé, vignette (icône de remplacement si pas d'image), étoile si prioritaire ; `SITE_DOWN` affiché en carte discrète.

- [ ] **Step 1: Tests (rouges)** : `test_feed_shows_events_newest_first` ; `test_feed_card_without_price_or_image` ; `test_feed_card_long_title_no_overflow` (titre de 300 caractères, écran 360 px) ; `test_tap_opens_product_url` ; `test_site_down_card_has_no_tap` ; `test_feed_empty_state_message` ; `test_login_shows_error_on_failure`.
- [ ] **Step 2:** push → CI : Expected FAIL.
- [ ] **Step 3:** Implémenter ; titre sur 3 lignes max avec ellipse ; état vide « Aucune alerte pour l'instant ».
- [ ] **Step 4:** CI verte.
- [ ] **Step 5: Commit** `feat: écrans Connexion et Flux`.

---

### Tâche 6 : Notifications push

**Files:**
- Create: `app/lib/push/channels.dart`, `app/lib/push/push_service.dart` ; Modify: `main.dart`, `app.dart`
- Test: `app/test/channels_test.dart`, `app/test/push_service_test.dart`

**Interfaces:**
- Produces:
  - `const channels` : `priority`, `alerts`, `system` (id, nom français, importance) ; `String channelFor({required String type, required bool priority})` (`SITE_DOWN` → `system`, sinon `priority` si prioritaire, sinon `alerts`).
  - `abstract interface class PushGateway` (surface minimale sur `firebase_messaging` + `flutter_local_notifications` : `requestPermission() -> Future<bool>`, `createChannels()`, `subscribeToTopic(String)`, `Stream<Map<String,String>> onForegroundMessage`, `Stream<Map<String,String>> onOpened`, `Future<Map<String,String>?> initialMessage()`, `showLocal(Map<String,String> data, String title, String body)`).
  - `class PushService(PushGateway, UrlOpener)` : `start()` : crée les canaux, demande la permission, s'abonne à `alerts` (même si la permission est refusée), affiche en local les messages reçus au premier plan, ouvre `data["url"]` au toucher ou à l'ouverture initiale si l'URL est non vide.

- [ ] **Step 1: Tests (rouges)** : `test_channel_for_maps_types` ; `test_permission_denied_does_not_block_feed` (`start()` ne lève pas, abonnement au topic effectué) ; `test_foreground_message_shown_locally` ; `test_open_with_empty_url_does_nothing` ; `test_initial_message_opens_url`.
- [ ] **Step 2:** push → CI : Expected FAIL.
- [ ] **Step 3:** Implémenter + l'adaptateur réel du gateway ; `main.dart` initialise Firebase, démarre `PushService` après connexion.
- [ ] **Step 4:** CI verte, APK téléchargeable.
- [ ] **Step 5: Commit** `feat: notifications push (canaux, topic alerts, ouverture de l'URL)`.

---

### Tâche 7 : Test de bout en bout sur le téléphone (manuel, guidé)

**Files:** Modify: `docs/firebase.md` (section « Test de bout en bout »), `README.md`.

- [ ] **Step 1:** Pickles installe l'APK (artefact du workflow), se connecte, autorise les notifications.
- [ ] **Step 2:** Pickles lance `CARDSCALPING_PUBLISHER=firebase … python -m cardscalping.runner` ; pour forcer un événement sans attendre un vrai restock, le guide fournit une commande `python -m cardscalping.send_test_event` (ajoutée ici : crée un `Event` NEW fictif et le publie via `make_publisher`). Test préalable : `test_send_test_event_publishes_one_event` (fake gateway).
- [ ] **Step 3:** Expected : la carte apparaît dans le Flux en < 5 s, la notification arrive (app ouverte, en arrière-plan, puis fermée), le toucher ouvre l'URL.
- [ ] **Step 4: Commit** `docs: test de bout en bout depuis le téléphone`.

---

## Auto-revue

- Couverture du spec : §5.1 publication (T1–T2), §5.2 modèle `products`/`events` (T1), sécurité UID (T2), §5.3 topic + canaux + ouverture URL (T6), §5.4 écrans Flux (T5) ; reste hors plan : écrans Dispo/Sites/Réglages, heartbeat, `config/settings`, purge 90 jours, Google Sign-In (décisions ci-dessus).
- Cohérence des noms : `FirebaseGateway`, `build_push`, `event_document`, `EventItem`, `UrlOpener`, `PushGateway` utilisés à l'identique dans les tâches.
- Risque connu : `prepare_android.py` dépend du modèle de projet généré par la version stable de Flutter du jour ; il échoue explicitement si un motif manque.
