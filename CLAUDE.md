# CLAUDE.md — CardScalping

Instructions pour Claude travaillant sur ce dépôt. Répondre à Pickles **en français**.

## Le projet

Alertes rapides (≤ ~2 min) quand un produit **scellé** Pokémon TCG apparaît ou revient en stock sur des boutiques françaises. Référence : `docs/superpowers/specs/2026-12-01-cardscalping-design.md` — la lire avant toute modification d'architecture.

- `worker/` : Python 3.12, processus longue durée (systemd), boucle 60 s, une source par site, état local SQLite, publication Firestore + FCM via `firebase-admin`.
- `app/` : Flutter, **Android uniquement**, Firebase (Firestore temps réel, Auth Google, Messaging).
- Hébergement : Oracle Cloud Always Free, région Paris, VM ARM64.

## Règles non négociables

- **Alerte seulement.** Jamais d'ajout au panier, de paiement ni de connexion à un compte marchand.
- **Aucun contournement anti-robot** : pas de solveur de captcha, pas de rotation de proxies, pas d'usurpation d'empreinte. Un site qui bloque est marqué « non supporté » dans `docs/sites.md`.
- **Politesse** : au plus 1 requête de listing par site et par minute ; backoff exponentiel sur 403/429/5xx.
- **Coût 0 €/mois** : ne rien introduire de payant. Firestore Spark ≈ 50k lectures / 20k écritures par jour → le worker n'écrit **que sur changement**.
- **Pas de secrets dans le dépôt** (clé de compte de service Firebase, `google-services.json` si sensible, `.env`). Les ajouter au `.gitignore`.
- Périmètre produits : **scellé uniquement** ; les accessoires (sleeves, classeurs, deckbox, tapis) sont exclus par le filtre.

## Conventions

- Worker : interface `Source.fetch() -> list[ProductSnapshot]`, un module par site dans `worker/sources/`. Ordre de préférence pour lire un site : API JSON interne → JSON-LD → HTML → Playwright (dernier recours).
- Toute nouvelle source vient avec un test basé sur une page/réponse enregistrée (fixture), sans appel réseau en CI.
- Premier passage d'une source = amorçage silencieux (aucune alerte).
- Messages de commit en français, format `type: résumé` (`feat`, `fix`, `docs`, `chore`, `test`).
- Travailler sur une branche, jamais directement sur `main`.

## Commandes

Worker (depuis la racine, venv Python 3.12 activé) :

- Installation : `cd worker && pip install -e .[dev]`
- Tests : `cd worker && pytest -v`
- Lancement local : `cd worker && python -m cardscalping.runner` (env : `CARDSCALPING_PRIORITY`, `CARDSCALPING_DB`, `CARDSCALPING_FILTERS`, `CARDSCALPING_PUBLISHER` = console|firebase, `CARDSCALPING_FIREBASE_KEY` ; voir `docs/firebase.md`)

App (Flutter, Android) : pas de Flutter local requis. La CI `.github/workflows/app-apk.yml` génère le projet Android (`flutter create`), le patche (`app/tool/prepare_android.py`), lance `flutter analyze` + `flutter test`, puis compile l'APK debug (artefact `cardscalping-debug-apk`). Config Firebase et test de bout en bout : `docs/firebase.md`.

*Déploiement Oracle : à compléter (plan 3).*
