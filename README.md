# CardScalping

Surveillance de boutiques en ligne françaises pour être alerté **en premier** quand un produit scellé Pokémon TCG (booster, display, ETB, coffret, deck…) sort, ouvre en précommande ou revient en stock.

L'outil **alerte uniquement** : l'achat reste manuel.

## Comment ça marche

```
worker Python (VM Oracle, toutes les 60 s)
   └─► lit les pages Pokémon TCG de chaque site
   └─► détecte : nouveau produit / retour en stock
   └─► Firebase : Firestore (données) + FCM (notification push)
                     │
                     ▼
          App Flutter Android : flux temps réel + notifications
```

## Sites suivis (v1)

Supportés : **JouéClub**, **King Jouet**. À confirmer : Micromania. Abandonnés en v1 : grandes surfaces (Auchan, Leclerc, Carrefour). Non supportés (protections anti-robot) : Fnac, Cultura, Smyths Toys, La Grande Récré, Maison de la Presse. Retiré : Toys"R"Us. Détail : [`docs/sites.md`](docs/sites.md).

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `worker/` | Script Python : une source par site, détection, publication Firebase |
| `app/` | App Flutter Android |
| `deploy/` | Service systemd, script de déploiement, notes Oracle Cloud |
| `docs/` | Conception, plans, fiche de repérage par site |

## Documentation

- Conception : [`docs/superpowers/specs/2026-12-01-cardscalping-design.md`](docs/superpowers/specs/2026-12-01-cardscalping-design.md)
- Repérage des sites : [`docs/sites.md`](docs/sites.md)

## Démarrage

### Worker (local)

Prérequis : Python 3.12.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
cd worker
pip install -e .[dev]
pytest -v                          # tests (aucun appel réseau)
python -m cardscalping.runner      # boucle de surveillance, sortie console ; Ctrl+C pour arrêter
```

Variables d'environnement (facultatives, aussi lisibles depuis un fichier `.env` chargé par votre shell) :

| Variable | Rôle | Défaut |
|---|---|---|
| `CARDSCALPING_PRIORITY` | mots-clés prioritaires, séparés par des virgules (ex. `display,ETB`) | aucun |
| `CARDSCALPING_PUBLISHER` | `console` ou `firebase` (voir `docs/firebase.md`) | `console` |
| `CARDSCALPING_FIREBASE_KEY` | chemin de la clé de compte de service (hors dépôt) ; requis avec `firebase` | — |
| `CARDSCALPING_DB` | fichier SQLite de l'état local | `cardscalping.db` |
| `CARDSCALPING_FILTERS` | règles du filtre scellé TCG | `worker/config/filters.toml` |

Au premier passage d'un site, tout est enregistré **sans alerte** (amorçage) ; les alertes commencent au passage suivant.

*Configuration Firebase, app Android et déploiement Oracle : à venir (plans 2 et 3).*

## Coût

0 €/mois : Oracle Cloud *Always Free* (région Paris) + Firebase plan gratuit (Spark).
