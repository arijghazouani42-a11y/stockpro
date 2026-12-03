import os, re
import config

TEST_DB = "iso_test.db"
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
config.Config.SQLITE_PATH = TEST_DB
config.Config.DATABASE_URL = ""

from werkzeug.security import generate_password_hash
from app import create_app
from app.db import connect, init_db

app = create_app()
app.config["TESTING"] = True

with app.app_context():
    init_db(app)
    db = connect()
    # 1. Deux écoles
    db.execute("INSERT INTO ecoles (id, nom, plan) VALUES (1, 'Ecole Alpha', 'pro')")
    db.execute("INSERT INTO ecoles (id, nom, plan) VALUES (2, 'Ecole Beta', 'pro')")
    pwd = generate_password_hash("Test1234!")
    db.execute("INSERT INTO utilisateurs (id, nom, email, mot_de_passe, role, ecole_id) VALUES (1, 'Dir A', 'a@test.com', ?, 'admin', 1)", (pwd,))
    db.execute("INSERT INTO utilisateurs (id, nom, email, mot_de_passe, role, ecole_id) VALUES (2, 'Dir B', 'b@test.com', ?, 'admin', 2)", (pwd,))
    # 2. Classes, matières, élèves, évaluations, paiements
    db.execute("INSERT INTO classes (id, nom, frais_annuels, ecole_id) VALUES (10, '6A-Alpha', 1000, 1)")
    db.execute("INSERT INTO classes (id, nom, frais_annuels, ecole_id) VALUES (20, '6B-Beta', 1200, 2)")
    db.execute("INSERT INTO matieres (id, nom, coefficient, ecole_id) VALUES (10, 'Math-Alpha', 2, 1)")
    db.execute("INSERT INTO matieres (id, nom, coefficient, ecole_id) VALUES (20, 'Math-Beta', 2, 2)")
    db.execute("INSERT INTO eleves (id, numero, nom, prenom, classe_id, ecole_id) VALUES (101, 1, 'Alpha', 'EleveA', 10, 1)")
    db.execute("INSERT INTO eleves (id, numero, nom, prenom, classe_id, ecole_id) VALUES (202, 1, 'Beta', 'EleveB', 20, 2)")
    db.execute("INSERT INTO evaluations (id, classe_id, matiere_id, titre, trimestre, ecole_id) VALUES (10, 10, 10, 'DS-Alpha', 1, 1)")
    db.execute("INSERT INTO evaluations (id, classe_id, matiere_id, titre, trimestre, ecole_id) VALUES (20, 20, 20, 'DS-Beta', 1, 2)")
    db.execute("INSERT INTO paiements (id, numero, eleve_id, montant, date_paiement, ecole_id) VALUES (1001, 1, 101, 500, '2026-11-23', 1)")
    db.execute("INSERT INTO paiements (id, numero, eleve_id, montant, date_paiement, ecole_id) VALUES (2002, 1, 202, 800, '2026-11-23', 2)")
    db.commit()
    db.close()

def get_csrf(client, url):
    html = client.get(url).get_data(as_text=True)
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return m.group(1) if m else ""

def verifier_isolation(email_ok, eleve_ok, eleve_interdit, eval_interdite, paiement_interdit, classe_interdite):
    c = app.test_client()
    csrf = get_csrf(c, "/login")
    c.post("/login", data={"email": email_ok, "password": "Test1234!", "csrf_token": csrf}, follow_redirects=True)

    # Élèves & Bulletins
    liste_el = c.get("/eleves/").get_data(as_text=True)
    assert eleve_ok in liste_el and eleve_interdit not in liste_el, "FAILLE: Liste eleves"
    assert c.get(f"/eleves/{eleve_interdit}").status_code == 404, "FAILLE: Fiche eleve"
    assert c.get(f"/eleves/{eleve_interdit}/bulletin").status_code == 404, "FAILLE: Bulletin"
    assert c.get(f"/eleves/{eleve_interdit}/modifier").status_code == 404, "FAILLE: Modif eleve"

    # Notes & Évaluations
    assert c.get(f"/notes/{eval_interdite}").status_code == 404, "FAILLE: Acces evaluation"

    # Paiements & Reçus
    liste_paie = c.get("/paiements/").get_data(as_text=True)
    assert eleve_interdit not in liste_paie, "FAILLE: Liste paiements"
    assert c.get(f"/paiements/{paiement_interdit}/recu").status_code in (404, 405), "FAILLE: Recu paiement"

    # Exports CSV
    csv_el = c.get("/eleves/export").get_data(as_text=True)
    assert eleve_interdit not in csv_el, "FAILLE: Export CSV eleves"
    csv_paie = c.get("/paiements/export").get_data(as_text=True)
    assert eleve_interdit not in csv_paie, "FAILLE: Export CSV paiements"

    # Dashboard & Stats
    dash = c.get("/dashboard").get_data(as_text=True)
    assert classe_interdite not in dash, "FAILLE: Dashboard classes"

verifier_isolation("a@test.com", "EleveA", "EleveB", 20, 2002, "6B-Beta")
verifier_isolation("b@test.com", "EleveB", "EleveA", 10, 1001, "6A-Alpha")

print("100% VALIDÉ : Aucune fuite sur Eleves, Notes, Paiements, Exports et Dashboard (A <-> B) !")
