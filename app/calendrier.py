"""Calendrier scolaire unifié : devoirs à faire, contrôles, DS, examens et oraux."""
from flask import Blueprint, render_template, request

from .db import get_db
from .utils import login_required, ecole, aujourdhui

bp = Blueprint("calendrier", __name__, url_prefix="/calendrier")


@bp.route("/")
@login_required
def index():
    db = get_db()
    classe = request.args.get("classe", "").strip()
    filtre_type = request.args.get("type", "").strip()
    today = aujourdhui()
    evenements = []

    if filtre_type in ("", "evaluation"):
        sql_ev = """SELECT ev.id, ev.titre, ev.type, ev.date_eval AS date_evt, ev.trimestre,
                           c.nom AS classe_nom, m.nom AS matiere_nom
                    FROM evaluations ev
                    JOIN classes c ON c.id = ev.classe_id
                    JOIN matieres m ON m.id = ev.matiere_id
                    WHERE ev.ecole_id = ? AND ev.date_eval IS NOT NULL AND ev.date_eval <> ''"""
        params_ev = [ecole()]
        if classe.isdigit():
            sql_ev += " AND ev.classe_id = ?"
            params_ev.append(int(classe))
        for r in db.query(sql_ev, params_ev):
            evenements.append(dict(
                categorie="evaluation",
                badge=r["type"],
                titre=r["titre"],
                date=r["date_evt"],
                classe=r["classe_nom"],
                matiere=r["matiere_nom"],
                detail=f"Trimestre {r['trimestre']}",
                lien_id=r["id"],
            ))

    if filtre_type in ("", "devoir"):
        sql_dev = """SELECT d.id, d.titre, d.date_limite AS date_evt, d.consigne,
                            c.nom AS classe_nom, m.nom AS matiere_nom
                     FROM devoirs d
                     JOIN classes c ON c.id = d.classe_id
                     JOIN matieres m ON m.id = d.matiere_id
                     WHERE d.ecole_id = ?"""
        params_dev = [ecole()]
        if classe.isdigit():
            sql_dev += " AND d.classe_id = ?"
            params_dev.append(int(classe))
        for r in db.query(sql_dev, params_dev):
            evenements.append(dict(
                categorie="devoir",
                badge="Devoir à rendre",
                titre=r["titre"],
                date=r["date_evt"],
                classe=r["classe_nom"],
                matiere=r["matiere_nom"],
                detail=r["consigne"][:90] + ("..." if len(r["consigne"]) > 90 else ""),
                lien_id=r["id"],
            ))

    evenements.sort(key=lambda x: x["date"])
    classes = db.query("SELECT * FROM classes WHERE ecole_id = ? ORDER BY nom", (ecole(),))
    return render_template("calendrier/index.html", evenements=evenements, classes=classes,
                           classe=classe, filtre_type=filtre_type, today=today)
