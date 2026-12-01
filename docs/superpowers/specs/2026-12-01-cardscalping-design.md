# CardScalping — Document de conception

*Date : 2026-12-01 · Statut : validé par Pickles*

## 1. Intention

Être parmi les premiers informés quand un produit TCG Pokémon sort, ouvre en précommande ou revient en stock sur des boutiques en ligne françaises, pour pouvoir l'acheter soi-même avant la rupture. L'outil **alerte** ; l'achat reste manuel.

Deux briques :
- un **script Python** qui tourne en continu sur un serveur gratuit et vérifie les sites toutes les minutes ;
- une **app Flutter Android** qui affiche en temps réel ce que le script a trouvé et reçoit les notifications push.

## 2. Objectifs, non-objectifs, anti-objectifs

**Objectifs**
- Détecter, sur chaque site suivi : l'**apparition d'un nouveau produit** Pokémon TCG (sortie, précommande) et le **passage de « rupture » à « disponible »** d'un produit connu.
- Notification push sur le téléphone en **moins de ~2 minutes** après l'événement, avec nom, prix, site, lien direct vers la page produit.
- Écran de suivi temps réel dans l'app : flux d'événements, produits actuellement disponibles, état de santé de chaque site.
- Mots-clés prioritaires configurables (ex. « display », « ETB ») qui déclenchent une alerte plus insistante.
- Coût récurrent : **0 €/mois**.

**Non-objectifs (v1)**
- Achat automatique, ajout au panier, gestion de compte marchand.
- iOS, web, multi-utilisateur.
- Suivi des prix de revente (Cardmarket, eBay), estimation de rentabilité.
- Cartes à l'unité et **accessoires** (protège-cartes, classeurs, deckbox, tapis) : seul le **scellé** est suivi.

