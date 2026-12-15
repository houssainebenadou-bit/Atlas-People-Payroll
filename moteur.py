"""Moteur Python d'Atlas : paie marocaine, anomalies, score GPEC.
Regles : CNSS 4,48 % (plafond 6 000 DH), AMO 2,26 %, frais professionnels
35 % jusqu'a 6 500 DH brut/mois puis 25 % (plafond 2 916,67 DH), bareme IR
de la loi de finances 2025, 50 DH/mois par personne a charge (600 DH/an,
loi de finances 2026, max 6),
absence injustifiee deduite a salaire/26 par jour.
"""
def impot_revenu(base):
    # Bareme mensuel LF 2025 : 40 000 / 60 000 / 80 000 / 100 000 / 180 000 DH par an
    tranches = [(3333.33, 0.0), (5000, 0.10), (6666.67, 0.20),
                (8333.33, 0.30), (15000, 0.34), (float("inf"), 0.37)]
    impot, precedent = 0.0, 0.0
    for plafond, taux in tranches:
        if base > precedent:
            impot += (min(base, plafond) - precedent) * taux
            precedent = plafond
    return impot

def calculer_paie(salaire, charges=0, absences=0, supplements=0):
    salaire = max(float(salaire or 0), 0)
    charges = max(0, min(int(charges or 0), 6))
    absences = max(0, min(float(absences or 0), 26))
    supplements = max(float(supplements or 0), 0)
    deduction = salaire / 26 * absences
    # Primes et heures sup. entrent dans le brut : CNSS, AMO et IR s'appliquent.
    brut = salaire - deduction + supplements
    cnss = min(brut, 6000) * 0.0448
    amo = brut * 0.0226
    taux_frais = 0.35 if brut <= 6500 else 0.25
    frais = min(brut * taux_frais, 2916.67)
    base = max(brut - cnss - amo - frais, 0)
    ir = max(impot_revenu(base) - 50 * min(charges, 6), 0)
    return {"brut": round(brut,2), "cnss": round(cnss,2), "amo": round(amo,2),
            "ir": round(ir,2), "net": round(brut - cnss - amo - ir,2),
            "deduction_absences": round(deduction,2)}

def score_gpec(competences, experience, formations, anciennete):
    """Competences 40, experience 25, formations 20, anciennete 15."""
    return round(competences*0.40 + min(experience,10)*2.5
                 + min(formations,8)*2.5 + min(anciennete,10)*1.5, 1)

def detecter_anomalies(employes):
    anomalies, vus = [], {}
    salaires = sorted(e["salaire"] for e in employes if e["salaire"])
    mediane = salaires[len(salaires)//2] if salaires else 0
    for e in employes:
        if e["cin"] in vus:
            anomalies.append(f"CIN en double : {e['cin']} ({vus[e['cin']]} / {e['nom']} {e['prenom']})")
        vus[e["cin"]] = f"{e['nom']} {e['prenom']}"
        if mediane and e["salaire"] > 3 * mediane:
            anomalies.append(f"Salaire anormal : {e['nom']} {e['prenom']} {e['salaire']:.0f} DH (mediane {mediane:.0f} DH)")
        if e["absences"] >= 5:
            anomalies.append(f"Absences elevees : {e['nom']} {e['prenom']} {e['absences']} jours")
    return anomalies

def prevision_masse_salariale(total_net_mensuel, mois=6, hausse_mois4=0.02):
    return round(total_net_mensuel*3 + total_net_mensuel*(1+hausse_mois4)*(mois-3), 2)

def proposer_poste(employe):
    """Mobilite interne : propose un poste plus adapte si l'employe excelle."""
    score = score_gpec(employe["competences"], employe["experience"],
                       employe["formations"], employe["anciennete"])
    dept = employe.get("departement") or "General"
    if employe["competences"] >= 80 and score >= 60:
        poste = f"Responsable {dept}"
    elif score >= 65 and employe["experience"] >= 3:
        poste = f"Chef d'equipe {dept}"
    else:
        return None
    if poste.lower() in (employe.get("poste") or "").lower():
        return None
    return {"poste_propose": poste, "score": score,
            "raison": f"Competences {employe['competences']}/100, score GPEC {score}/100 : "
                      f"profil au-dessus du poste actuel ({employe.get('poste')})."}

def risque_depart(employes):
    """Employes excellents mais sous-payes par rapport a la mediane : risque de depart."""
    if len(employes) < 3:
        return []
    salaires = sorted(e["salaire"] for e in employes)
    mediane = salaires[len(salaires)//2]
    alertes = []
    for e in employes:
        score = score_gpec(e["competences"], e["experience"], e["formations"], e["anciennete"])
        if score >= 65 and e["salaire"] < mediane * 0.85:
            alertes.append({"employe": e, "score": score, "mediane": mediane,
                "message": f"Score {score}/100 mais salaire {e['salaire']:.0f} DH "
                           f"sous la mediane ({mediane:.0f} DH) : risque de depart."})
    return alertes

FORMATIONS = {
    "Finance": "Comptabilite avancee et fiscalite marocaine",
    "Ventes": "Techniques de vente et relation client",
    "RH": "Gestion des talents et droit du travail",
    "Informatique": "Python, SQL et outils data",
}

def plan_formation(employe):
    """Propose une formation si le score ou les competences sont faibles."""
    score = score_gpec(employe["competences"], employe["experience"],
                       employe["formations"], employe["anciennete"])
    if score >= 55 and employe["competences"] >= 60:
        return None
    return {"formation": FORMATIONS.get(employe.get("departement"),
                                        "Competences professionnelles de base"),
            "score": score,
            "raison": f"Score GPEC {score}/100, competences {employe['competences']}/100."}

def impact_augmentation(employe, montant, total_net_actuel):
    """Simule l'impact d'une augmentation sur la paie et la masse salariale."""
    avant = calculer_paie(employe["salaire"], employe["charges"], employe["absences"])
    apres = calculer_paie(employe["salaire"] + montant, employe["charges"], employe["absences"])
    delta = round(apres["net"] - avant["net"], 2)
    return {"nouveau_brut": employe["salaire"] + montant, "nouveau_net": apres["net"],
            "delta_net": delta, "nouvelle_masse": round(total_net_actuel + delta, 2),
            "prevision_6_mois": prevision_masse_salariale(total_net_actuel + delta)}

POSTES_REQUIS = {"Comptable": 70, "Commercial": 65, "Responsable RH": 85,
                 "Developpeur": 80, "Assistant administratif": 55}

def score_candidat(candidat):
    """Matching candidat/poste : competences 70 %, experience 30 %."""
    requis = POSTES_REQUIS.get(candidat["poste_vise"], 70)
    base = candidat["competences"] * 0.7 + min(candidat["experience"], 10) * 3
    return round(min(base, 100), 1), requis
