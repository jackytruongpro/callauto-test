import os
from datetime import datetime
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from models import db, CallLog

# Charge les variables d'environnement depuis le fichier .env
load_dotenv()


def create_app():
    app = Flask(__name__)

    # Config de la BDD SQLite en local
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(basedir, "callauto.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Initialisation de la BDD et et creation de la table
    db.init_app(app)
    with app.app_context():
        db.create_all()

    # Route appelée par LiveKit à la fin de chaque appel
    @app.route("/end-of-call", methods=["POST"])
    def end_of_call():

        data = request.get_json(silent=True) or {}
        date_str = data.get("rdv_date")

        # Vérifie que la date du RDV est bien présente dans la requête
        if not date_str or date_str == "non renseignée":
            return jsonify({"error": "rdv_date is required"}), 400

        # Convertit la date du format texte (ex: "25-06-2025") en objet date Python
        try:
            date = datetime.strptime(date_str, "%d-%m-%Y").date()
        except ValueError:
            return jsonify({"error": f"Invalid date: {date_str}"}), 400

        # Return erreur si il recoit une date passées
        if date < datetime.now().date():
            return jsonify({"error": f"Date already passed: {date_str}"}), 400

        # Crée un nouvel enregistrement dans la base de données
        log = CallLog(
            rdv_date=date
        )
        db.session.add(log)
        db.session.commit()

        # Retourne les données sauvegardées avec un code 201 (créé avec succès)
        return jsonify(log.to_dict()), 201

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=False)