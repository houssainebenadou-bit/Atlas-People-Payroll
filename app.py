"""Atlas People Payroll - HTML/CSS/JavaScript + Python (Flask) + PostgreSQL/SQL.
Espace de saisie employe/RH, paie marocaine, anomalies et score GPEC (moteur.py).
"""
import base64, csv, hmac, io, math, os, re, secrets
from datetime import date
from functools import wraps
from flask import Flask, Response, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import db
from moteur import (calculer_paie, detecter_anomalies, impact_augmentation, plan_formation,
                    prevision_masse_salariale, proposer_poste, risque_depart, score_candidat, score_gpec)

app = Flask(__name__)
_PRODUCTION = bool(os.environ.get("VERCEL")) or os.environ.get("ATLAS_ENV") == "production"
_SECRET = os.environ.get("SECRET_KEY")
if _PRODUCTION and not _SECRET:
    raise RuntimeError("SECRET_KEY manquante : definissez-la dans les variables "
                       "d'environnement avant de demarrer en production.")
app.secret_key = _SECRET or "dev-local-uniquement-jamais-en-production"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=_PRODUCTION or os.environ.get("ATLAS_COOKIE_SECURE") == "1",
)
DEMO = os.environ.get("ATLAS_DEMO") == "1"
# Compte de demonstration : aucun mot de passe par defaut public. L'acces
# visiteur passe par le bouton demo (session lecture seule, voir /demo).
# Le proprietaire peut definir ATLAS_DEMO_ADMIN_PASSWORD pour se connecter
# en admin complet ; sans elle, un mot de passe aleatoire inconnu est genere.
DEMO_ADMIN_EMAIL = "admin@atlas.local"
DEMO_ADMIN_PASSWORD = os.environ.get("ATLAS_DEMO_ADMIN_PASSWORD") or None
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024  # documents : 2 Mo max par fichier

def jeton_csrf():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]

@app.context_processor
def injecter_csrf_demo():
    return {"csrf_token": jeton_csrf, "demo": DEMO,
            "demo_lecture_seule": bool(session.get("demo_lecture_seule"))}

@app.before_request
def verifier_csrf():
    if request.method == "POST":
        attendu = session.get("_csrf", "")
        recu = request.form.get("csrf_token") or request.headers.get("X-CSRFToken", "")
        if not attendu or not hmac.compare_digest(attendu, recu):
            abort(403)
