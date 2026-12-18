# Vinted Sniper — assistant de sourcing privé

Assistant personnel de détection de bonnes affaires spécialisé dans **Nike Running**, **Nike Tech Fleece** et
**Fear of God Essentials**. Il analyse les annonces, reconnaît les modèles (même mal orthographiés), compare
les prix, note chaque annonce sur 100, repère les ensembles complets et les annonces suspectes, puis
t'envoie les meilleures opportunités sur **ton Discord privé** (un seul utilisateur autorisé).
Un dashboard web sombre permet de tout consulter et de tout paramétrer.

---

## ⚠️ Collecte des annonces : ce qui est possible légalement

Vérifié en décembre 2026 :

- Les [Conditions d'utilisation de Vinted](https://www.vinted.fr/terms-and-conditions) interdisent l'usage de
  « bots, programmes de scraping, crawlers, spiders ».
- Le [robots.txt de Vinted](https://www.vinted.co.uk/robots.txt) interdit l'accès aux agents automatisés.
- Vinted ne propose **pas d'API publique** de recherche d'annonces.

**Le bot n'envoie donc jamais de requête automatique à Vinted** : pas de scraping, pas de contournement de
CAPTCHA ni de protections anti-bot, pas de faux comptes. La collecte est isolée dans `backend/scrapers/` et
passe par des **sources autorisées** :

| Source | Description |
|---|---|
| **Capture en un clic** | Un favori (bookmarklet) lit l'annonce que **tu** as ouverte dans ton navigateur et ouvre le formulaire du dashboard pré-rempli. Tu valides en un clic. |
| **Ajout manuel** | Formulaire du dashboard (lien + titre + prix + taille…). |
| **Dossier `data/inbox/`** | Dépose des fichiers JSON/CSV : ils sont lus à chaque cycle puis déplacés dans `data/processed/`. |
| **Upload JSON/CSV** | Depuis la page « Ajouter / Sources ». |
| **API `POST /api/ingest`** | Pour brancher un outil ou un fournisseur que tu as le droit d'utiliser (en-tête `X-Ingest-Key`). |
| **Flux HTTP autorisé** | `AUTHORIZED_FEED_URL` : un flux JSON d'un fournisseur sous licence, interrogé à chaque cycle. |
| **Liens de recherche Vinted** | Le bot génère des liens de recherche (variantes, fautes, coloris), triés du plus récent, que tu ouvres ou enregistres comme « recherches sauvegardées » dans l'app Vinted pour recevoir ses alertes natives. |

Si Vinted ouvre un jour une API officielle, il suffira d'écrire une nouvelle classe `BaseSource` : analyse,
scoring, notifications et dashboard restent inchangés.

---

## 1. Fonctionnalités terminées (et testées)

- **3 modules indépendants** (`backend/analyzers/`), activables/désactivables séparément :
  - *Nike Running* : plus de 30 modèles reconnus (Vomero 5/17/18/Plus/Roam, Vaporfly, Alphafly, Pegasus/Turbo/Trail/Premium/2005,
    Streakfly, Zoom Fly, Invincible, Infinity, Structure, Free Run, P-6000, Initiator, V2K Run, Spiridon…, plus le running vintage/rétro et les modèles non identifiés),
    **générations distinguées** (Pegasus 40 ≠ 41), pointure (sans confondre « Pegasus 40 » avec une pointure 40), boîte, état, couleur.
  - *Nike Tech Fleece* : veste / pantalon / hoodie / sweat / short / **ensemble** / **lot**, tailles haut et bas séparées
    (« veste M pantalon L »), génération (ancienne ≤ 2019 / 2020-2022 / nouvelle 2023+).
  - *Essentials* : hoodie / pantalon / sweat / t-shirt / short / manches longues / maille / ensemble / lot, collection
    (1977, FW22, Core…), nombre de pièces, rejet des « Essentials » d'autres marques (Nike Sportswear Essentials, Adidas…).
- **Texte robuste** : accents, mots collés (`vomero5`), abréviations (`tek`, `fog`, `ess`, `survet`), fautes
  (`vomeor`, `esentials`, `flece`) corrigées par correspondance floue (RapidFuzz).
- **Détection des annonces mal catégorisées** (catégorie de la source incohérente).
- **Comparaison des prix** avec des annonces réellement comparables : même modèle, même génération, même type,
  état voisin ; outliers retirés ; repli sur un prix « élargi » ajusté à l'état, puis sur un **prix de
  référence configurable**. La source utilisée est toujours affichée. Ce sont des **prix affichés**, jamais
  présentés comme des prix de vente.
- **Score sur 100** avec pondération propre à chaque catégorie : prix, état, demande, rareté, photos, fiabilité, couleur,
  défauts, risque ; bonus ensemble **seulement si le prix reste intéressant** ; **plafonds liés au prix** (au prix du
  marché, une annonce ne peut pas dépasser 59).
- **Analyse des risques** expliquée (prix anormalement bas, mots de contrefaçon, photos « internet », paiement hors
  plateforme, une seule photo, informations manquantes, marque incohérente, vendeur sans avis ou mal noté, republication) →
  *Risque faible / Vérification recommandée / Risque élevé*. Jamais de verdict « authentique » ou « faux ».
- **Analyse photo optionnelle, locale et gratuite** (Pillow + NumPy) : flou, couleurs dominantes, incohérence avec
  la couleur annoncée, photo catalogue sur fond blanc, niveau de confiance élevée / moyenne / faible.
- **Anti-doublons** : clé `(source, identifiant d'annonce)` ; aucune re-notification ; historique des prix ;
  **alerte dédiée de baisse de prix** (une seule fois par prix) ; suivi de disponibilité (vendu / réservé) et des modifications.
- **Bot Discord privé** (discord.py) : 12 commandes slash, embeds avec photo et bouton « VOIR L'ANNONCE »,
  6 types d'alertes, **mention prioritaire** (notification push) pour les opportunités exceptionnelles,
  limite horaire, espacement des envois, réessais, file d'attente reprise après redémarrage, journal des notifications.
- **Sécurité Discord sur 3 niveaux** : `interaction_check` global, check sur chaque commande, vérification backend
  dans chaque action ; commandes refusées en MP et sur tout autre serveur ; le bot quitte un serveur non autorisé ;
  mentions limitées à ton ID ; tokens masqués dans les logs.
- **Dashboard** (React + Tailwind, sombre, responsive) : Accueil, Opportunités, Nike Running, Nike Tech, Essentials,
  Statistiques, Historique, Ajouter / Sources (formulaire, capture, upload, liens de recherche), Paramètres.
- **API FastAPI** protégée par mot de passe (jeton JWT, limitation des tentatives de connexion, en-têtes de sécurité),
  validation Pydantic de toutes les entrées, export CSV (annonces et statistiques).
- **Statistiques** : annonces analysées par jour, par catégorie, opportunités, taux, prix moyen et médian, modèles les plus vus,
  baisses de prix, ensembles, alertes envoyées.
- **Surveillance asynchrone configurable** : fréquence, sources simultanées, annonces par cycle, pause/reprise.
- **Sauvegarde SQLite automatique** chaque jour (7 conservées) dans `data/backups/`.

## 2. Fonctionnalités nécessitant une configuration externe

| Fonction | Ce qu'il faut |
|---|---|
| Notifications et commandes Discord | Créer le bot et remplir les 4 variables `DISCORD_*` (voir §6–8) |
| Dashboard | `DASHBOARD_PASSWORD` + `SECRET_KEY` dans `.env` |
| API d'ingestion | `INGEST_API_KEY` |
| Flux de données automatique | `AUTHORIZED_FEED_URL` (+ `AUTHORIZED_FEED_TOKEN`) d'un fournisseur autorisé |
| Analyse photo | `IMAGE_ANALYSIS_ENABLED=true` (télécharge les photos des annonces importées) |
| PostgreSQL | `DATABASE_URL=postgresql+psycopg://…` + `pip install "psycopg[binary]"` |

## 3. Limitations (honnêtes)

- **Pas de surveillance automatique de Vinted** (interdite, voir plus haut). La réactivité dépend des sources :
  capture manuelle, import, ou flux autorisé. Les alertes natives des recherches sauvegardées Vinted restent le
  moyen le plus rapide d'être prévenu ; le bot sert ensuite à analyser et noter instantanément ce que tu captures.
- **Prix comparables = prix affichés** des annonces vues par le bot, pas des ventes réalisées (Vinted ne les publie pas).
  Tant que la base est petite, ce sont les **prix de référence** (estimations de départ à ajuster) qui servent.
- **Analyse photo** : heuristiques (flou, couleurs, fond blanc). Elle ne reconnaît pas un modèle sur photo et ne
  vérifie pas l'authenticité. La reconnaissance repose sur le texte. Un fournisseur de vision plus avancé peut
  être branché via `VisionProvider`.
- **Bookmarklet de capture** : il lit les balises standard de la page (`og:title`, `og:image`, JSON-LD Product).
  Il **n'a pas pu être testé sur une vraie page Vinted** depuis cet environnement : si un champ manque, complète-le dans le formulaire.
- **Bot Discord** : testé avec des objets simulés (sécurité, commandes, embeds, envoi) et contre la vraie API Discord avec un
  token invalide (erreur gérée proprement). **Pas encore testé avec ton vrai serveur** : il faut tes identifiants.
- **Docker** : `Dockerfile` et `docker-compose.yml` fournis mais **non testés** ici (pas de démon Docker disponible).
  Le lancement direct en Python est testé.
- Le score est une aide à la décision : **aucune garantie de revente ni de bénéfice**.

## 4. Installation

Prérequis : Python 3.11+ (testé en 3.13) et Node 18+ (testé en 22).

```bash
git clone <ton dépôt> && cd bot-vinted-
python3 -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
cp .env.example .env                 # puis édite .env (voir ci-dessous)
```

Génère les secrets :

```bash
python -c "import secrets;print('SECRET_KEY='+secrets.token_urlsafe(48))"
python -c "import secrets;print('INGEST_API_KEY='+secrets.token_urlsafe(32))"
```

## 5. Lancement

```bash
source .venv/bin/activate
python -m backend.main
```

Puis ouvre **http://127.0.0.1:8000**, connecte-toi avec `DASHBOARD_PASSWORD`. Un seul processus lance l'API, le dashboard, la surveillance et le bot Discord.

- Pour essayer tout de suite : page d'accueil → « charge le jeu de démonstration » (annonces fictives, clairement étiquetées).
- Docker (non testé ici) : `docker compose up -d --build`.
- Développement du frontend : `cd frontend && npm run dev` (http://localhost:5173, proxy vers l'API).
- Tests : `pytest -q`.
- Documentation de l'API : http://127.0.0.1:8000/api/docs.

> Le dashboard écoute sur `127.0.0.1` (ta machine uniquement). Pour y accéder depuis ton téléphone hors de chez toi,
> passe par un reverse-proxy **HTTPS** (Caddy, Tailscale…), jamais en HTTP exposé sur Internet.

## 6. Créer et connecter le bot Discord

1. Va sur https://discord.com/developers/applications → **New Application** (ex. « Vinted Sniper »).
2. Onglet **Bot** → **Reset Token** → copie le token dans `.env` : `DISCORD_BOT_TOKEN=...`
   **Ne le partage jamais** (ni dans un chat, ni dans Git ; `.env` est ignoré par Git).
3. Toujours dans **Bot** : désactive **Public Bot** (personne d'autre ne pourra l'inviter). Aucun « Privileged Gateway Intent » n'est nécessaire.
4. Onglet **OAuth2 → URL Generator** : coche les scopes `bot` et `applications.commands`, puis les permissions
   `View Channels`, `Send Messages`, `Embed Links`. Ouvre l'URL générée et invite le bot sur **ton serveur privé**.
5. Relance `python -m backend.main` : le log doit afficher `Discord connecté en tant que …` et
   `12 commandes slash synchronisées sur le serveur privé`.

## 7. Renseigner ton Discord User ID

1. Discord → Paramètres utilisateur → **Avancés** → active le **Mode développeur**.
2. Clic droit sur **ton nom** → **Copier l'identifiant utilisateur** → `.env` : `DISCORD_USER_ID=...`
3. Clic droit sur **ton serveur** → **Copier l'identifiant du serveur** → `DISCORD_GUILD_ID=...`

Seul cet utilisateur, sur ce serveur, peut utiliser les commandes. Tous les autres reçoivent « ⛔ Accès refusé ».
Si `DISCORD_USER_ID` est vide, **tout le monde** est refusé.

## 8. Configurer le salon privé

1. Crée un salon texte (ex. `#vinted-alertes`) → Modifier le salon → **Permissions** :
   retire `Voir le salon` à `@everyone`, ajoute ton compte et le bot avec `Voir le salon`, `Envoyer des messages`, `Intégrer des liens`.
2. Clic droit sur le salon → **Copier l'identifiant du salon** → `DISCORD_CHANNEL_ID=...`
3. Pour recevoir une notification push sur les opportunités exceptionnelles, laisse les notifications du serveur sur « @mentions » :
   le bot te mentionne dès que le score dépasse le seuil « Mention si score ≥ » (90 par défaut).

Le salon privé est une protection supplémentaire, pas la seule : chaque commande vérifie aussi ton identifiant.

Commandes : `/start` `/status` `/deals` `/nike` `/tech` `/essentials` `/stats` `/pause` `/resume` `/settings` `/help` `/search`.

## 9. Modifier les recherches et les filtres

Dashboard → **Paramètres** (enregistrement immédiat, sans redémarrage) :

- **Catégorie active / désactivée** (les autres continuent de tourner).
- **Mots-clés de recherche** (un par ligne) : ils produisent les liens de recherche Vinted de la page « Ajouter / Sources », avec variantes et fautes.
- **Tailles / pointures**, **états acceptés**, **couleurs à privilégier** (option « exclure les autres couleurs »),
  **modèles suivis** (Running), **types suivis** et « ensembles uniquement » (Tech / Essentials).
- **Score minimum** par catégorie, **pondération du score**, **mots exclus**, fréquence de surveillance,
  notifications (limite par heure, baisses de prix, ensembles, annonces à vérifier).
- Sur les pages de catégories et Opportunités, des **filtres d'affichage** (score, prix, taille, état, modèle, date, ensemble) permettent de chercher dans toutes les annonces.

Pour ajouter un modèle Nike Running reconnu : ajoute une ligne `ShoeModel(...)` dans `backend/analyzers/nike_analyzer.py`.

## 10. Modifier les prix maximum

Dashboard → **Paramètres** → bloc de la catégorie → **Prix maximum (€)**. Valeurs initiales :

| Nike Tech | | Essentials | | Nike Running | |
|---|---|---|---|---|---|
| Veste seule | 45 € | Hoodie | 65 € | Défaut | 90 € |
| Pantalon seul | 35 € | Pantalon | 55 € | Vomero 5 | 80 € |
| Hoodie seul | 40 € | Ensemble | 100 € | Pegasus | 50 € |
| Ensemble complet | 75 € | Sweat | 55 € | Alphafly | 130 € |

Tu peux ajouter un plafond par type de pièce ou par modèle (« + Ajouter un plafond »). Une annonce plus chère
**n'est pas exclue** : elle n'est retenue et notifiée que si son score atteint « Hors budget si score ≥ » (90 par défaut).
Les **prix de référence** (estimations utilisées tant que la base manque d'annonces comparables) se modifient en bas de la même page.

## 11. Résultats des tests

`pytest -q` → **101 tests réussis** (2026-12-18) :

| Fichier | Ce qui est vérifié |
|---|---|
| `test_nike.py` | 17 modèles avec fautes / mots collés / générations, pointure ≠ numéro de modèle, boîte, état, rejet des vêtements et autres marques |
| `test_nike_tech.py` | types de pièces, ensembles, lots, tailles haut/bas, génération, filtres (budget non excluant, taille, catégorie désactivée) |
| `test_essentials.py` | types, ensembles, rejet des « Essentials » d'autres marques, collections, annonces mal catégorisées |
| `test_prices.py` | médiane/moyenne des comparables, générations non mélangées, ajustement d'état, outliers, labels et cohérence du score, bonus ensemble conditionnel, signaux de risque |
| `test_duplicates.py` | pas de doublon ni de re-notification, alerte de baisse de prix unique, historique des prix, statut vendu, republication, limite horaire, journal, réessais |
| `test_discord_security.py` | refus des autres utilisateurs, serveurs et MP (3 niveaux), 12 commandes enregistrées avec check, embeds, mention limitée au propriétaire, masquage des tokens |
| `test_api.py` | authentification obligatoire, anti-bruteforce, parcours complet, filtres, CSV, paramètres modifiables et validés, ajout manuel, upload, clé d'ingestion |
| `test_sources.py` | import de fichiers, flux HTTP autorisé (simulé), format JSON Vinted, analyse photo locale (flou, couleur) |

Également vérifié manuellement : démarrage réel du serveur, parcours du dashboard dans Chromium (bureau et mobile, aucune erreur console),
connexion à l'API Discord avec un token invalide (refus géré, aucun secret dans les logs).

---

## Architecture

```
backend/
  main.py              API + dashboard + surveillance + bot (un seul processus)
  config.py            variables d'environnement (.env)
  app_settings.py      paramètres métier modifiables (persistés en base)
  database.py, models.py, scheduler.py, logging_setup.py
  scrapers/            base_scraper (interface), vinted_client (liens / format, sans requête), authorized_sources
  analyzers/           text_utils, nike_analyzer, nike_tech_analyzer, essentials_analyzer, apparel,
                       classifier, price_analyzer, image_analyzer, authenticity_analyzer
  services/            search_service (pipeline), deal_scoring, filters, duplicate_detector,
                       notification_service, alerts, keywords, stats_service, bot_actions
  notifications/       discord_bot, embeds, security
  api/                 routes, settings, auth, schemas
frontend/              React + Vite + Tailwind (build servi par FastAPI)
tests/                 pytest
data/                  base SQLite, inbox/, processed/, backups/, logs/, samples/
```

Format d'import JSON (liste ou `{"items": [...]}`), les clés usuelles du JSON Vinted sont aussi acceptées :

```json
[{"id": "4567890123", "url": "https://www.vinted.fr/items/4567890123-nike-vomero-5",
  "title": "Nike Vomero 5 silver", "price": 35, "size": "42", "condition": "Très bon état",
  "color": "argent", "brand": "Nike", "description": "Avec boîte", "photos": ["https://..."],
  "published_at": "2026-12-18T10:00:00Z", "seller": {"login": "pseudo", "rating": 4.9, "reviews_count": 31}}]
```
