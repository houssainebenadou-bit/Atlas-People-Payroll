# Atlas People Payroll

Application de gestion des salariés pour une PME marocaine : saisie des
informations par l'employé ou le RH, validation RH, paie marocaine
(CNSS, AMO, IR), détection d'anomalies et score GPEC.

![Tableau de bord](https://atlas-people-payroll-demo.vercel.app/static/capture-dashboard.png)

![Paie et analyse](https://atlas-people-payroll-demo.vercel.app/static/capture-paie.png)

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

## Démo en ligne

https://atlas-people-payroll-demo.vercel.app — compte démo : `admin@atlas.local` / `admin123` (données fictives, base PostgreSQL).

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

Ouvrir http://127.0.0.1:5000 — démo : `admin@atlas.local` / `admin123`
(le compte démo n'est créé que si `ATLAS_DEMO=1`).
Sans PostgreSQL, un fichier SQLite local est utilisé pour le développement.

## Production

Variables d'environnement obligatoires : `SECRET_KEY` (longue et aléatoire,
l'application refuse de démarrer sans elle en production) et `DATABASE_URL`.
`ATLAS_DEMO=1` uniquement pour une démo publique avec données fictives :
sans elle, aucun compte par défaut n'est créé. Paie calculée avec le barème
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

## Tests

```bash
.venv/bin/python -m pytest tests -q
```

Données de démonstration fictives uniquement.

## Auteur

El Houssaine Benadou
