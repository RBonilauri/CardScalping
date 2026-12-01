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

Fnac · Cultura · JouéClub · Smyths Toys · Toys"R"Us · Micromania · King Jouet · La Grande Récré · Maison de la Presse (à confirmer) · Leclerc, Carrefour, Auchan (magasins/drives du Val-de-Marne, 94).

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `worker/` | Script Python : une source par site, détection, publication Firebase |
| `app/` | App Flutter Android |
| `deploy/` | Service systemd, script de déploiement, notes Oracle Cloud |
| `docs/` | Conception, plans, fiche de repérage par site |

## Documentation

- Conception : [`docs/superpowers/specs/2026-12-01-cardscalping-design.md`](docs/superpowers/specs/2026-12-01-cardscalping-design.md)

## Démarrage

*À compléter au fil de la construction* (installation du worker, configuration Firebase, build de l'app, déploiement Oracle).

## Coût

0 €/mois : Oracle Cloud *Always Free* (région Paris) + Firebase plan gratuit (Spark).
