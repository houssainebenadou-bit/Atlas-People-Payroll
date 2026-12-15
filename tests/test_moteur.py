import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from moteur import calculer_paie, score_gpec, detecter_anomalies

def test_paie_salma():
    p = calculer_paie(8500, charges=2, absences=0)
    assert p["cnss"] == 268.80 and p["ir"] == 249.49 and p["net"] == 7789.61

def test_score_gpec():
    assert score_gpec(92, 9, 6, 7) == 84.8

def test_anomalies():
    employes = [
        {"nom":"A","prenom":"Un","cin":"AB123456","salaire":6000,"absences":0},
        {"nom":"B","prenom":"Deux","cin":"AB123456","salaire":45000,"absences":9},
        {"nom":"C","prenom":"Trois","cin":"CD234567","salaire":7000,"absences":0},
    ]
    anomalies = detecter_anomalies(employes)
    assert any("double" in a for a in anomalies)
    assert any("anormal" in a for a in anomalies)

def test_mobilite_et_alertes():
    from moteur import plan_formation, proposer_poste, risque_depart
    star = {"competences":90,"experience":6,"formations":5,"anciennete":5,
            "departement":"Finance","poste":"Comptable","salaire":6000,"nom":"A","prenom":"B"}
    assert proposer_poste(star)["poste_propose"] == "Responsable Finance"
    faible = {"competences":40,"experience":1,"formations":0,"anciennete":1,
              "departement":"Ventes","poste":"Commercial","salaire":5000,"nom":"C","prenom":"D"}
    assert plan_formation(faible) is not None
    equipe = [star, {**faible,"salaire":9000}, {**faible,"salaire":12000,"nom":"E"}]
    assert risque_depart(equipe)

def test_bareme_ir_2025():
    from moteur import impot_revenu
    assert impot_revenu(3333.33) == 0
    assert round(impot_revenu(5000), 2) == 166.67
    assert round(impot_revenu(20000), 2) == 5116.67

def test_frais_professionnels_et_charges():
    # 6 200 DH, 1 personne a charge : frais 35 %, base sous le seuil exonere
    p = calculer_paie(6200, charges=1, absences=0)
    assert p["ir"] == 0 and p["net"] == 5791.08
    # 9 800 DH, 3 charges : frais 25 %, reduction 3 x 50 DH
    p = calculer_paie(9800, charges=3, absences=0)
    assert p["ir"] == 407.92 and p["net"] == 8901.80