CIN_RE = re.compile(r"^[A-Za-z]{1,2}\d{5,6}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def utilisateur():
    return session.get("utilisateur")

def connexion_requise(f):
    @wraps(f)
    def wrapper(*a, **k):
        if not utilisateur(): return redirect(url_for("connexion"))
        return f(*a, **k)
    return wrapper

def rh_requis(f):
    @wraps(f)
    @connexion_requise
    def wrapper(*a, **k):
        if utilisateur()["role"] not in ("admin", "rh"):
            flash("Acces reserve au RH et a l'admin.", "erreur"); return redirect(url_for("saisie"))
        return f(*a, **k)
    return wrapper

def _hash_demo_admin():
    # Sans mot de passe defini par le proprietaire : aleatoire et inconnu,
    # donc aucune connexion par mot de passe n'est possible sur la demo.
    return generate_password_hash(DEMO_ADMIN_PASSWORD or secrets.token_urlsafe(32))

def semer_demo(conn):
    if not DEMO:
        return
    admin = db.executer(conn, "SELECT id FROM utilisateurs WHERE email=?",
                        (DEMO_ADMIN_EMAIL,)).fetchone()
    if admin:
        # Rotation a chaque demarrage : un ancien mot de passe demo public
        # ne fonctionne plus apres redeploiement.
        db.executer(conn, "UPDATE utilisateurs SET mot_de_passe=?, role='admin' WHERE id=?",
                    (_hash_demo_admin(), admin["id"]))
        conn.commit()
    if db.executer(conn, "SELECT COUNT(*) c FROM utilisateurs").fetchone()["c"]:
        if not admin:
            db.executer(conn, "INSERT INTO utilisateurs(nom,email,mot_de_passe,role) VALUES(?,?,?,?)",
                        ("Admin Atlas", DEMO_ADMIN_EMAIL, _hash_demo_admin(), "admin"))
            conn.commit()
        return
    db.executer(conn, "INSERT INTO utilisateurs(nom,email,mot_de_passe,role) VALUES(?,?,?,?)",
                ("Admin Atlas", DEMO_ADMIN_EMAIL, _hash_demo_admin(), "admin"))
    demo = [
        ("Bennani","Salma","AB123456","Comptable","Finance",8500,2,0,85,6,4,4),
        ("El Amrani","Youssef","CD234567","Commercial","Ventes",6200,1,2,70,3,2,2),
        ("Mansouri","Khadija","EF345678","Responsable RH","RH",9800,3,0,92,9,6,7),
    ]
    for nom,prenom,cin,poste,dept,salaire,charges,absences,comp,exp,form,anc in demo:
        db.executer(conn, """INSERT INTO employes(nom,prenom,cin,poste,departement,salaire,charges,
            absences,competences,experience,formations,anciennete,statut,source)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?, 'Validee','RH')""",
            (nom,prenom,cin,poste,dept,salaire,charges,absences,comp,exp,form,anc))
    ids = [r["id"] for r in db.executer(conn, "SELECT id FROM employes ORDER BY id").fetchall()]
    db.executer(conn, "INSERT INTO conges(employe_id,debut,fin,motif,statut) VALUES(?,?,?,?,?)",
                (ids[0], "2026-12-24", "2026-12-31", "Conge annuel", "En attente"))
    db.executer(conn, "INSERT INTO conges(employe_id,debut,fin,motif,statut) VALUES(?,?,?,?,?)",
                (ids[2], "2026-12-18", "2026-12-19", "Affaires familiales", "Approuve"))
    db.executer(conn, "INSERT INTO absences(employe_id,date,jours,justifiee,motif) VALUES(?,?,?,?,?)",
                (ids[1], "2026-12-10", 2, 0, "Non justifiee"))
    db.executer(conn, "INSERT INTO demandes_augmentation(employe_id,montant,raison,statut) VALUES(?,?,?,?)",
                (ids[1], 800, "Objectifs de vente depasses deux trimestres de suite", "En attente"))
    for nom,email,poste,comp,exp in [
        ("Sara Idrissi","sara@exemple.ma","Comptable",82,4),
        ("Omar Benali","omar@exemple.ma","Developpeur",90,5),
        ("Lina Amrani","lina@exemple.ma","Commercial",64,2)]:
        db.executer(conn, "INSERT INTO candidats(nom,email,poste_vise,competences,experience) VALUES(?,?,?,?,?)",
                    (nom,email,poste,comp,exp))
    conn.commit()

def nombre(valeur, defaut=0, mini=None, maxi=None):
    """Convertit une saisie en nombre sans jamais lever d'erreur."""
    try: n = float(valeur)
    except (TypeError, ValueError): n = float(defaut)
    if not math.isfinite(n): n = float(defaut)
    if mini is not None: n = max(n, mini)
    if maxi is not None: n = min(n, maxi)
    return n

def mois_courant():
    return date.today().strftime("%Y-%m")

def absences_mois(conn, employe_id, mois=None):
    """Jours d'absence injustifiee du mois (AAAA-MM), depuis la table absences."""
    r = db.executer(conn, """SELECT COALESCE(SUM(jours),0) s FROM absences
        WHERE employe_id=? AND justifiee=0 AND substr(date,1,7)=?""",
        (employe_id, mois or mois_courant())).fetchone()
    return int(r["s"] or 0)

def ajustements(employe_id, conn=None, mois=None):
    """Primes/heures sup. et avances approuvees DU MOIS uniquement."""
    propre = conn is None
    if propre: conn = db.connexion()
    mois = mois or mois_courant()
    plus = db.executer(conn, "SELECT COALESCE(SUM(montant),0) s FROM supplements WHERE employe_id=? AND mois=?", (employe_id, mois)).fetchone()["s"]
    moins = db.executer(conn, "SELECT COALESCE(SUM(montant),0) s FROM avances WHERE employe_id=? AND statut='Approuvee' AND mois=?", (employe_id, mois)).fetchone()["s"]
    if propre: conn.close()
    return round(float(plus),2), round(float(moins),2)

def paie_complete(conn, e):
    """Paie du mois courant : absences du mois, primes et avances du mois.
    e["absences"] devient le nombre de jours injustifies du mois."""
    e["absences"] = absences_mois(conn, e["id"])
    plus, moins = ajustements(e["id"], conn)
    paie = calculer_paie(e["salaire"], e["charges"], e["absences"], supplements=plus)
    paie["supplements"], paie["avances"] = plus, moins
    paie["net_final"] = round(paie["net"] - moins, 2)
    e["paie"] = paie
    return paie

def journaliser(conn, action):
    u = utilisateur()
    db.executer(conn, "INSERT INTO journal(acteur,action) VALUES(?,?)",
                (u["nom"] if u else "Systeme", action))

@app.context_processor
def injecter_notifications():
    if not utilisateur() or utilisateur()["role"] not in ("admin","rh"):
        return {"nb_notifications": 0}
    try:
        conn = db.connexion()
    except Exception:
        return {"nb_notifications": 0}
    n = 0
    for requete in ["SELECT COUNT(*) c FROM conges WHERE statut='En attente'",
                    "SELECT COUNT(*) c FROM demandes_augmentation WHERE statut='En attente'",
                    "SELECT COUNT(*) c FROM employes WHERE statut='En attente RH'",
                    "SELECT COUNT(*) c FROM avances WHERE statut='En attente'"]:
        n += db.executer(conn, requete).fetchone()["c"]
    conn.close()
    return {"nb_notifications": n}

_prepare = False
@app.before_request
def preparer():
    global _prepare
    if _prepare:
        return
    conn = db.initialiser(); semer_demo(conn); conn.close()
    _prepare = True

@app.before_request
def demo_lecture_seule():
    """Session demo visiteur : consultation uniquement, aucune modification.
    Seules la deconnexion, la reconnexion et la simulation (calcul sans
    ecriture en base) restent autorisees en POST."""
    if not session.get("demo_lecture_seule") or request.method != "POST":
        return
    if request.endpoint in ("deconnexion", "connexion", "demo", "simulation"):
        return
    flash("Demo en lecture seule : les modifications sont desactivees "
          "pour les visiteurs. Les donnees affichees sont fictives.", "erreur")
    retour = request.referrer
    if retour and retour.startswith(request.host_url):
        return redirect(retour)
    return redirect(url_for("accueil"))

@app.errorhandler(500)
def erreur_500(e):
    return ("<h1>Atlas People Payroll</h1><p>Une erreur temporaire est survenue. "
            "<a href='/'>Reessayer</a></p>"), 500

def conges_en_attente():
    conn = db.connexion()
    n = db.executer(conn, "SELECT COUNT(*) c FROM conges WHERE statut='En attente'").fetchone()["c"]
    conn.close(); return n

@app.route("/captures/<nom>.jpg")
def capture(nom):
    """Captures du README servies par l'application (voir captures.py)."""
    from captures import CAPTURES
    if nom not in CAPTURES:
        abort(404)
    return Response(base64.b64decode(CAPTURES[nom]), mimetype="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})

@app.route("/")
def vitrine():
    if session.get("utilisateur"):
        return redirect(url_for("accueil"))
    return render_template("vitrine.html")

@app.route("/accueil")
@connexion_requise
def accueil():
    conn = db.connexion()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes").fetchall()]
    valides = [e for e in employes if e["statut"] == "Validee"]
    for e in valides: paie_complete(conn, e)
    conn.close()
    total_net = sum(e["paie"]["net_final"] for e in valides)
    par_dept = {}
    for e in valides:
        net = e["paie"]["net_final"]
        par_dept[e["departement"] or "General"] = par_dept.get(e["departement"] or "General", 0) + net
    max_dept = max(par_dept.values()) if par_dept else 1
    graphique_dept = [{"nom": k, "valeur": round(v,2), "pct": round(v/max_dept*100)}
                      for k, v in sorted(par_dept.items(), key=lambda x: -x[1])]
    prev_mensuelle = [round(total_net * (1.02 if i >= 3 else 1), 2) for i in range(6)]
    max_prev = max(prev_mensuelle) if prev_mensuelle else 1
    graphique_prev = [{"mois": f"M{i+1}", "valeur": v, "pct": round(v/max_prev*100)}
                      for i, v in enumerate(prev_mensuelle)]
    return render_template("accueil.html", u=utilisateur(), nb=len(employes),
        graphique_dept=graphique_dept, graphique_prev=graphique_prev,
        attente=sum(e["statut"]=="En attente RH" for e in employes), conges_attente=conges_en_attente(),
        total_net=round(total_net,2), prevision=prevision_masse_salariale(total_net))

@app.route("/inscription", methods=["GET","POST"])
def inscription():
    if DEMO and request.method == "POST":
        flash("Demo en lecture seule : la creation de compte est desactivee "
              "sur la demonstration publique.", "erreur")
        return redirect(url_for("connexion"))
    if request.method == "POST":
        nom = (request.form.get("nom") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        mot_de_passe = request.form.get("mot_de_passe") or ""
        if len(nom) < 2: flash("Nom trop court.", "erreur")
        elif not EMAIL_RE.match(email): flash("Email invalide.", "erreur")
        elif len(mot_de_passe) < 8: flash("Mot de passe trop court : 8 caracteres minimum.", "erreur")
        else:
            conn = db.connexion()
            try:
                db.executer(conn, "INSERT INTO utilisateurs(nom,email,mot_de_passe,role) VALUES(?,?,?,'employe')",
                            (nom, email, generate_password_hash(mot_de_passe)))
                conn.commit(); flash("Compte employe cree, connectez-vous.", "ok")
                return redirect(url_for("connexion"))
            except Exception: flash("Cet email existe deja.", "erreur")
            finally: conn.close()
    return render_template("auth.html", mode="inscription")

@app.route("/connexion", methods=["GET","POST"])
def connexion():
    if request.method == "POST":
        from datetime import datetime, timedelta
        email = (request.form.get("email") or "").strip().lower()
        conn = db.connexion()
        limite = (datetime.now() - timedelta(minutes=15)).isoformat(timespec="seconds")
        echecs = db.executer(conn, """SELECT COUNT(*) c FROM tentatives_connexion
            WHERE email=? AND date>=?""", (email, limite)).fetchone()["c"]
        if echecs >= 5:
            conn.close()
            flash("Trop de tentatives : reessayez dans 15 minutes.", "erreur")
            return render_template("auth.html", mode="connexion")
        u = db.executer(conn, "SELECT * FROM utilisateurs WHERE email=?", (email,)).fetchone()
        if u and check_password_hash(u["mot_de_passe"], request.form.get("mot_de_passe") or ""):
            db.executer(conn, "DELETE FROM tentatives_connexion WHERE email=?", (email,))
            conn.commit(); conn.close()
            session.clear()  # nouvelle session a chaque connexion (anti-fixation)
            session["utilisateur"] = {"id": u["id"], "nom": u["nom"], "role": u["role"]}
            return redirect(url_for("accueil"))
        db.executer(conn, "INSERT INTO tentatives_connexion(email,date) VALUES(?,?)",
                    (email, datetime.now().isoformat(timespec="seconds")))
        conn.commit(); conn.close()
        flash("Email ou mot de passe incorrect.", "erreur")
    return render_template("auth.html", mode="connexion")

@app.route("/demo", methods=["POST"])
def demo():
    """Entree visiteur en un clic, sans mot de passe affiche ni partage :
    session admin en lecture seule sur des donnees fictives."""
    if not DEMO:
        abort(404)
    conn = db.connexion()
    u = db.executer(conn, "SELECT * FROM utilisateurs WHERE email=?",
                    (DEMO_ADMIN_EMAIL,)).fetchone()
    conn.close()
    if not u:
        abort(404)
    session.clear()
    session["utilisateur"] = {"id": u["id"], "nom": u["nom"], "role": u["role"]}
    session["demo_lecture_seule"] = True
    flash("Bienvenue dans la demo Atlas : consultation en lecture seule, "
          "donnees 100 % fictives.", "ok")
    return redirect(url_for("accueil"))

@app.route("/deconnexion", methods=["POST"])
def deconnexion():
    session.clear(); return redirect(url_for("connexion"))

@app.route("/saisie", methods=["GET","POST"])
@connexion_requise
def saisie():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    ma_fiche = None
    if not est_rh:
        r = db.executer(conn, "SELECT * FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
        ma_fiche = dict(r) if r else None
    if request.method == "POST":
        f = request.form
        cin = f["cin"].strip().upper()
        if not f["nom"].strip() or not f["prenom"].strip(): flash("Nom et prenom obligatoires.", "erreur")
        elif not CIN_RE.match(cin): flash("CIN invalide (ex. AB123456).", "erreur")
        elif f.get("email") and not EMAIL_RE.match(f["email"]): flash("Email invalide.", "erreur")
        elif est_rh and nombre(f.get("salaire")) < 0: flash("Salaire negatif impossible.", "erreur")
        else:
            valeurs = [f["nom"].strip(), f["prenom"].strip(), cin, f.get("date_naissance") or None,
                       f.get("email",""), f.get("telephone",""), f.get("adresse",""),
                       f.get("contact_urgence",""), int(nombre(f.get("charges"), 0, 0, 6))]
            try:
                if est_rh:
                    db.executer(conn, """INSERT INTO employes(nom,prenom,cin,date_naissance,email,telephone,
                        adresse,contact_urgence,charges,poste,departement,contrat,date_embauche,salaire,cnss,
                        competences,experience,formations,anciennete,statut,source)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'Validee','RH')""",
                        valeurs + [f.get("poste",""), f.get("departement",""), f.get("contrat","CDI"),
                        f.get("date_embauche") or None, nombre(f.get("salaire"), 0, 0), f.get("cnss",""),
                        int(nombre(f.get("competences"), 0, 0, 100)), int(nombre(f.get("experience"), 0, 0, 60)),
                        int(nombre(f.get("formations"), 0, 0, 50)), int(nombre(f.get("anciennete"), 0, 0, 60))])
                elif ma_fiche:
                    # Une fiche deja validee reste dans la paie pendant la correction.
                    statut = ma_fiche["statut"] if ma_fiche["statut"] == "Validee" else "En attente RH"
                    db.executer(conn, """UPDATE employes SET nom=?,prenom=?,cin=?,date_naissance=?,email=?,
                        telephone=?,adresse=?,contact_urgence=?,charges=?,statut=?
                        WHERE utilisateur_id=?""", valeurs + [statut, u["id"]])
                else:
                    db.executer(conn, """INSERT INTO employes(utilisateur_id,nom,prenom,cin,date_naissance,
                        email,telephone,adresse,contact_urgence,charges,statut,source)
                        VALUES(?,?,?,?,?,?,?,?,?,?,'En attente RH','Employe')""", [u["id"]] + valeurs)
                conn.commit(); flash("Fiche enregistree.", "ok"); conn.close()
                return redirect(url_for("employes") if est_rh else url_for("saisie"))
            except Exception:
                conn.rollback(); flash("Cette CIN existe deja.", "erreur")
    conn.close()
    return render_template("saisie.html", u=u, est_rh=est_rh, fiche=ma_fiche)

@app.route("/employes")
@rh_requis
def employes():
    q = request.args.get("q","").strip()
    conn = db.connexion()
    lignes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes ORDER BY statut, nom").fetchall()]
    conn.close()
    if q:
        lignes = [e for e in lignes if q.lower() in f"{e['nom']} {e['prenom']} {e['cin']} {e['poste']} {e['departement']}".lower()]
    return render_template("employes.html", u=utilisateur(), employes=lignes, q=q)

@app.route("/employes/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_employe(id, action):
    conn = db.connexion()
    if action == "valider": db.executer(conn, "UPDATE employes SET statut='Validee' WHERE id=?", (id,))
    elif action == "refuser": db.executer(conn, "UPDATE employes SET statut='Refusee' WHERE id=?", (id,))
    elif action == "supprimer":
        for table in ("absences","conges","demandes_augmentation","evaluations",
                      "mobilite_refusee","pointages","supplements","avances","documents"):
            db.executer(conn, f"DELETE FROM {table} WHERE employe_id=?", (id,))
        db.executer(conn, "DELETE FROM employes WHERE id=?", (id,))
    journaliser(conn, f"Employe #{id} : {action}")
    conn.commit(); conn.close(); return redirect(url_for("employes"))

@app.route("/employes/export.csv")
@rh_requis
def export_csv():
    conn = db.connexion()
    lignes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes ORDER BY nom").fetchall()]; conn.close()
    sortie = io.StringIO(); w = csv.writer(sortie)
    w.writerow(["nom","prenom","cin","poste","departement","contrat","salaire","statut","source"])
    def cellule(v):
        v = "" if v is None else str(v)
        return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v
    for e in lignes: w.writerow([cellule(e[k]) for k in ["nom","prenom","cin","poste","departement","contrat","salaire","statut","source"]])
    return Response(sortie.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=employes.csv"})

@app.route("/paie")
@rh_requis
def paie():
    conn = db.connexion()
    lignes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee' ORDER BY nom").fetchall()]
    for e in lignes:
        paie_complete(conn, e)
        e["score"] = score_gpec(e["competences"], e["experience"], e["formations"], e["anciennete"])
    conn.close()
    total = sum(e["paie"]["net_final"] for e in lignes)
    return render_template("paie.html", u=utilisateur(), employes=lignes, total=round(total,2),
        prevision=prevision_masse_salariale(total), anomalies=detecter_anomalies(lignes))


@app.route("/conges", methods=["GET","POST"])
@connexion_requise
def conges():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if est_rh: employe_id = int(nombre(f.get("employe_id"), 0, 0))
        else:
            r = db.executer(conn, "SELECT id FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
            employe_id = r["id"] if r else None
        if not employe_id: flash("Completez d'abord votre fiche employe.", "erreur")
        elif f["fin"] < f["debut"]: flash("La date de fin est avant le debut.", "erreur")
        else:
            db.executer(conn, "INSERT INTO conges(employe_id,debut,fin,motif,statut) VALUES(?,?,?,?,'En attente')",
                        (employe_id, f["debut"], f["fin"], f.get("motif","")))
            conn.commit(); flash("Demande de conge envoyee.", "ok")
            conn.close(); return redirect(url_for("conges"))
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT c.*, e.nom, e.prenom FROM conges c
            JOIN employes e ON e.id=c.employe_id ORDER BY c.statut, c.debut""").fetchall()]
        employes_liste = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT c.*, e.nom, e.prenom FROM conges c
            JOIN employes e ON e.id=c.employe_id WHERE e.utilisateur_id=? ORDER BY c.debut""", (u["id"],)).fetchall()]
        employes_liste = []
    conn.close()
    return render_template("conges.html", u=u, est_rh=est_rh, conges=lignes, employes=employes_liste)

@app.route("/conges/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_conge(id, action):
    statut = {"approuver":"Approuve", "refuser":"Refuse"}.get(action)
    if statut:
        conn = db.connexion()
        db.executer(conn, "UPDATE conges SET statut=? WHERE id=? AND statut='En attente'", (statut, id))
        journaliser(conn, f"Conge #{id} : {statut}")
        conn.commit(); conn.close()
    return redirect(url_for("conges"))

@app.route("/absences", methods=["GET","POST"])
@connexion_requise
def absences():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST" and est_rh:
        f = request.form
        db.executer(conn, "INSERT INTO absences(employe_id,date,jours,justifiee,motif) VALUES(?,?,?,?,?)",
                    (int(nombre(f.get("employe_id"), 0, 0)), f["date"], int(nombre(f.get("jours"), 1, 1, 31)),
                     1 if f.get("justifiee") else 0, f.get("motif","")))
        conn.commit(); flash("Absence enregistree (deduite de la paie du mois si non justifiee).", "ok")
        conn.close(); return redirect(url_for("absences"))
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT a.*, e.nom, e.prenom FROM absences a
            JOIN employes e ON e.id=a.employe_id ORDER BY a.date DESC""").fetchall()]
        employes_liste = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT a.*, e.nom, e.prenom FROM absences a
            JOIN employes e ON e.id=a.employe_id WHERE e.utilisateur_id=? ORDER BY a.date DESC""", (u["id"],)).fetchall()]
        employes_liste = []
    conn.close()
    return render_template("absences.html", u=u, est_rh=est_rh, absences=lignes, employes=employes_liste)

@app.route("/bulletin/<int:id>")
@connexion_requise
def bulletin(id):
    u = utilisateur()
    conn = db.connexion()
    r = db.executer(conn, "SELECT * FROM employes WHERE id=?", (id,)).fetchone()
    if not r: conn.close(); flash("Employe introuvable.", "erreur"); return redirect(url_for("accueil"))
    e = dict(r)
    if u["role"] not in ("admin","rh") and e["utilisateur_id"] != u["id"]:
        conn.close(); flash("Acces refuse.", "erreur"); return redirect(url_for("saisie"))
    paie = paie_complete(conn, e); conn.close()
    return render_template("bulletin.html", u=u, e=e, paie=paie)


@app.route("/mobilite")
@rh_requis
def mobilite():
    conn = db.connexion()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee' ORDER BY nom").fetchall()]
    refusees = {(r["employe_id"], r["poste_propose"]) for r in
                db.executer(conn, "SELECT * FROM mobilite_refusee").fetchall()}
    conn.close()
    propositions, formations = [], []
    for e in employes:
        prop = proposer_poste(e)
        if prop and (e["id"], prop["poste_propose"]) not in refusees:
            propositions.append({"employe": e, **prop})
        form = plan_formation(e)
        if form: formations.append({"employe": e, **form})
    return render_template("mobilite.html", u=utilisateur(), propositions=propositions,
        alertes=risque_depart(employes), formations=formations)

@app.route("/mobilite/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_mobilite(id, action):
    poste = request.form.get("poste_propose","")
    conn = db.connexion()
    if action == "approuver":
        emp = db.executer(conn, "SELECT salaire, poste FROM employes WHERE id=?", (id,)).fetchone()
        if emp and (emp["poste"] or "") == poste:
            flash("Mobilite deja appliquee pour ce poste.", "erreur")
            conn.close(); return redirect(url_for("mobilite"))
        nouveau = round((emp["salaire"] or 0) * 1.10, 2) if emp else 0
        db.executer(conn, "UPDATE employes SET poste=?, salaire=? WHERE id=?", (poste, nouveau, id))
        journaliser(conn, f"Mobilite employe #{id} -> {poste} (+10 % salaire)")
        flash("Mobilite approuvee : nouveau poste et +10 % de salaire.", "ok")
    elif action == "refuser":
        deja = db.executer(conn, "SELECT 1 FROM mobilite_refusee WHERE employe_id=? AND poste_propose=?",
                           (id, poste)).fetchone()
        if not deja:
            db.executer(conn, "INSERT INTO mobilite_refusee(employe_id,poste_propose) VALUES(?,?)", (id, poste))
        flash("Proposition refusee.", "ok")
    conn.commit(); conn.close(); return redirect(url_for("mobilite"))

@app.route("/augmentations", methods=["GET","POST"])
@connexion_requise
def augmentations():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if est_rh: employe_id = int(nombre(f.get("employe_id"), 0, 0))
        else:
            r = db.executer(conn, "SELECT id FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
            employe_id = r["id"] if r else None
        if not employe_id: flash("Completez d'abord votre fiche employe.", "erreur")
        elif nombre(f.get("montant")) <= 0: flash("Montant invalide.", "erreur")
        else:
            db.executer(conn, "INSERT INTO demandes_augmentation(employe_id,montant,raison) VALUES(?,?,?)",
                        (employe_id, nombre(f.get("montant")), f.get("raison","")))
            conn.commit(); flash("Demande d'augmentation envoyee.", "ok")
            conn.close(); return redirect(url_for("augmentations"))
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee'").fetchall()]
    total_net = sum(paie_complete(conn, e)["net_final"] for e in employes)
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT d.*, e.nom, e.prenom, e.salaire, e.charges, e.absences
            FROM demandes_augmentation d JOIN employes e ON e.id=d.employe_id ORDER BY d.statut, d.id DESC""").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT d.*, e.nom, e.prenom, e.salaire, e.charges, e.absences
            FROM demandes_augmentation d JOIN employes e ON e.id=d.employe_id
            WHERE e.utilisateur_id=? ORDER BY d.id DESC""", (u["id"],)).fetchall()]
    for d in lignes:
        d["absences"] = absences_mois(conn, d["employe_id"])
        d["impact"] = impact_augmentation(d, d["montant"], total_net)
    conn.close()
    return render_template("augmentations.html", u=u, est_rh=est_rh, demandes=lignes, employes=employes)

@app.route("/augmentations/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_augmentation(id, action):
    conn = db.connexion()
    d = db.executer(conn, "SELECT * FROM demandes_augmentation WHERE id=?", (id,)).fetchone()
    if d and d["statut"] == "En attente" and action == "approuver":
        db.executer(conn, "UPDATE employes SET salaire=salaire+? WHERE id=?", (d["montant"], d["employe_id"]))
        db.executer(conn, "UPDATE demandes_augmentation SET statut='Approuvee' WHERE id=?", (id,))
        journaliser(conn, f"Augmentation approuvee : +{d['montant']} DH employe #{d['employe_id']}")
        flash("Augmentation approuvee et appliquee a la paie.", "ok")
    elif d and d["statut"] == "En attente" and action == "refuser":
        db.executer(conn, "UPDATE demandes_augmentation SET statut='Refusee' WHERE id=?", (id,))
    conn.commit(); conn.close(); return redirect(url_for("augmentations"))

@app.route("/evaluations", methods=["GET","POST"])
@connexion_requise
def evaluations():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST" and est_rh:
        f = request.form; note = nombre(f.get("note"), 0, 0, 5)
        employe_id = int(nombre(f.get("employe_id"), 0, 0))
        db.executer(conn, "INSERT INTO evaluations(employe_id,annee,note,commentaire) VALUES(?,?,?,?)",
                    (employe_id, int(nombre(f.get("annee"), 2026, 2000, 2100)), note, f.get("commentaire","")))
        db.executer(conn, "UPDATE employes SET competences=? WHERE id=?",
                    (round(note * 20), employe_id))
        conn.commit(); flash("Evaluation enregistree : competences et score GPEC mis a jour.", "ok")
        conn.close(); return redirect(url_for("evaluations"))
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT ev.*, e.nom, e.prenom FROM evaluations ev
            JOIN employes e ON e.id=ev.employe_id ORDER BY ev.annee DESC, ev.id DESC""").fetchall()]
        employes = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT ev.*, e.nom, e.prenom FROM evaluations ev
            JOIN employes e ON e.id=ev.employe_id WHERE e.utilisateur_id=? ORDER BY ev.annee DESC""", (u["id"],)).fetchall()]
        employes = []
    conn.close()
    return render_template("evaluations.html", u=u, est_rh=est_rh, evaluations=lignes, employes=employes)


@app.route("/notifications")
@rh_requis
def notifications():
    conn = db.connexion()
    items = []
    for r in db.executer(conn, """SELECT c.id, e.nom, e.prenom FROM conges c
            JOIN employes e ON e.id=c.employe_id WHERE c.statut='En attente'""").fetchall():
        items.append({"texte": f"Demande de conge de {r['nom']} {r['prenom']}", "lien": "/conges"})
    for r in db.executer(conn, """SELECT d.montant, e.nom, e.prenom FROM demandes_augmentation d
            JOIN employes e ON e.id=d.employe_id WHERE d.statut='En attente'""").fetchall():
        items.append({"texte": f"Augmentation demandee par {r['nom']} {r['prenom']} (+{r['montant']} DH)",
                      "lien": "/augmentations"})
    for r in db.executer(conn, "SELECT nom, prenom FROM employes WHERE statut='En attente RH'").fetchall():
        items.append({"texte": f"Fiche employe a valider : {r['nom']} {r['prenom']}", "lien": "/employes"})
    for r in db.executer(conn, """SELECT a.montant, e.nom, e.prenom FROM avances a
            JOIN employes e ON e.id=a.employe_id WHERE a.statut='En attente'""").fetchall():
        items.append({"texte": f"Avance demandee par {r['nom']} {r['prenom']} ({r['montant']} DH)",
                      "lien": "/avances"})
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee'").fetchall()]
    conn.close()
    for e in employes:
        prop = proposer_poste(e)
        if prop:
            items.append({"texte": f"Mobilite proposee : {e['nom']} {e['prenom']} -> {prop['poste_propose']}",
                          "lien": "/mobilite"})
    return render_template("notifications.html", u=utilisateur(), items=items)

@app.route("/recrutement", methods=["GET","POST"])
@rh_requis
def recrutement():
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        db.executer(conn, "INSERT INTO candidats(nom,email,poste_vise,competences,experience) VALUES(?,?,?,?,?)",
                    (f["nom"], f.get("email",""), f["poste_vise"],
                     int(nombre(f.get("competences"), 0, 0, 100)), int(nombre(f.get("experience"), 0, 0, 60))))
        journaliser(conn, f"Nouveau candidat : {f['nom']} ({f['poste_vise']})")
        conn.commit(); flash("Candidat ajoute, classement mis a jour.", "ok")
        conn.close(); return redirect(url_for("recrutement"))
    lignes = [dict(r) for r in db.executer(conn, "SELECT * FROM candidats").fetchall()]
    conn.close()
    for c in lignes:
        c["score"], c["requis"] = score_candidat(c)
    lignes.sort(key=lambda c: -c["score"])
    return render_template("recrutement.html", u=utilisateur(), candidats=lignes)

@app.route("/recrutement/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_candidat(id, action):
    conn = db.connexion()
    statut = {"retenir":"Retenu", "refuser":"Refuse"}.get(action)
    actuel = db.executer(conn, "SELECT statut FROM candidats WHERE id=?", (id,)).fetchone()
    if statut and actuel and actuel["statut"] == "En cours":
        db.executer(conn, "UPDATE candidats SET statut=? WHERE id=?", (statut, id))
        journaliser(conn, f"Candidat #{id} : {statut}")
        if statut == "Retenu":
            c = db.executer(conn, "SELECT * FROM candidats WHERE id=?", (id,)).fetchone()
            parties = c["nom"].split(" ", 1)
            salaires = {"Comptable":7000,"Commercial":6000,"Responsable RH":10000,
                        "Developpeur":11000,"Assistant administratif":5000}
            cin = (request.form.get("cin") or "").strip().upper()
            salaire = nombre(request.form.get("salaire"))
            contrat = request.form.get("contrat") or "CDI"
            date_embauche = request.form.get("date_embauche") or date.today().isoformat()
            try: date.fromisoformat(date_embauche)
            except ValueError: date_embauche = date.today().isoformat()
            if contrat not in ("CDI", "CDD", "Stage", "Freelance"): contrat = "CDI"
            if not re.fullmatch(r"[A-Z]{1,2}[0-9]{5,7}", cin) or salaire <= 0:
                flash("Pour retenir un candidat, saisissez son vrai CIN et le salaire convenu.", "erreur")
                conn.close(); return redirect(url_for("recrutement"))
            depts = {"Comptable":"Finance","Commercial":"Ventes","Responsable RH":"RH",
                     "Developpeur":"Informatique","Assistant administratif":"Administration"}
            try:
                db.executer(conn, """INSERT INTO employes(nom,prenom,cin,email,poste,departement,
                    contrat,date_embauche,salaire,competences,experience,statut,source)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,'Validee','Recrutement')""",
                    (parties[1] if len(parties)>1 else parties[0], parties[0], cin, c["email"],
                     c["poste_vise"], depts.get(c["poste_vise"],"General"),
                     contrat, date_embauche, salaire, c["competences"], c["experience"]))
                journaliser(conn, f"Candidat retenu devenu employe : {c['nom']} ({c['poste_vise']})")
                flash("Candidat retenu : fiche employe creee, visible partout (paie, organigramme, mobilite).", "ok")
            except Exception:
                conn.rollback()
                flash("Candidat retenu, mais fiche deja existante.", "erreur")
        conn.commit()
    conn.close(); return redirect(url_for("recrutement"))

@app.route("/journal")
@rh_requis
def journal():
    conn = db.connexion()
    lignes = [dict(r) for r in db.executer(conn, "SELECT * FROM journal ORDER BY id DESC LIMIT 100").fetchall()]
    conn.close()
    return render_template("journal.html", u=utilisateur(), lignes=lignes)


@app.route("/rapport")
@rh_requis
def rapport():
    conn = db.connexion()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee' ORDER BY nom").fetchall()]
    conges = [dict(r) for r in db.executer(conn, """SELECT c.*, e.nom, e.prenom FROM conges c
        JOIN employes e ON e.id=c.employe_id ORDER BY c.debut""").fetchall()]
    absences = [dict(r) for r in db.executer(conn, """SELECT a.*, e.nom, e.prenom FROM absences a
        JOIN employes e ON e.id=a.employe_id ORDER BY a.date DESC""").fetchall()]
    for e in employes:
        paie_complete(conn, e)
        e["score"] = score_gpec(e["competences"], e["experience"], e["formations"], e["anciennete"])
    conn.close()
    total = sum(e["paie"]["net_final"] for e in employes)
    return render_template("rapport.html", u=utilisateur(), employes=employes, conges=conges,
        absences=absences, total=round(total,2), prevision=prevision_masse_salariale(total),
        anomalies=detecter_anomalies(employes), alertes=risque_depart(employes))

@app.route("/organigramme")
@connexion_requise
def organigramme():
    conn = db.connexion()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee' ORDER BY departement, salaire DESC").fetchall()]
    conn.close()
    departements = {}
    for e in employes:
        departements.setdefault(e["departement"] or "General", []).append(e)
    return render_template("organigramme.html", u=utilisateur(), departements=departements)

@app.route("/calendrier")
@connexion_requise
def calendrier():
    from datetime import date
    u = utilisateur()
    filtre, params = "", ()
    if u["role"] not in ("admin", "rh"):  # un employe ne voit que ses propres conges/absences
        filtre, params = " WHERE e.utilisateur_id=?", (u["id"],)
    conn = db.connexion()
    conges = [dict(r) for r in db.executer(conn, f"""SELECT c.*, e.nom, e.prenom FROM conges c
        JOIN employes e ON e.id=c.employe_id{filtre} ORDER BY c.debut""", params).fetchall()]
    absences = [dict(r) for r in db.executer(conn, f"""SELECT a.*, e.nom, e.prenom FROM absences a
        JOIN employes e ON e.id=a.employe_id{filtre} ORDER BY a.date""", params).fetchall()]
    conn.close()
    def parse(v):
        try: return date.fromisoformat(str(v)[:10])
        except Exception: return None
    dates = [d for d in [parse(c["debut"]) for c in conges] + [parse(c["fin"]) for c in conges]
             + [parse(a["date"]) for a in absences] if d]
    gantt = []
    if dates:
        debut, fin = min(dates), max(dates)
        total = max((fin - debut).days, 1)
        for c in conges:
            d1, d2 = parse(c["debut"]), parse(c["fin"])
            if not d1 or not d2: continue
            gantt.append({"nom": f"{c['nom']} {c['prenom']}", "type": "Conge",
                "debut": c["debut"], "fin": c["fin"], "statut": c["statut"],
                "gauche": round((d1-debut).days/total*100,1),
                "largeur": max(round(((d2-d1).days+1)/total*100,1), 2)})
        for a in absences:
            d1 = parse(a["date"])
            if not d1: continue
            gantt.append({"nom": f"{a['nom']} {a['prenom']}", "type": "Absence",
                "debut": a["date"], "fin": a["date"],
                "statut": "Justifiee" if a["justifiee"] else "Non justifiee",
                "gauche": round((d1-debut).days/total*100,1), "largeur": 2})
        gantt.sort(key=lambda g: g["debut"])
        periode = f"{debut} -> {fin}"
    else:
        periode = ""
    return render_template("calendrier.html", u=utilisateur(), gantt=gantt, periode=periode)


@app.route("/presence", methods=["GET","POST"])
@connexion_requise
def presence():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if est_rh: employe_id = int(nombre(f.get("employe_id"), 0, 0))
        else:
            r = db.executer(conn, "SELECT id FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
            employe_id = r["id"] if r else None
        if employe_id:
            db.executer(conn, "INSERT INTO pointages(employe_id,date,entree,sortie) VALUES(?,?,?,?)",
                        (employe_id, f["date"], f.get("entree",""), f.get("sortie","")))
            conn.commit(); flash("Pointage enregistre.", "ok")
            conn.close(); return redirect(url_for("presence"))
        flash("Completez d'abord votre fiche employe.", "erreur")
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT p.*, e.nom, e.prenom FROM pointages p
            JOIN employes e ON e.id=p.employe_id ORDER BY p.date DESC, p.entree""").fetchall()]
        employes = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT p.*, e.nom, e.prenom FROM pointages p
            JOIN employes e ON e.id=p.employe_id WHERE e.utilisateur_id=? ORDER BY p.date DESC""", (u["id"],)).fetchall()]
        employes = []
    conn.close()
    return render_template("presence.html", u=u, est_rh=est_rh, pointages=lignes, employes=employes)

@app.route("/supplements", methods=["GET","POST"])
@rh_requis
def supplements():
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if nombre(f.get("montant")) <= 0:
            flash("Montant invalide : il doit etre positif.", "erreur"); conn.close()
            return redirect(url_for("supplements"))
        db.executer(conn, "INSERT INTO supplements(employe_id,type,montant,motif,mois) VALUES(?,?,?,?,?)",
                    (int(nombre(f.get("employe_id"), 0, 0)), f["type"], nombre(f.get("montant")), f.get("motif",""), mois_courant()))
        journaliser(conn, f"Supplement {f['type']} +{f['montant']} DH employe #{f['employe_id']}")
        conn.commit(); flash("Supplement ajoute : il apparait dans le bulletin de paie.", "ok")
        conn.close(); return redirect(url_for("supplements"))
    lignes = [dict(r) for r in db.executer(conn, """SELECT s.*, e.nom, e.prenom FROM supplements s
        JOIN employes e ON e.id=s.employe_id ORDER BY s.id DESC""").fetchall()]
    employes = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    conn.close()
    return render_template("supplements.html", u=utilisateur(), supplements=lignes, employes=employes)

@app.route("/avances", methods=["GET","POST"])
@connexion_requise
def avances():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if est_rh: employe_id = int(nombre(f.get("employe_id"), 0, 0))
        else:
            r = db.executer(conn, "SELECT id FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
            employe_id = r["id"] if r else None
        if not employe_id: flash("Completez d'abord votre fiche employe.", "erreur")
        else:
            emp = db.executer(conn, "SELECT salaire FROM employes WHERE id=?", (employe_id,)).fetchone()
            montant = nombre(f.get("montant"))
            if not emp:
                flash("Employe introuvable.", "erreur"); conn.close()
                return redirect(url_for("avances"))
            deja = db.executer(conn, """SELECT COALESCE(SUM(montant),0) s FROM avances
                WHERE employe_id=? AND mois=? AND statut IN ('En attente','Approuvee')""",
                (employe_id, mois_courant())).fetchone()["s"] or 0
            if montant > 0 and deja + montant > (emp["salaire"] or 0):
                flash(f"Avances du mois plafonnees au salaire : deja {deja:.0f} DH demandees.", "erreur")
                conn.close(); return redirect(url_for("avances"))
            if montant <= 0:
                flash("Montant invalide : il doit etre positif.", "erreur"); conn.close()
                return redirect(url_for("avances"))
            if montant > emp["salaire"] * 0.5:
                flash(f"Attention : avance superieure a 50 % du salaire ({emp['salaire']:.0f} DH). Demande envoyee quand meme.", "erreur")
            db.executer(conn, "INSERT INTO avances(employe_id,montant,raison,mois) VALUES(?,?,?,?)",
                        (employe_id, montant, f.get("raison",""), mois_courant()))
            conn.commit(); flash("Demande d'avance envoyee.", "ok")
            conn.close(); return redirect(url_for("avances"))
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT a.*, e.nom, e.prenom, e.salaire FROM avances a
            JOIN employes e ON e.id=a.employe_id ORDER BY a.statut, a.id DESC""").fetchall()]
        employes = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT a.*, e.nom, e.prenom, e.salaire FROM avances a
            JOIN employes e ON e.id=a.employe_id WHERE e.utilisateur_id=? ORDER BY a.id DESC""", (u["id"],)).fetchall()]
        employes = []
    conn.close()
    return render_template("avances.html", u=u, est_rh=est_rh, avances=lignes, employes=employes)

@app.route("/avances/<int:id>/<action>", methods=["POST"])
@rh_requis
def action_avance(id, action):
    conn = db.connexion()
    statut = {"approuver":"Approuvee", "refuser":"Refusee"}.get(action)
    if statut:
        db.executer(conn, "UPDATE avances SET statut=?, mois=? WHERE id=? AND statut='En attente'", (statut, mois_courant(), id))
        journaliser(conn, f"Avance #{id} : {statut} (deduite du bulletin si approuvee)")
        conn.commit(); flash("Avance traitee.", "ok")
    conn.close(); return redirect(url_for("avances"))

@app.route("/simulation", methods=["GET","POST"])
@rh_requis
def simulation():
    conn = db.connexion()
    avances_attente = db.executer(conn, """SELECT a.montant, e.nom, e.prenom FROM avances a
            JOIN employes e ON e.id=a.employe_id WHERE a.statut='En attente'""").fetchall()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes WHERE statut='Validee'").fetchall()]
    total = sum(paie_complete(conn, e)["net_final"] for e in employes)
    conn.close()
    alertes = [f"Avance en attente : {r['nom']} {r['prenom']} ({r['montant']} DH) - a traiter dans Avances."
               for r in avances_attente]
    for e in employes:
        if e["anciennete"] in (1, 5, 10):
            alertes.append(f"{e['nom']} {e['prenom']} : {e['anciennete']} an(s) d'anciennete - a celebrer / revoir le salaire.")
        if e["contrat"] == "CDD":
            alertes.append(f"{e['nom']} {e['prenom']} : contrat CDD - verifier la date de fin et le renouvellement.")
    resultat = None
    if request.method == "POST":
        nb = int(nombre(request.form.get("nombre")))
        salaire = nombre(request.form.get("salaire"))
        if nb <= 0 or nb > 1000 or salaire <= 0 or salaire > 500000:
            flash("Valeurs invalides : nombre entre 1 et 1000, salaire positif.", "erreur")
            return redirect(url_for("simulation"))
        net_un = calculer_paie(salaire, 0, 0)["net"]
        resultat = {"nb": nb, "salaire": salaire, "net_un": net_un,
            "nouvelle_masse": round(total + nb * net_un, 2),
            "prevision": prevision_masse_salariale(total + nb * net_un)}
    return render_template("simulation.html", u=utilisateur(), total=round(total,2),
        resultat=resultat, alertes=alertes)


@app.route("/documents", methods=["GET","POST"])
@connexion_requise
def documents():
    u, est_rh = utilisateur(), utilisateur()["role"] in ("admin","rh")
    conn = db.connexion()
    if request.method == "POST":
        f = request.form
        if est_rh: employe_id = int(nombre(f.get("employe_id"), 0, 0))
        else:
            r = db.executer(conn, "SELECT id FROM employes WHERE utilisateur_id=?", (u["id"],)).fetchone()
            employe_id = r["id"] if r else None
        if employe_id:
            fichier = request.files.get("fichier")
            contenu, fichier_nom, mime, taille = None, "", "", 0
            if fichier and fichier.filename:
                ext = fichier.filename.rsplit(".", 1)[-1].lower() if "." in fichier.filename else ""
                if ext not in ("pdf", "png", "jpg", "jpeg"):
                    flash("Format refuse : PDF, PNG ou JPG uniquement.", "erreur")
                    conn.close(); return redirect(url_for("documents"))
                contenu = fichier.read()
                signatures = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
                if not contenu.startswith(signatures[ext]):
                    flash("Fichier refuse : le contenu ne correspond pas au format annonce.", "erreur")
                    conn.close(); return redirect(url_for("documents"))
                if len(contenu) > 2 * 1024 * 1024:
                    flash("Fichier trop lourd : 2 Mo maximum.", "erreur")
                    conn.close(); return redirect(url_for("documents"))
                fichier_nom = re.sub(r"[^A-Za-z0-9._-]", "_", fichier.filename)
                mime = fichier.mimetype or "application/octet-stream"
                taille = len(contenu)
            db.executer(conn, """INSERT INTO documents(employe_id,type,nom,fichier_nom,mime,taille,contenu)
                        VALUES(?,?,?,?,?,?,?)""",
                        (employe_id, f["type"], f["nom"], fichier_nom, mime, taille, contenu))
            journaliser(conn, f"Document ajoute : {f['type']} - {f['nom']} (employe #{employe_id})")
            conn.commit(); flash("Document enregistre dans le coffre.", "ok")
            conn.close(); return redirect(url_for("documents"))
        flash("Completez d'abord votre fiche employe.", "erreur")
    if est_rh:
        lignes = [dict(r) for r in db.executer(conn, """SELECT d.id,d.employe_id,d.type,d.nom,d.date,d.statut,d.fichier_nom,d.taille, e.nom AS enom, e.prenom FROM documents d
            JOIN employes e ON e.id=d.employe_id ORDER BY d.id DESC""").fetchall()]
        employes = [dict(r) for r in db.executer(conn, "SELECT id,nom,prenom FROM employes ORDER BY nom").fetchall()]
        # dossiers incomplets : employes sans contrat
        sans_contrat = [dict(r) for r in db.executer(conn, """SELECT nom, prenom FROM employes
            WHERE statut='Validee' AND id NOT IN (SELECT employe_id FROM documents WHERE type='Contrat')""").fetchall()]
    else:
        lignes = [dict(r) for r in db.executer(conn, """SELECT d.id,d.employe_id,d.type,d.nom,d.date,d.statut,d.fichier_nom,d.taille, e.nom AS enom, e.prenom FROM documents d
            JOIN employes e ON e.id=d.employe_id WHERE e.utilisateur_id=? ORDER BY d.id DESC""", (u["id"],)).fetchall()]
        employes, sans_contrat = [], []
    conn.close()
    return render_template("documents.html", u=u, est_rh=est_rh, documents=lignes,
        employes=employes, sans_contrat=sans_contrat)


@app.route("/documents/<int:id>/telecharger")
@connexion_requise
def telecharger_document(id):
    u = utilisateur()
    conn = db.connexion()
    doc = db.executer(conn, """SELECT d.*, e.utilisateur_id FROM documents d
        JOIN employes e ON e.id=d.employe_id WHERE d.id=?""", (id,)).fetchone()
    conn.close()
    if not doc or not doc["contenu"]:
        abort(404)
    if u["role"] not in ("admin", "rh") and doc["utilisateur_id"] != u["id"]:
        abort(403)
    return Response(bytes(doc["contenu"]), mimetype=doc["mime"] or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc["fichier_nom"] or "document"}"'})

@app.route("/employe/<int:id>")
@connexion_requise
def fiche_employe(id):
    u = utilisateur()
    conn = db.connexion()
    r = db.executer(conn, "SELECT * FROM employes WHERE id=?", (id,)).fetchone()
    if not r: conn.close(); flash("Employe introuvable.", "erreur"); return redirect(url_for("accueil"))
    e = dict(r)
    if u["role"] not in ("admin","rh") and e["utilisateur_id"] != u["id"]:
        conn.close(); flash("Acces refuse.", "erreur"); return redirect(url_for("saisie"))
    conges = [dict(x) for x in db.executer(conn, "SELECT * FROM conges WHERE employe_id=? ORDER BY debut DESC", (id,)).fetchall()]
    absences = [dict(x) for x in db.executer(conn, "SELECT * FROM absences WHERE employe_id=? ORDER BY date DESC", (id,)).fetchall()]
    evaluations = [dict(x) for x in db.executer(conn, "SELECT * FROM evaluations WHERE employe_id=? ORDER BY annee DESC", (id,)).fetchall()]
    augmentations = [dict(x) for x in db.executer(conn, "SELECT * FROM demandes_augmentation WHERE employe_id=? ORDER BY id DESC", (id,)).fetchall()]
    documents_emp = [dict(x) for x in db.executer(conn, "SELECT id,employe_id,type,nom,date,statut,fichier_nom,taille FROM documents WHERE employe_id=? ORDER BY id DESC", (id,)).fetchall()]
    paie = paie_complete(conn, e); conn.close()
    return render_template("fiche.html", u=u, e=e, conges=conges, absences=absences,
        evaluations=evaluations, augmentations=augmentations, documents_emp=documents_emp,
        paie=paie,
        score=score_gpec(e["competences"], e["experience"], e["formations"], e["anciennete"]),
        proposition=proposer_poste(e), formation=plan_formation(e))

@app.route("/import", methods=["GET","POST"])
@rh_requis
def import_csv():
    resultat = None
    if request.method == "POST":
        texte = request.form.get("contenu","")
        fichier = request.files.get("fichier")
        if fichier and fichier.filename:
            texte = fichier.read().decode("utf-8", errors="ignore")
        lignes = [l for l in texte.strip().splitlines() if l.strip()]
        if lignes and lignes[0].lower().startswith("nom"):
            lignes = lignes[1:]
        conn = db.connexion(); ajoutes, ignores = 0, 0
        for ligne in lignes:
            champs = [c.strip() for c in ligne.replace(";", ",").split(",")]
            if len(champs) < 6: ignores += 1; continue
            nom, prenom, cin, poste, dept, salaire = champs[:6]
            montant = nombre(salaire, -1)
            if not nom or not prenom or not CIN_RE.match(cin) or montant < 0:
                ignores += 1; continue
            try:
                db.executer(conn, """INSERT INTO employes(nom,prenom,cin,poste,departement,salaire,statut,source)
                    VALUES(?,?,?,?,?,?,'Validee','Import CSV')""",
                    (nom, prenom, cin.upper(), poste, dept, montant))
                ajoutes += 1
            except Exception:
                conn.rollback(); ignores += 1
        journaliser(conn, f"Import CSV : {ajoutes} employes ajoutes, {ignores} ignores")
        conn.commit(); conn.close()
        resultat = f"{ajoutes} employe(s) ajoute(s), {ignores} ligne(s) ignoree(s) (doublon ou format). Ils apparaissent partout."
    return render_template("import.html", u=utilisateur(), resultat=resultat)


@app.route("/repertoire")
@rh_requis
def repertoire():
    q = request.args.get("q","").strip().lower()
    dept = request.args.get("departement","")
    conn = db.connexion()
    employes = [dict(r) for r in db.executer(conn, "SELECT * FROM employes ORDER BY departement, nom").fetchall()]
    fiches = []
    for e in employes:
        if q and q not in f"{e['nom']} {e['prenom']} {e['cin']} {e['poste']} {e['departement']}".lower():
            continue
        if dept and e["departement"] != dept:
            continue
        eid = e["id"]
        compte = lambda sql: db.executer(conn, sql, (eid,)).fetchone()["c"]
        paie = paie_complete(conn, e)
        plus, moins = paie["supplements"], paie["avances"]
        fiches.append({**e,
            "paie": paie, "net_final": paie["net_final"],
            "primes": plus, "avances": moins,
            "score": score_gpec(e["competences"], e["experience"], e["formations"], e["anciennete"]),
            "nb_conges": compte("SELECT COUNT(*) c FROM conges WHERE employe_id=?"),
            "nb_absences": compte("SELECT COUNT(*) c FROM absences WHERE employe_id=?"),
            "nb_documents": compte("SELECT COUNT(*) c FROM documents WHERE employe_id=?"),
            "nb_pointages": compte("SELECT COUNT(*) c FROM pointages WHERE employe_id=?"),
            "derniere_eval": (db.executer(conn, "SELECT note FROM evaluations WHERE employe_id=? ORDER BY annee DESC", (eid,)).fetchone() or {"note": None})["note"],
            "proposition": proposer_poste(e), "formation": plan_formation(e)})
    departements = sorted({e["departement"] for e in employes if e["departement"]})
    conn.close()
    return render_template("repertoire.html", u=utilisateur(), fiches=fiches,
        q=request.args.get("q",""), dept=dept, departements=departements)

if __name__ == "__main__":
    app.run(debug=os.environ.get("ATLAS_DEBUG") == "1" and not _PRODUCTION, port=5000)
