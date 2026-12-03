"""Devoirs à faire (Homework): publication, consignes, dates limites et corrigés."""
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, g, current_app

from .db import get_db
from .utils import login_required, pedagogie_required, ecole, paginer, id_de_ecole, date_ok, aujourdhui, journaliser

bp = Blueprint("devoirs", __name__, url_prefix="/devoirs")


@bp.route("/")
@login_required
def liste():
    db = get_db()
    classe = request.args.get("classe", "").strip()
    matiere = request.args.get("matiere", "").strip()
    corps = """FROM devoirs d
               JOIN classes c ON c.id = d.classe_id
               JOIN matieres m ON m.id = d.matiere_id
               LEFT JOIN utilisateurs u ON u.id = d.enseignant_id
               WHERE d.ecole_id = ?"""
    params = [ecole()]
    if classe.isdigit():
        corps += " AND d.classe_id = ?"
        params.append(int(classe))
    if matiere.isdigit():
        corps += " AND d.matiere_id = ?"
        params.append(int(matiere))

    page = paginer(
        db,
        "SELECT d.*, c.nom AS classe_nom, m.nom AS matiere_nom, u.nom AS auteur_nom " + corps + " ORDER BY d.date_limite ASC, d.id DESC",
        "SELECT COUNT(*) AS n " + corps,
        params,
        current_app.config["PAR_PAGE"],
    )
    classes = db.query("SELECT * FROM classes WHERE ecole_id = ? ORDER BY nom", (ecole(),))
    matieres = db.query("SELECT * FROM matieres WHERE ecole_id = ? ORDER BY nom", (ecole(),))
    return render_template("devoirs/liste.html", page=page, classe=classe, matiere=matiere,
                           classes=classes, matieres=matieres, today=aujourdhui())


@bp.route("/nouveau", methods=["GET", "POST"])
@pedagogie_required
def nouveau():
    db = get_db()
    if request.method == "POST":
        f = request.form
        classe_id = id_de_ecole("classes", f.get("classe_id"))
        matiere_id = id_de_ecole("matieres", f.get("matiere_id"))
        titre = f.get("titre", "").strip()
        consigne = f.get("consigne", "").strip()
        date_limite = f.get("date_limite", "").strip()
        corrige = f.get("corrige", "").strip()
        if not classe_id or not matiere_id or not titre or not consigne or not date_ok(date_limite):
            flash("Tous les champs obligatoires doivent être valides (date au format AAAA-MM-JJ).", "error")
            return redirect(url_for("devoirs.nouveau"))
        db.insert(
            """INSERT INTO devoirs (classe_id, matiere_id, enseignant_id, titre, consigne, date_limite, corrige, ecole_id)
               VALUES (?,?,?,?,?,?,?,?)""",
            (classe_id, matiere_id, g.user["id"], titre, consigne, date_limite, corrige, ecole()),
        )
        journaliser(db, "Devoir publié", f"{titre} (pour le {date_limite})")
        db.commit()
        flash("Devoir publié avec succès.", "success")
        return redirect(url_for("devoirs.liste"))
    return render_template(
        "devoirs/form.html",
        d=None,
        today=aujourdhui(),
        classes=db.query("SELECT * FROM classes WHERE ecole_id = ? ORDER BY nom", (ecole(),)),
        matieres=db.query("SELECT * FROM matieres WHERE ecole_id = ? ORDER BY nom", (ecole(),)),
    )


@bp.route("/<int:devoir_id>/modifier", methods=["GET", "POST"])
@pedagogie_required
def modifier(devoir_id):
    db = get_db()
    d = db.one("SELECT * FROM devoirs WHERE id = ? AND ecole_id = ?", (devoir_id, ecole()))
    if d is None:
        abort(404)
    if request.method == "POST":
        f = request.form
        classe_id = id_de_ecole("classes", f.get("classe_id"))
        matiere_id = id_de_ecole("matieres", f.get("matiere_id"))
        titre = f.get("titre", "").strip()
        consigne = f.get("consigne", "").strip()
        date_limite = f.get("date_limite", "").strip()
        corrige = f.get("corrige", "").strip()
        if not classe_id or not matiere_id or not titre or not consigne or not date_ok(date_limite):
            flash("Données invalides.", "error")
            return redirect(url_for("devoirs.modifier", devoir_id=devoir_id))
        db.execute(
            """UPDATE devoirs SET classe_id=?, matiere_id=?, titre=?, consigne=?, date_limite=?, corrige=?
               WHERE id=? AND ecole_id=?""",
            (classe_id, matiere_id, titre, consigne, date_limite, corrige, devoir_id, ecole()),
        )
        journaliser(db, "Devoir modifié", titre)
        db.commit()
        flash("Devoir mis à jour.", "success")
        return redirect(url_for("devoirs.liste"))
    return render_template(
        "devoirs/form.html",
        d=d,
        today=aujourdhui(),
        classes=db.query("SELECT * FROM classes WHERE ecole_id = ? ORDER BY nom", (ecole(),)),
        matieres=db.query("SELECT * FROM matieres WHERE ecole_id = ? ORDER BY nom", (ecole(),)),
    )


@bp.route("/<int:devoir_id>/supprimer", methods=["POST"])
@pedagogie_required
def supprimer(devoir_id):
    db = get_db()
    d = db.one("SELECT * FROM devoirs WHERE id = ? AND ecole_id = ?", (devoir_id, ecole()))
    if d is None:
        abort(404)
    db.execute("DELETE FROM devoirs WHERE id = ? AND ecole_id = ?", (devoir_id, ecole()))
    journaliser(db, "Devoir supprimé", d["titre"])
    db.commit()
    flash("Devoir supprimé.", "success")
    return redirect(url_for("devoirs.liste"))
