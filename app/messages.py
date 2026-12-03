"""Messagerie interne & notifications automatiques."""
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, g

from .db import get_db
from .utils import login_required, ecole, journaliser

bp = Blueprint("messages", __name__, url_prefix="/messages")


def notifier_paiement(db, ecole_id, expediteur_id, eleve_id, paiement_id, montant, mode, date_p):
    """Envoie une notification interne automatique après enregistrement d'un paiement."""
    el = db.one("SELECT nom, prenom, email FROM eleves WHERE id = ? AND ecole_id = ?", (eleve_id, ecole_id))
    if not el:
        return
    cibles = []
    if el["email"]:
        u = db.one("SELECT id FROM utilisateurs WHERE lower(email) = ? AND ecole_id = ?",
                   (el["email"].strip().lower(), ecole_id))
        if u:
            cibles.append(u["id"])
    if not cibles:
        parents = db.query("SELECT id FROM utilisateurs WHERE role = 'parent' AND ecole_id = ?", (ecole_id,))
        cibles = [p["id"] for p in parents]
    if not cibles:
        cibles = [expediteur_id]

    sujet = f"Confirmation de paiement — {el['prenom']} {el['nom']}"
    contenu = (
        f"Bonjour,\n\n"
        f"Un paiement de {float(montant):.2f} DT ({mode}) a été enregistré le {date_p} "
        f"pour l'élève {el['prenom']} {el['nom']}.\n"
        f"Reçu disponible dans l'espace Paiements (Réf. #{paiement_id})."
    )
    for dest_id in set(cibles):
        db.execute(
            "INSERT INTO messages (expediteur_id, destinataire_id, sujet, contenu, ecole_id) VALUES (?,?,?,?,?)",
            (expediteur_id, dest_id, sujet, contenu, ecole_id),
        )


@bp.route("/")
@login_required
def boite():
    db = get_db()
    uid = g.user["id"]
    recus = db.query(
        """SELECT m.*, u.nom AS exp_nom, u.role AS exp_role
           FROM messages m JOIN utilisateurs u ON u.id = m.expediteur_id
           WHERE m.ecole_id = ? AND m.destinataire_id = ? ORDER BY m.id DESC""",
        (ecole(), uid),
    )
    envoyes = db.query(
        """SELECT m.*, u.nom AS dest_nom, u.role AS dest_role
           FROM messages m JOIN utilisateurs u ON u.id = m.destinataire_id
           WHERE m.ecole_id = ? AND m.expediteur_id = ? ORDER BY m.id DESC""",
        (ecole(), uid),
    )
    utilisateurs = db.query(
        "SELECT id, nom, role FROM utilisateurs WHERE ecole_id = ? AND id <> ? ORDER BY role, nom",
        (ecole(), uid),
    )
    return render_template("messages/boite.html", recus=recus, envoyes=envoyes, utilisateurs=utilisateurs)


@bp.route("/envoyer", methods=["POST"])
@login_required
def envoyer():
    db = get_db()
    dest_id = request.form.get("destinataire_id", "").strip()
    sujet = request.form.get("sujet", "").strip()
    contenu = request.form.get("contenu", "").strip()
    if not dest_id.isdigit() or not sujet or not contenu:
        flash("Destinataire, sujet et message sont obligatoires.", "error")
        return redirect(url_for("messages.boite"))
    dest = db.one("SELECT id, nom FROM utilisateurs WHERE id = ? AND ecole_id = ?", (int(dest_id), ecole()))
    if dest is None or dest["id"] == g.user["id"]:
        abort(404)
    db.execute(
        "INSERT INTO messages (expediteur_id, destinataire_id, sujet, contenu, ecole_id) VALUES (?,?,?,?,?)",
        (g.user["id"], dest["id"], sujet, contenu, ecole()),
    )
    journaliser(db, "Message envoyé", f"À {dest['nom']}: {sujet}")
    db.commit()
    flash("Message envoyé.", "success")
    return redirect(url_for("messages.boite"))


@bp.route("/<int:msg_id>/lire", methods=["POST"])
@login_required
def marquer_lu(msg_id):
    db = get_db()
    m = db.one("SELECT id FROM messages WHERE id = ? AND destinataire_id = ? AND ecole_id = ?",
               (msg_id, g.user["id"], ecole()))
    if m is None:
        abort(404)
    db.execute("UPDATE messages SET lu = 1 WHERE id = ?", (msg_id,))
    db.commit()
    return redirect(url_for("messages.boite"))
