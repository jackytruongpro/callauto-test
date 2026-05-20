# Test technique - Bee2link Callauto

L'objectif est de faire un agent vocal de prise de rendez-vous.

L'agent appelle un client, lui demande une date de rendez-vous, confirme, et enregistre le tout automatiquement en BDD.

## Stack technique

- **LiveKit Agents** : gestion de la session vocale en temps réel
- **OpenAI Whisper** : transcription de la voix en texte
- **GPT-4o-mini** : extraction de la date depuis la conversation
- **Flask** : API REST pour enregistrer le rendez-vous
- **SQLite** : base de données locale

## Lancer le projet

Installer les dépendances :
```bash
pip install -r requirements.txt
```

Démarrer l'API :
```bash
flask run --port 5001
```

Démarrer l'agent vocal :
```bash
python agent.py dev
```

## Tests

```bash
pytest tests/test_api.py -v
```

## Voir les rendez-vous enregistrés

```bash
sqlite3 -column -header callauto.db \
 "SELECT id, rdv_date, datetime(created_at, '+2 hours') as heure_paris FROM call_logs;"
```

## Variables d'environnement

Créer un fichier `.env` à la racine :
```
OPENAI_API_KEY=sk-...
LIVEKIT_URL=...
LIVEKIT_API_KEY=...
LIVEKIT_API_SECRET=...
```

## Architecture (Partie 2)

Le diagramme d'architecture est disponible séparément. Il couvre :
- La prise de rendez-vous dans une API externe en fonction de la demande du client 
- La notification email pour informer qu'un appel s'est terminé et son contenu