# Atlas People Payroll

Application de gestion des salariés pour une PME marocaine : saisie des
informations par l'employé ou le RH, validation RH, paie marocaine
(CNSS, AMO, IR), détection d'anomalies et score GPEC.

![Tableau de bord](https://atlas-people-payroll-demo.vercel.app/captures/dashboard.jpg)

![Paie et analyse](https://atlas-people-payroll-demo.vercel.app/captures/paie.jpg)

- **Congés** : demande par l'employé, approbation/refus par le RH
- **Absences** : enregistrement RH, déduction automatique de la paie si non justifiée
- **Bulletin de paie** imprimable / PDF pour chaque employé

- **Mobilité interne** : Python propose un poste plus adapté aux employés excellents, le RH approuve (+10 % salaire) ou refuse
- **Demandes d'augmentation** avec simulation d'impact sur la paie et la masse salariale avant décision
- **Alerte risque de départ** : employé excellent mais sous-payé par rapport à la médiane
- **Plans de formation** proposés automatiquement aux profils en difficulté
- **Évaluations annuelles** qui alimentent les compétences et le score GPEC

- **Graphiques** : masse salariale par département et prévision 6 mois
- **Mode sombre** persistant
- **Notifications** : demandes en attente centralisées avec compteur
- **Recrutement** : candidats classés par matching Python compétences/expérience
- **Journal d'audit** : traçabilité de toutes les décisions RH

- **Rapport mensuel RH** imprimable pour la direction
- **Organigramme** par département
- **Calendrier** des congés et absences par mois

- **Fiche employé détaillée** : paie, score, congés, absences, évaluations, augmentations en une page
- **Import CSV** d'employés en masse
- **Cohérence totale** : un candidat retenu devient employé partout ; mobilité, augmentation, absence et évaluation se reflètent immédiatement dans la paie, le rapport et l'organigramme

- **Pointage** présence/retards
- **Heures supplémentaires & primes** intégrées au bulletin
- **Avances sur salaire** avec alerte 50 % et déduction automatique
- **Alertes ancienneté/contrats** et **simulation de recrutement** (impact masse salariale)

- **Coffre de documents** par employé : téléversement réel (PDF/PNG/JPG, 2 Mo max, stocké en base), téléchargement réservé au RH et à l'employé concerné, alerte dossiers incomplets (contrat manquant)

- **Page vitrine publique** de présentation avant connexion

- **Répertoire 360°** : toutes les informations de chaque employé au même endroit

## Application en ligne

https://atlas-people-payroll-demo.vercel.app — accès démo en un clic depuis la page d'accueil, en **lecture seule** et sans mot de passe partagé (données fictives, base PostgreSQL). Les visiteurs peuvent consulter tous les écrans, mais aucune modification n'est possible depuis la session démo.

## Technologies

- **HTML, CSS, JavaScript** — interface
- **Python (Flask)** — back-end et moteur de calcul (`moteur.py`)
- **PostgreSQL + SQL** — base de données (`sql/schema_postgresql.sql`)

Aucune dépendance à un constructeur de sites : le code est lisible,
modifiable et hébergeable partout.

## Lancer en local

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
ATLAS_DEMO=1 .venv/bin/python app.py
```

Ouvrir http://127.0.0.1:5000 puis cliquer « Essayer la démo » : session
visiteur en lecture seule, sans mot de passe (le compte démo n'est créé que
si `ATLAS_DEMO=1`). Pour tester les modifications en admin complet en local,
définir en plus `ATLAS_DEMO_ADMIN_PASSWORD` avec un mot de passe de votre
choix, puis se connecter avec l'e-mail `admin@atlas.local`.
Sans PostgreSQL, un fichier SQLite local est utilisé pour le développement.

## Production

Variables d'environnement obligatoires : `SECRET_KEY` (longue et aléatoire,
l'application refuse de démarrer sans elle en production) et `DATABASE_URL`.
`ATLAS_DEMO=1` uniquement pour une démo publique avec données fictives :
sans elle, aucun compte par défaut n'est créé. En mode démo, aucun mot de
passe admin public n'existe : les visiteurs entrent en lecture seule via le
bouton démo, et le mot de passe du compte démo est régénéré à chaque
démarrage (aléatoire et inconnu, sauf si le propriétaire définit
`ATLAS_DEMO_ADMIN_PASSWORD` dans les variables d'environnement — à ne
jamais publier). La création de compte est aussi désactivée en mode démo. Paie calculée avec le barème
IR de la loi de finances 2025, frais professionnels 35 %/25 % et
50 DH/mois par personne à charge (loi de finances 2026). Absences, primes
et avances comptent uniquement pour leur mois.

## Lancer avec PostgreSQL

```bash
docker compose up -d
DATABASE_URL=postgresql://atlas:atlas@localhost:5432/atlas .venv/bin/python app.py
```

## Rôles

- **Employé** : saisit ses informations personnelles, fiche « En attente RH ».
- **RH / Admin** : fiche complète (poste, contrat, salaire, CNSS),
  validation, refus, suppression, export CSV, paie et analyse.

## Méthodes

Les calculs ci-dessous sont des règles explicites codées dans
`moteur.py` — pas des modèles statistiques ou d'apprentissage automatique.

- **Score GPEC** (sur 100) : compétences × 0,40 + expérience plafonnée à
  10 ans × 2,5 + formations plafonnées à 8 × 2,5 + ancienneté plafonnée à
  10 ans × 1,5. Les pondérations sont des choix de conception, non
  calibrées sur des données réelles d'entreprise.
- **Détection d'anomalies** : CIN en double ; salaire supérieur à
  3 × la médiane des salaires ; absences ≥ 5 jours. Ce sont des seuils
  d'alerte simples : un salaire élevé légitime (direction, expertise rare)
  sera signalé, et une anomalie réelle sous les seuils ne le sera pas.
- **Prévision 6 mois** : masse salariale nette mensuelle actuelle × 3,
  puis × 1,02 pour les mois 4 à 6 (hausse forfaitaire de 2 % au mois 4).
  C'est une projection arithmétique, pas une prévision statistique : elle
  ignore recrutements, départs, saisonnalité et variations de primes.
- **Paie** : CNSS 4,48 % (plafond 6 000 DH), AMO 2,26 %, frais
  professionnels 35 % jusqu'à 6 500 DH brut puis 25 % (plafond
  2 916,67 DH), barème IR de la loi de finances 2025, réduction de
  50 DH/mois par personne à charge (max 6, loi de finances 2026),
  absence injustifiée déduite à salaire/26 par jour. Ces paramètres
  sont documentés dans l'en-tête de `moteur.py` et couverts par des
  tests, mais ils ne sont **pas validés par un expert paie ou un
  comptable** et aucun texte officiel n'est reproduit dans ce dépôt :
  vérifier contre les textes officiels en vigueur avant tout usage réel.

## Construction et rôle de l'IA

Atlas a été développé avec une assistance IA importante. Le propriétaire
du projet a défini le besoin, choisi la stack (HTML/CSS/JavaScript,
Python/Flask, PostgreSQL), arbitré les fonctionnalités et exigé la
cohérence totale entre les écrans ; il teste les parcours et décide des
publications. Le code a été en grande partie généré puis relu, corrigé et
testé (suite pytest, vérifications manuelles sur la démo). Ce dépôt est
donc une réalisation assistée par IA, dirigée et validée par son auteur,
et non du code entièrement écrit à la main.

## Tests

```bash
.venv/bin/python -m pytest tests -q
```

Données de démonstration fictives uniquement.

## Auteur et licence

Atlas People Payroll est porté par **El Houssaine Benadou** — direction
du produit, choix des fonctionnalités et validation des parcours, avec
une assistance IA importante pour le code (voir plus haut).
Contact : [houssainebenadou@gmail.com](mailto:houssainebenadou@gmail.com)
· [github.com/houssainebenadou-bit](https://github.com/houssainebenadou-bit)

© 2026 El Houssaine Benadou — code publié sous [licence MIT](LICENSE),
données de démonstration fictives uniquement.
