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

## 4. Installer l'app et tester de bout en bout

1. GitHub → onglet **Actions** → dernier run « app-apk » vert → artefact **cardscalping-debug-apk** (zip contenant `app-debug.apk`). Télécharge-le sur le téléphone, décompresse, installe (autoriser les sources inconnues si Android le demande). Une version plus récente de la CI peut demander de désinstaller l'ancienne (même signature de debug non garantie).
2. Ouvre l'app, connecte-toi avec l'e-mail et le mot de passe créés dans la console, autorise les notifications.
3. Sur le PC, envoie un événement fictif :
   ```
   cd worker
   CARDSCALPING_PUBLISHER=firebase CARDSCALPING_FIREBASE_KEY=~/cardscalping-key.json python -m cardscalping.send_test_event
   ```
4. Attendu : la carte « TEST — Coffret Dresseur d'Élite… » apparaît dans le Flux en moins de 5 secondes, et une notification prioritaire arrive. Teste avec l'app ouverte, en arrière-plan, puis fermée (balayée) : un toucher sur la notification ouvre la page indiquée.
5. Si rien n'arrive : vérifie qu'un document est bien apparu dans `events` (console Firestore). S'il y est mais pas la notification : vérifie l'autorisation des notifications de l'app dans les réglages Android.
