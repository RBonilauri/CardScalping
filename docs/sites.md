# Repérage des sites — CardScalping

*Repérage du 2026-12-01, fait dans Chrome (Claude in Chrome). Pour chaque site, on regarde la page vue dans le navigateur et la même URL demandée **sans cookies** (`fetch(..., {credentials: 'omit'})`). C'est la meilleure approximation de ce que reçoit le worker (`httpx`, sans exécuter de JavaScript).*

Règle appliquée (CLAUDE.md) : un site qui présente un défi anti-robot ou renvoie 403/429 sans cookies de navigateur est **non supporté**. On ne le contourne pas.

## Récapitulatif

| Ordre | Site | Statut | Méthode | Protection observée |
|---|---|---|---|---|
| 1 | JouéClub | **supporté** | HTML (sélecteurs) | aucune |
| 2 | King Jouet | **supporté** | JSON embarqué `__NUXT_DATA__` (devalue) | aucune |
| 3 | Micromania | à confirmer | HTML (SFCC) | Imperva/Incapsula : bloque après quelques requêtes rapprochées |
| 4 | Auchan | à confirmer | HTML + microdata | DataDome présent (non déclenché lors du test) |
| — | Fnac | non supporté | — | DataDome : 403 sans cookies |
| — | Cultura | non supporté | — | Cloudflare Turnstile, même dans un vrai navigateur |
| — | Smyths Toys | non supporté | — | Imperva : « Pardon Our Interruption » sans cookies |
| — | La Grande Récré | non supporté | — | Cloudflare Turnstile (`/verification`) |
| — | Maison de la Presse | non supporté | — | Cloudflare (« Vérification de sécurité ») sur tout le site |
| — | Leclerc | non supporté | — | e.leclerc : 403 (navigation puis requêtes) ; Leclerc Drive : DataDome |
| — | Carrefour | non supporté | — | 429 + défi Cloudflare sans cookies |
| — | Toys"R"Us | **retiré** | — | site France « en construction », pas de vente en ligne |

Conséquence pour les grandes surfaces du Val-de-Marne (94) : **aucune n'est exploitable proprement en v1**. Leclerc et Carrefour bloquent. Auchan sert son catalogue national, mais le stock d'un magasin précis demande de sélectionner un magasin (parcours « Choisir vos courses »), et DataDome est présent. Pas de magasins proposés tant que ce point n'est pas tranché (voir Auchan).

---

## JouéClub — supporté

- **Listing** : `https://www.joueclub.fr/contenu/resultat-de-recherche-produits.html?searchText=asmodee%20pokemon&sortBy=dateAdded.desc`
  - « ASMODEE POKEMON » est la marque affichée sur tous les produits JCC Pokémon : la recherche ne ramène que du JCC (pas de peluches ni de LEGO).
  - Tri `sortBy=dateAdded.desc` = « Par nouveauté » : les nouveautés arrivent en tête.
  - 25 produits par page (`pageSize`/`limit` ignorés). Une seule page suffit puisque le tri est par nouveauté.
- **Méthode** : HTML rendu côté serveur (Proximis). Pas de JSON-LD.
- **Sélecteurs** (une tuile = `.product-list .product`) :
  - titre : premier nœud texte de `a.product__title-card` (contient aussi `.product__brand-card` et `.product__ref-card`) ;
  - lien : `a.product__title-card[href]` (absolu) ;
  - identifiant : `.product__ref-card` → chiffres (« Ref : 41169934 ») ;
  - prix : `.main-price .price-value` (« 21,99 € ») ; parfois absent ;
  - dispo **web** : dans `.product__stock-card`, le bloc `.product__stockIcon-card` dont `.text` = « Web » : `span.u-color-success` « Disponible » / `span.u-color-danger` « Indisponible ». Le bloc « En magasin » est ignoré ;
  - image : `img` de `.product__imageLink`.
- **Ruptures** : affichées (pas masquées).
- **Fixture** : `worker/tests/fixtures/joueclub/listing.html`, reconstituée à partir de la structure observée. L'outil du navigateur bloquait l'export du HTML brut (`&amp;` pris pour une query string). Titres, refs, prix et dispo sont réels ; une tuile LEGO « Web disponible » a été ajoutée, car aucun produit Pokémon n'était dispo en ligne ce jour-là.

## King Jouet — supporté

