import os
import secrets
from flask import Flask, Blueprint, g, session, request, abort
from markupsafe import Markup

from config import Config
from .db import close_db, init_db, get_db
from .utils import ROLES_LABEL, JOURS


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.setdefault("DB_LABEL", "PostgreSQL" if app.config.get("DATABASE_URL") else f"SQLite ({app.config.get('SQLITE_PATH', 'ecole.db')})")

    from . import (auth, main, referentiels, eleves, emploi, notes, absences,
                   paiements, abonnement, journal, devoirs, calendrier, messages)
    for bp in (auth.bp, main.bp, *[v for v in vars(referentiels).values() if isinstance(v, Blueprint)],
               eleves.bp, emploi.bp, notes.bp, absences.bp, paiements.bp,
               abonnement.bp, journal.bp, devoirs.bp, calendrier.bp, messages.bp):
        app.register_blueprint(bp)

    def get_csrf():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(24)
        return session["_csrf"]

    @app.before_request
    def avant_requete():
        g.user = get_db().one("SELECT u.*, e.nom AS ecole_nom, e.plan, e.annee_scolaire FROM utilisateurs u JOIN ecoles e ON e.id = u.ecole_id WHERE u.id = ?", (session["user_id"],)) if session.get("user_id") else None
        if request.method == "POST" and not app.config.get("TESTING"):
            tok = request.form.get("csrf_token", "")
            if not tok or tok != session.get("_csrf"):
                abort(403)

    app.teardown_appcontext(close_db)

    @app.context_processor
    def globals_templates():
        nb_alertes = 0
        if getattr(g, "user", None):
            from . import calculs
            fn = getattr(calculs, "alertes_absences", None) or getattr(calculs, "alertes", None)
            nb_alertes = len(fn(g.user["ecole_id"])) if fn else 0
        return dict(
            csrf_field=lambda: Markup(f'<input type="hidden" name="csrf_token" value="{get_csrf()}">'),
            ROLES_LABEL=ROLES_LABEL,
            JOURS=JOURS,
            nb_alertes=nb_alertes,
        )

    @app.template_filter("money")
    def money(v):
        try:
            return f"{float(v or 0):,.2f} DT".replace(",", " ")
        except (ValueError, TypeError):
            return "0.00 DT"

    @app.template_filter("datefr")
    def datefr(s):
        if not s or len(str(s)) < 10:
            return s or ""
        p = str(s)[:10].split("-")
        return f"{p[2]}/{p[1]}/{p[0]}" if len(p) == 3 else s

    @app.template_filter("dt")
    def dt(s):
        return str(s)[:16].replace("T", " ") if s else ""

    @app.errorhandler(403)
    def err403(e):
        return "Accès refusé (403).", 403

    @app.errorhandler(404)
    def err404(e):
        return "Page introuvable (404).", 404

    with app.app_context():
        init_db(app)

    return app
