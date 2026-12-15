-- Atlas People Payroll - schema PostgreSQL
CREATE TABLE IF NOT EXISTS utilisateurs (
  id SERIAL PRIMARY KEY, nom TEXT, email TEXT UNIQUE NOT NULL,
  mot_de_passe TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'employe'
  CHECK (role IN ('admin','rh','employe')));
CREATE TABLE IF NOT EXISTS employes (
  id SERIAL PRIMARY KEY,
  utilisateur_id INTEGER REFERENCES utilisateurs(id),
  nom TEXT NOT NULL, prenom TEXT NOT NULL, cin TEXT UNIQUE NOT NULL,
  date_naissance TEXT, ville TEXT, email TEXT, telephone TEXT, adresse TEXT,
  contact_urgence TEXT, charges INTEGER DEFAULT 0,
  poste TEXT DEFAULT '', departement TEXT DEFAULT '',
  contrat TEXT DEFAULT 'CDI', date_embauche TEXT,
  salaire DOUBLE PRECISION DEFAULT 0, cnss TEXT DEFAULT '',
  absences INTEGER DEFAULT 0, competences INTEGER DEFAULT 0,
  experience INTEGER DEFAULT 0, formations INTEGER DEFAULT 0,
  anciennete INTEGER DEFAULT 0,
  statut TEXT DEFAULT 'En attente RH', source TEXT DEFAULT 'Employe');
CREATE TABLE IF NOT EXISTS conges (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id),
  debut TEXT, fin TEXT, motif TEXT, statut TEXT DEFAULT 'En attente');

CREATE TABLE IF NOT EXISTS absences (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id),
  date TEXT, jours INTEGER DEFAULT 1, justifiee INTEGER DEFAULT 0, motif TEXT);

CREATE TABLE IF NOT EXISTS demandes_augmentation (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id),
  montant DOUBLE PRECISION, raison TEXT, statut TEXT DEFAULT 'En attente', mois TEXT);
CREATE TABLE IF NOT EXISTS evaluations (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id),
  annee INTEGER, note DOUBLE PRECISION, commentaire TEXT);
CREATE TABLE IF NOT EXISTS mobilite_refusee (
  employe_id INTEGER REFERENCES employes(id), poste_propose TEXT,
  PRIMARY KEY (employe_id, poste_propose));

CREATE TABLE IF NOT EXISTS candidats (
  id SERIAL PRIMARY KEY, nom TEXT, email TEXT, poste_vise TEXT,
  competences INTEGER DEFAULT 0, experience INTEGER DEFAULT 0, statut TEXT DEFAULT 'En cours');
CREATE TABLE IF NOT EXISTS journal (
  id SERIAL PRIMARY KEY, acteur TEXT, action TEXT, date TIMESTAMP DEFAULT NOW());

CREATE TABLE IF NOT EXISTS pointages (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id), date DATE, entree TEXT, sortie TEXT);
CREATE TABLE IF NOT EXISTS supplements (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id), type TEXT, montant DOUBLE PRECISION, motif TEXT, mois TEXT);
CREATE TABLE IF NOT EXISTS avances (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id), montant DOUBLE PRECISION, raison TEXT, statut TEXT DEFAULT 'En attente', mois TEXT);

CREATE TABLE IF NOT EXISTS documents (
  id SERIAL PRIMARY KEY, employe_id INTEGER REFERENCES employes(id),
  type TEXT, nom TEXT, date TIMESTAMP DEFAULT NOW(), statut TEXT DEFAULT 'Recu',
  fichier_nom TEXT DEFAULT '', mime TEXT DEFAULT '', taille INTEGER DEFAULT 0, contenu BYTEA);

CREATE TABLE IF NOT EXISTS tentatives_connexion (
  id SERIAL PRIMARY KEY, email TEXT, date TEXT);