- **Listing** : `https://www.king-jouet.com/jeux-jouets/jeux-societes/cartes-a-collectionner/pokemon/page1.htm` (catégorie Cartes à collectionner + filtre Héros Pokémon ; 16 produits, une page).
  - Tri disponible : ventes / prix seulement (pas de tri « nouveautés ») ; la page tient en entier.
- **Méthode** : app Nuxt 3. Dans le HTML, le prix et la dispo des tuiles sont vides (fragments chargés ensuite). Les données complètes sont dans `<script id="__NUXT_DATA__" type="application/json">`, au format *devalue* : un tableau plat où objets et listes référencent des indices ; les enveloppes `["ShallowReactive", i]` / `["Reactive", i]` pointent vers la valeur.
  - Chemin : `pinia.search.results.hits[]`.
  - Champs utilisés : `reference` (id), `libelle` (titre, espaces en tête), `link` (relatif), `prix` (nombre, €), `estDispoWeb` (bool), `isPreOrder` (bool), `imgSrc`, `licence` (« Pokemon »).
- **Attention** : certains titres ne contiennent pas « Pokémon » (ex. « Collection Création de Deck Miaouss-ex »). La source fournit `licence` comme catégorie au filtre (voir `ProductSnapshot.category`).
- **Fixture** : `worker/tests/fixtures/kingjouet/listing.html`, payload devalue reconstitué avec 11 hits réels. `isPreOrder` est forcé sur un produit pour couvrir le cas.

## Micromania — à confirmer

- **Listing candidat** : `https://www.micromania.fr/c/toutes-les-cartes-pokemon?srule=release-date` (59 produits, 20 par page ; `srule=release-date` = « Nouveautés » ; `sz=60` à tester). La page `/c/cartespokemon` est une page d'accueil de rayon (carrousels), pas un listing.
- **Méthode** : Salesforce Commerce Cloud, HTML serveur ; tuiles `div.product-grid div.product-tile[data-pid]`, lien `/p/<slug>-<pid>.html`. Les boutons des tuiles indiquent la dispo : « Ajouter au panier » (dispo), « Créer une alerte » (rupture), « Voir plus » (précommande ou autre).
- **Protection** : les premières requêtes sans cookies passent (200, 450–550 Ko). Après 5–6 requêtes rapprochées, Incapsula répond « Request unsuccessful » (200, < 1 Ko). À 1 requête/minute ça passe peut-être, mais à tester sur la VM avant d'écrire la source. Le worker doit traiter cette page comme un échec (`SiteError`) et non comme un listing vide.

## Auchan — à confirmer

- `https://www.auchan.fr/recherche?text=pokemon+booster` sans cookies : 200, ~630 Ko, tuiles `article.product-thumbnail` avec microdata (`itemprop=offers`, `meta[itemprop=price]`, `meta[itemprop=availability]`).
- Problèmes :
  1. résultats mêlés à des **vendeurs marketplace** (« Vendu par Multishop ») qui revendent au-dessus du prix ; à filtrer (`data-current-seller-type`, libellé vendeur) ;
  2. le stock **d'un magasin/drive du 94** exige de choisir un magasin (contexte de session). Sans cela, on ne voit que le catalogue national ;
  3. DataDome est chargé sur la page : risque de blocage dès que le volume augmente.
- Décision à prendre par Pickles : suivre le catalogue national Auchan (vendu par Auchan uniquement), ou abandonner.

## Sites non supportés

- **Fnac** : `ResultList.aspx?Search=…` → 403 + page DataDome sans cookies.
- **Cultura** : `search/results?search_query=…` → page Cloudflare « Un instant… » avec case Turnstile, même dans Chrome.
- **Smyths Toys** : HTML complet seulement avec cookies ; sans cookies → « Pardon Our Interruption » (Imperva).
- **La Grande Récré** : redirection vers `/verification` (Cloudflare Turnstile) sur la catégorie Cartes à collectionner.
- **Maison de la Presse** : défi Cloudflare dès la page d'accueil ; la vente en ligne de cartes n'a donc pas pu être vérifiée → retirée.
- **Leclerc** : `e.leclerc/recherche` → 403 (le premier appel sans cookies est passé, puis 403 partout) ; `leclercdrive.fr` charge DataDome.
- **Carrefour** : `carrefour.fr/s?q=…` → 429 + défi Cloudflare sans cookies.

## Toys"R"Us — retiré

`toysrus.fr` affiche « Notre site internet est en construction » : pas de catalogue en ligne.
