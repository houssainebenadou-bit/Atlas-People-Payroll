"""Acces base de donnees.
Production : PostgreSQL via DATABASE_URL (voir sql/schema_postgresql.sql).
Developpement local sans PostgreSQL : fichier SQLite, meme structure.
"""
import os, sqlite3
from datetime import date

DATABASE_URL = os.environ.get("DATABASE_URL", "")

def connexion():
    if DATABASE_URL.startswith("postgres"):
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    defaut = "/tmp/atlas.db" if os.environ.get("VERCEL") else "atlas.db"
    conn = sqlite3.connect(os.environ.get("ATLAS_DB", defaut), timeout=30)
    conn.row_factory = sqlite3.Row
    return conn

def executer(conn, sql, params=()):
    if DATABASE_URL.startswith("postgres"):
        sql = sql.replace("?", "%s")
    return conn.execute(sql, params)

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateurs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT, email TEXT UNIQUE,
  mot_de_passe TEXT, role TEXT DEFAULT 'employe');
CREATE TABLE IF NOT EXISTS employes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, utilisateur_id INTEGER,
  nom TEXT, prenom TEXT, cin TEXT UNIQUE, date_naissance TEXT, email TEXT,
  telephone TEXT, adresse TEXT, ville TEXT, contact_urgence TEXT, charges INTEGER DEFAULT 0,
  poste TEXT DEFAULT '', departement TEXT DEFAULT '', contrat TEXT DEFAULT 'CDI',
  date_embauche TEXT, salaire REAL DEFAULT 0, cnss TEXT DEFAULT '',
  absences INTEGER DEFAULT 0, competences INTEGER DEFAULT 0,
  experience INTEGER DEFAULT 0, formations INTEGER DEFAULT 0, anciennete INTEGER DEFAULT 0,
  statut TEXT DEFAULT 'En attente RH', source TEXT DEFAULT 'Employe');
CREATE TABLE IF NOT EXISTS absences (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  date TEXT, jours INTEGER DEFAULT 1, justifiee INTEGER DEFAULT 0, motif TEXT);
CREATE TABLE IF NOT EXISTS demandes_augmentation (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  montant REAL, raison TEXT, statut TEXT DEFAULT 'En attente');
CREATE TABLE IF NOT EXISTS evaluations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  annee INTEGER, note REAL, commentaire TEXT);
CREATE TABLE IF NOT EXISTS mobilite_refusee (
  employe_id INTEGER, poste_propose TEXT, PRIMARY KEY (employe_id, poste_propose));
CREATE TABLE IF NOT EXISTS candidats (
  id INTEGER PRIMARY KEY AUTOINCREMENT, nom TEXT, email TEXT, poste_vise TEXT,
  competences INTEGER DEFAULT 0, experience INTEGER DEFAULT 0, statut TEXT DEFAULT 'En cours');
CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY AUTOINCREMENT, acteur TEXT, action TEXT,
  date TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS pointages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  date TEXT, entree TEXT, sortie TEXT);
CREATE TABLE IF NOT EXISTS supplements (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  type TEXT, montant REAL, motif TEXT, mois TEXT);
CREATE TABLE IF NOT EXISTS avances (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  montant REAL, raison TEXT, statut TEXT DEFAULT 'En attente', mois TEXT);
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  type TEXT, nom TEXT, date TEXT DEFAULT CURRENT_TIMESTAMP, statut TEXT DEFAULT 'Recu',
  fichier_nom TEXT DEFAULT '', mime TEXT DEFAULT '', taille INTEGER DEFAULT 0, contenu BLOB);
CREATE TABLE IF NOT EXISTS tentatives_connexion (
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, date TEXT);
CREATE TABLE IF NOT EXISTS conges (
  id INTEGER PRIMARY KEY AUTOINCREMENT, employe_id INTEGER,
  debut TEXT, fin TEXT, motif TEXT, statut TEXT DEFAULT 'En attente');
"""
def _migrer_mois(conn, postgres=False):
    """Ajoute la colonne mois (AAAA-MM) aux anciennes bases et rattache les
    anciennes lignes au mois courant : elles ne compteront qu'une fois."""
    mois = date.today().strftime("%Y-%m")
    for table in ("supplements", "avances"):
        try:
            if postgres:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS mois TEXT")
            else:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN mois TEXT")
        except Exception:
            conn.rollback()
        marque = "%s" if postgres else "?"
        conn.execute(f"UPDATE {table} SET mois={marque} WHERE mois IS NULL", (mois,))
    conn.commit()

def _migrer_documents(conn, postgres=False):
    """Ajoute le stockage de fichier (contenu binaire) aux anciennes bases."""
    for colonne, type_sql in (("fichier_nom", "TEXT DEFAULT ''"), ("mime", "TEXT DEFAULT ''"),
                              ("taille", "INTEGER DEFAULT 0"),
                              ("contenu", "BYTEA" if postgres else "BLOB")):
        try:
            if postgres:
                conn.execute(f"ALTER TABLE documents ADD COLUMN IF NOT EXISTS {colonne} {type_sql}")
            else:
                conn.execute(f"ALTER TABLE documents ADD COLUMN {colonne} {type_sql}")
        except Exception:
            conn.rollback()
    conn.commit()

def initialiser():
    conn = connexion()
    if DATABASE_URL.startswith("postgres"):
        schema_pg = (SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
                           .replace("REAL", "DOUBLE PRECISION").replace("BLOB", "BYTEA"))
        for instruction in schema_pg.split(";"):
            if instruction.strip():
                conn.execute(instruction)
        conn.commit(); _migrer_mois(conn, postgres=True); _migrer_documents(conn, postgres=True)
        return conn
    conn.executescript(SCHEMA); conn.commit(); _migrer_mois(conn); _migrer_documents(conn)
    return conn
