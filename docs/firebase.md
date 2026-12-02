# Configuration Firebase

Projet Firebase : `cardscalping` (plan gratuit Spark). App Android : `com.pickles.cardscalping`.

## 1. Console Firebase (une fois)

1. **Firestore Database** : créée en mode production.
2. **Authentication → Sign-in method** : activer **E-mail/Mot de passe**.
3. **Authentication → Users → Ajouter un utilisateur** : ton e-mail et un mot de passe. Copie son **UID** (colonne « Identifiant de l'utilisateur »).
4. **Firestore → Règles** : colle le contenu de `firebase/firestore.rules` en remplaçant `REMPLACER_PAR_UID` par ton UID, puis **Publier**. Sans cela, l'app ne peut rien lire.
5. **Paramètres du projet → Comptes de service → Générer une nouvelle clé privée**. Enregistre le fichier JSON **hors du dépôt** (par exemple `~/cardscalping-key.json`). Ne l'envoie à personne et ne le commite jamais.

## 2. Lancer le worker avec publication Firebase

```
cd worker
pip install -e .[firebase]
CARDSCALPING_PUBLISHER=firebase CARDSCALPING_FIREBASE_KEY=~/cardscalping-key.json python -m cardscalping.runner
```

Sans `CARDSCALPING_PUBLISHER`, le worker affiche les alertes dans la console (comportement par défaut).

Vérification : après un événement, un document apparaît dans la collection `events` de la console Firestore, et un document `products/<site>__<id>`.

## 3. Quotas Spark

Le worker n'écrit que sur événement (NEW / BACK_IN_STOCK / SITE_DOWN) : quelques dizaines d'écritures par jour, très loin de la limite de 20 000.
