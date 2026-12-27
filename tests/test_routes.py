import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["ATLAS_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["ATLAS_DEMO"] = "1"
# Mot de passe admin de test uniquement (jamais un defaut de l'application) :
# il permet aux tests de routes d'exercer les modifications en admin complet.
os.environ["ATLAS_DEMO_ADMIN_PASSWORD"] = "mot-de-passe-de-test-local"
import app as atlas
import db

client = atlas.app.test_client()

def csrf():
    with client.session_transaction() as s:
        return s.get("_csrf", "")

def login():
    client.get("/connexion")
    r = client.post("/connexion", data={"email": "admin@atlas.local",
                    "mot_de_passe": "mot-de-passe-de-test-local", "csrf_token": csrf()})
    assert r.status_code == 302
    client.get("/accueil")  # nouveau jeton CSRF apres regeneration de session

def post(url, **data):
    data["csrf_token"] = csrf()
    return client.post(url, data=data)

def salaire(employe_id):
    conn = db.connexion()
    v = db.executer(conn, "SELECT salaire FROM employes WHERE id=?", (employe_id,)).fetchone()["salaire"]
    conn.close(); return v

login()

def test_augmentation_approuvee_une_seule_fois():
    avant = salaire(2)
    post("/augmentations/1/approuver")
    post("/augmentations/1/approuver")  # double clic : aucun effet
    post("/augmentations/1/refuser")    # trop tard : aucun effet
    assert salaire(2) == avant + 800

def test_import_csv_valide_les_lignes():
    contenu = ("nom,prenom,cin,poste,departement,salaire\n"
               "Test,Valide,ZZ123456,Comptable,Finance,7000\n"
               "Test,CinFaux,notacin,Comptable,Finance,7000\n"
               "Test,Negatif,ZZ234567,Comptable,Finance,-5000\n"
               "Test,Nan,ZZ345678,Comptable,Finance,nan\n")
    post("/import", contenu=contenu)
    conn = db.connexion()
    noms = [r["prenom"] for r in db.executer(
        conn, "SELECT prenom FROM employes WHERE nom='Test'").fetchall()]
    conn.close()
    assert noms == ["Valide"]

def test_evaluation_note_bornee():
    post("/evaluations", employe_id="1", annee="2026", note="500", commentaire="")
    conn = db.connexion()
    comp = db.executer(conn, "SELECT competences FROM employes WHERE id=1").fetchone()["competences"]
    conn.close()
    assert comp == 100

def test_suppression_employe_sans_orphelins():
    post("/absences", employe_id="3", date="2026-12-05", jours="1", motif="x")
    post("/employes/3/supprimer")
    conn = db.connexion()
    for table in ("employes", "absences", "conges", "documents", "avances"):
        col = "id" if table == "employes" else "employe_id"
        n = db.executer(conn, f"SELECT COUNT(*) c FROM {table} WHERE {col}=3").fetchone()["c"]
        assert n == 0, table
    conn.close()

def test_export_csv_anti_injection():
    post("/saisie", nom="=HYPERLINK(evil)", prenom="Piege", cin="ZZ999999",
         salaire="5000", poste="Comptable", departement="Finance")
    r = client.get("/employes/export.csv")
    assert b"'=HYPERLINK" in r.data

def test_primes_dans_le_brut():
    from moteur import calculer_paie
    sans = calculer_paie(8500, 2, 0)
    avec = calculer_paie(8500, 2, 0, supplements=1000)
    assert avec["brut"] == sans["brut"] + 1000
    assert avec["net"] < sans["net"] + 1000  # cotisations et IR appliques


def test_demo_visiteur_lecture_seule_sans_mot_de_passe():
    visiteur = atlas.app.test_client()
    page = visiteur.get("/")
    assert page.status_code == 200
    assert ("admin"+"123").encode() not in page.data  # aucun identifiant public affiche
    with visiteur.session_transaction() as s:
        jeton = s.get("_csrf", "")
    r = visiteur.post("/demo", data={"csrf_token": jeton})
    assert r.status_code == 302  # entree en un clic, sans mot de passe
    assert visiteur.get("/accueil").status_code == 200
    with visiteur.session_transaction() as s:
        jeton = s.get("_csrf", "")
        assert s.get("demo_lecture_seule") is True
    avant = salaire(1)
    # Tentative de modification : refusee, aucune ecriture en base.
    visiteur.post("/employes/1/supprimer", data={"csrf_token": jeton})
    visiteur.post("/saisie", data={"csrf_token": jeton, "nom": "Intrus",
                  "prenom": "Demo", "cin": "ZZ111111", "salaire": "99999",
                  "poste": "X", "departement": "Y"})
    assert salaire(1) == avant
    conn = db.connexion()
    n = db.executer(conn, "SELECT COUNT(*) c FROM employes WHERE nom='Intrus'").fetchone()["c"]
    conn.close()
    assert n == 0
    # L'ancien mot de passe demo public ne connecte plus personne.
    autre = atlas.app.test_client()
    autre.get("/connexion")
    with autre.session_transaction() as s:
        jeton = s.get("_csrf", "")
    r = autre.post("/connexion", data={"email": "admin@atlas.local",
                   "mot_de_passe": "admin"+"123", "csrf_token": jeton})
    assert r.status_code == 200  # reste sur la page de connexion