**Anti-objectifs (échec même si « ça marche »)**
- Contourner des protections anti-robots (résolution de captcha, rotation de proxies, usurpation d'empreinte navigateur poussée). Si un site bloque, il est marqué « non supporté », on ne s'arme pas contre lui.
- Spammer : avalanche d'alertes au premier lancement, alertes répétées pour le même produit qui clignote en stock, fausses alertes sur des produits non-TCG (peluches, jeux vidéo, figurines).
- Silence muet : un site cassé depuis des heures sans que l'app le montre.
- Charger les sites : plus d'une page de listing par site et par minute.

## 3. Contraintes

- **Hébergement** : Oracle Cloud *Always Free*, région Paris (`eu-paris-1`), VM Ampere A1 (ARM64) sous Ubuntu. Compte passé en « paiement à l'usage » en restant dans les limites gratuites, pour éviter la récupération des VM inactives.
- **Firebase plan gratuit (Spark)** : Firestore ≈ 50 000 lectures / 20 000 écritures / jour. → Le script n'écrit dans Firestore **que sur changement**, jamais à chaque passage pour chaque produit.
- **Android uniquement** ; notifications via Firebase Cloud Messaging (gratuit).
- **Sites v1** : Fnac, Cultura, JouéClub, Smyths Toys, Toys"R"Us, Micromania, King Jouet, La Grande Récré, Maison de la Presse (à confirmer, voir §8), Leclerc, Carrefour, Auchan (2–3 magasins/drives **du Val-de-Marne (94)** chacun, stock propre au magasin ; choisis pendant le repérage, validés par Pickles, modifiables dans la config). Amazon exclu.

## 4. Approches considérées

| Sujet | Options | Choix | Pourquoi |
|---|---|---|---|
| Fonction | Alerte seule / achat auto | **Alerte seule** | Choix de Pickles ; l'achat auto viole les CGU, est fragile et expose aux bannissements. |
| Construction | Service Python maison / changedetection.io / GitHub Actions | **Python maison** | changedetection.io détecte des changements de page, pas des produits → fausses alertes. GitHub Actions : ≥ 5 min + retards, IPs bloquées. |
| Pont script ↔ app | Firebase / Supabase (+FCM) / API maison | **Firebase (Firestore + FCM)** | Android impose FCM pour le push ; Firebase seul = un service, une lib Python (`firebase-admin`) pour écrire et notifier. Supabase obligerait à configurer Firebase en plus. API maison : trop de code. |
| Hébergement | VPS payant / Oracle Always Free / machine perso | **Oracle Always Free Paris** | Pickles refuse un coût mensuel ; IP française ; assez de puissance pour un navigateur headless. Le script reste portable (PC/Pi). |

## 5. Architecture

```
┌──────────── VM Oracle (Paris) ────────────┐
│  worker Python (service systemd)           │
│   boucle 60 s ─► sources/<site>.py         │──HTTP──► sites marchands
│        │                                   │
│        ▼                                   │
│   détection (état local SQLite)            │
│        │ événements                        │
└────────┼───────────────────────────────────┘
         ▼
   Firebase ── Firestore (produits, événements, état sites, réglages)
         │  └─ FCM topic « alerts »
         ▼
   App Flutter Android (écoute temps réel + push)
```

### 5.1 Worker Python

- **Boucle** : processus longue durée (service `systemd`, redémarrage auto) plutôt qu'un cron, pour garder un navigateur Playwright chaud. Toutes les 60 s ± jitter, chaque source activée est interrogée ; les sources tournent en parallèle (asyncio) avec un délai max par source.
- **Sources** : un module par site, interface commune :
  ```python
  class Source(Protocol):
      id: str                    # "fnac", "leclerc:<magasin>"
      async def fetch(self) -> list[ProductSnapshot]
  ```
  `ProductSnapshot` : `site_id, external_id, title, url, price_cents, available (bool), image_url, preorder (bool)`.
  Deux familles :
  - **HTTP** (`httpx`) : on cible en priorité une API JSON interne du site, puis le JSON-LD de la page, puis le HTML (sélecteurs). C'est le cas visé par défaut.
  - **Navigateur** (Playwright Chromium, une instance partagée) : seulement pour les sites qui chargent le stock en JavaScript.
  Chaque source interroge **une page de listing/recherche** (catégorie Pokémon TCG ou recherche « pokemon »), pas chaque fiche produit.
- **Filtre TCG** : périmètre **scellé uniquement**. Un produit est retenu si son titre / sa catégorie correspond à des motifs TCG (booster, display, ETB / coffret dresseur d'élite, coffret, tripack, pokébox, mini-tin, deck…) et ne correspond pas à une liste d'exclusion (peluche, figurine, jeu vidéo, Switch, puzzle, vêtement, **et tous les accessoires** : protège-cartes, sleeves, classeur, portfolio, deckbox, tapis de jeu…). Règles dans un fichier de config versionné.
- **Détection** (état dans SQLite local sur la VM) :
  - `NEW` : `(site_id, external_id)` jamais vu.
  - `BACK_IN_STOCK` : vu indisponible au passage précédent, disponible maintenant.
  - Anti-clignotement : pas de second `BACK_IN_STOCK` pour un même produit dans les 30 min.
  - Les changements de prix sont stockés, sans notification.
  - **Premier passage d'une source** (base vide pour ce site) : on enregistre tout **sans alerter** (amorçage).
- **Publication** : pour chaque événement, écriture Firestore (`products/{id}` mis à jour + `events/{auto}` créé) puis envoi FCM au topic `alerts`. Les produits inchangés ne génèrent aucune écriture.
- **Santé** : par source, compteur d'échecs consécutifs, dernière réussite, dernière erreur, durée. Écrit dans `sites/{site_id}` **seulement quand l'état change** (ok → erreur, erreur → ok) ; plus un document `status/worker` avec un heartbeat toutes les 5 min. Après 5 échecs consécutifs, un événement `SITE_DOWN` (notification discrète).
- **Politesse** : 1 requête de listing par site et par minute max, User-Agent de navigateur courant, backoff exponentiel sur 403/429/5xx (jusqu'à 15 min), pas de contournement (cf. anti-objectifs).
- **Réglages lus depuis Firestore** : `config/settings` lu une fois par minute (≈ 1 440 lectures/jour) — sites activés, mots-clés prioritaires.
- **Secrets** : clé de compte de service Firebase sur la VM uniquement (`/etc/cardscalping/`), jamais dans le dépôt.

### 5.2 Modèle Firestore

| Collection / doc | Contenu | Écrit par |
|---|---|---|
| `products/{site_id}__{external_id}` | titre, url, prix, dispo, précommande, image, `first_seen`, `last_change` | worker |
| `events/{auto}` | type (`NEW`, `BACK_IN_STOCK`, `SITE_DOWN`), réf produit dénormalisée, `priority` (bool), `created_at` | worker |
| `sites/{site_id}` | nom, activé, `last_ok`, `last_error`, échecs consécutifs | worker (état), app (activé) |
| `config/settings` | mots-clés prioritaires, liste des sites activés | app |
| `status/worker` | heartbeat, version | worker |

Rétention : `events` purgés au-delà de 90 jours par le worker (une fois par jour).

**Sécurité** : l'app se connecte avec Firebase Auth (compte Google de Pickles) ; règles Firestore = lecture/écriture réservées à son UID. Le worker passe par l'Admin SDK (hors règles).

### 5.3 Notifications

- FCM, **topic `alerts`** : l'app s'y abonne au démarrage, pas de gestion de jetons côté worker.
- Deux canaux Android : **« Alertes prioritaires »** (importance max, son + vibration, contourne si possible le mode silencieux selon réglage système) pour les produits correspondant à un mot-clé prioritaire ; **« Alertes »** (importance haute) pour le reste ; **« Système »** (basse) pour `SITE_DOWN`.
- Message en mode *data + notification* ; un appui ouvre **directement l'URL produit** dans le navigateur (ou l'app du marchand si Android la propose).

### 5.4 App Flutter (Android)

Écrans :
1. **Flux** — événements en temps réel (plus récent en haut) : vignette, titre, prix, site, type (badge « Nouveau » / « Retour en stock » / « Précommande »), temps écoulé. Appui → page produit.
2. **Dispo maintenant** — produits actuellement disponibles, filtrables par site.
3. **Sites** — liste des sites avec pastille d'état (ok / erreur depuis X), interrupteur activé ; en tête, « dernier passage du script il y a X min » (heartbeat), en rouge au-delà de 10 min.
4. **Réglages** — mots-clés prioritaires, connexion Google.

Pile : Flutter stable, `firebase_core`, `cloud_firestore`, `firebase_auth` + Google Sign-In, `firebase_messaging`, `flutter_local_notifications` (canaux), `url_launcher`. Gestion d'état, navigation et structure : au choix du développeur, en restant simple (4 écrans).

### 5.5 Déploiement

- VM Oracle A1 Ubuntu 24.04 ARM64 ; Python 3.12 dans un venv ; `playwright install --with-deps chromium` (ARM64 supporté).
- Service `systemd` `cardscalping.service` (`Restart=always`), logs via `journald`.
- Mise à jour : `git pull` + `systemctl restart` (script `deploy.sh`).
- Le worker doit aussi tourner tel quel sur un PC (dev) avec un fichier `.env`.

### 5.6 Organisation du dépôt

```
worker/      # Python : sources/, detection, firestore, main
app/         # Flutter Android
docs/        # conception, plans, fiche par site
deploy/      # unit systemd, deploy.sh, notes Oracle
```

## 6. Démarche de construction proposée

1. **Repérage des sites** : pour chaque site, trouver la page de listing Pokémon TCG, déterminer HTTP/JSON vs navigateur, noter les protections. Résultat : `docs/sites.md`. Les sites bloquants sont marqués non supportés.
2. Worker en local avec 2 sites faciles + sortie console.
3. Firebase (Firestore + FCM) + app minimale (Flux + push).
4. Ajout des autres sites un par un.
5. Déploiement Oracle.
6. Écrans Sites / Dispo / Réglages.

## 7. Laissé au développeur

- Sélecteurs/endpoints précis de chaque site (issus du repérage).
- Choix des libs secondaires (parsing HTML, logs), structure interne du code.
- Style visuel de l'app.
- Valeurs fines (timeouts, nombre de workers parallèles).

## 8. Décisions prises par Claude (à vérifier par Pickles)

- Pas d'alerte au premier passage d'un site (amorçage silencieux).
- Anti-clignotement 30 min ; changements de prix enregistrés mais non notifiés.
- Pas d'heures silencieuses en v1 (les restocks tombent souvent la nuit).
- Connexion Google + règles Firestore limitées à ton compte.
- Maison de la Presse conservée sous réserve : retirée si le repérage montre qu'elle ne vend pas les cartes en ligne.
- Rétention des événements : 90 jours.

## 9. Décisions de Pickles

- Alerte seule, pas d'achat automatique (v1).
- Sites listés en §3 ; Amazon exclu.
- Script toutes les minutes + app Flutter Android synchronisée.
- Pas de coût mensuel → Oracle Always Free.
- **Produits scellés uniquement.**
- Grandes surfaces : magasins/drives du **Val-de-Marne (94)**.
- **Grandes surfaces (Leclerc, Carrefour, Auchan) abandonnées en v1** après repérage (2026-12-01) : protections anti-robot ou stock magasin inaccessible sans sélection de magasin. Voir `docs/sites.md`.
