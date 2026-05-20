import ssl, certifi, os, asyncio, aiohttp, locale

# Corrige les erreurs SSL sur macOS
os.environ["SSL_CERT_FILE"] = certifi.where()

from dotenv import load_dotenv
from livekit.agents import AgentSession, Agent, RoomInputOptions, cli, WorkerOptions
from livekit.plugins import openai, silero
from datetime import datetime

# Passe le système en français pour afficher les dates en français (ex: "20 mai 2025")
locale.setlocale(locale.LC_TIME, "fr_FR.UTF-8")

# Charge les variables d'environnement dans .env
load_dotenv()

# Mots-clés qui déclenchent la fin de l'appel
MOTS_FIN = ["au revoir", "bye", "aurevoir", "bonne journée", "bon week-end", "bonne soirée"]

# Instructions données à l'IA pour qu'elle se comporte comme un assistant de RDV
SYSTEM_PROMPT = f"""
Tu es un assistant vocal de prise de rendez-vous. Tu parles uniquement en français.
Aujourd'hui nous sommes le {datetime.now().strftime("%d %B %Y")}.

Règles strictes sur les dates :
- Le rendez-vous doit OBLIGATOIREMENT être dans le futur.
- Si une date est déjà passée cette année, dis-le clairement et demande une nouvelle date. Ne propose JAMAIS de confirmer une date passée.
- Si le client donne une date sans préciser l'année et qu'elle est déjà passée cette année, demande s'il veut l'année prochaine.
- Si le client confirme explicitement une année passée (ex: "2026" alors que c'est déjà passé), refuse et redemande.

Étapes : salue, demande la date, demande TOUJOURS confirmation avant de conclure, dis au revoir.
Si le client change d'avis, redemande confirmation avec la nouvelle date.
Sois concis et naturel.
"""


async def extraire_date(transcripts: list[str]) -> str:
    if not transcripts:
        return "non renseignée"

    # Reconstitue toute la conversation en un seul bloc de texte
    chat = "\n".join(transcripts)
    print(f"[HISTORIQUE]\n{chat}")

    async with aiohttp.ClientSession() as http:
        try:
            # Envoie la conversation à GPT pour extraire uniquement la date confirmée
            resp = await http.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {os.getenv('OPENAI_API_KEY')}"},
                json={
                    "model": "gpt-4o-mini",
                    "temperature": 0,
                    "max_tokens": 20,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                f"Nous sommes le {datetime.now().strftime('%d %B %Y')}. "
                                "Retourne UNIQUEMENT la dernière date confirmée par le client, au format jj-mm-aaaa. "
                                "Si le client dit 'demain', calcule la date du lendemain par rapport à aujourd'hui. "
                                "Si le client dit 'la semaine prochaine', prends le même jour la semaine suivante. "
                                "La date doit être réelle et dans le futur. "
                                "Ignore toutes les dates refusées ou remplacées par le client. "
                                "Réponds UNIQUEMENT avec la date au format jj-mm-aaaa et rien d'autre."
                            )
                        },
                        {"role": "user", "content": chat}
                    ],
                }
            )
            result = await resp.json()
            date = result["choices"][0]["message"]["content"].strip()
            print(f"[DATE] {date}")
            return date
        except Exception as e:
            print(f"[DATE] Erreur : {e}")
            return "non renseignée"


async def entrypoint(ctx):
    # Stocke toutes les lignes de la conversation (client + agent)
    transcripts = []
    # Empêche d'appeler l'API Flask deux fois si plusieurs événements de fin se déclenchent
    is_api_called = False

    # Crée la session vocale avec les modèles OpenAI et la détection de voix Silero
    session = AgentSession(
        stt=openai.STT(model="whisper-1", language="fr"),
        llm=openai.LLM(model="gpt-4o-mini"),
        tts=openai.TTS(voice="nova"),
        vad=silero.VAD.load(),
    )

    async def appeler_api():
        nonlocal is_api_called
        if is_api_called:
            return
        is_api_called = True

        rdv_date = await extraire_date(transcripts)
        async with aiohttp.ClientSession() as http:
            try:
                # Envoie la date du RDV à Flask pour sauvegarde
                r = await http.post(
                    "http://localhost:5001/end-of-call",
                    json={"rdv_date": rdv_date}
                )
                print(f"[API] {await r.json()}")
            except Exception as e:
                print(f"[API] Erreur : {e}")

    def on_speech(event):
        if not getattr(event, "is_final", True):
            return
        text = (getattr(event, "user_transcript", "") or getattr(event, "transcript", "")).strip()
        if not text:
            return
        transcripts.append(f"user: {text}")
        print(f"[SPEECH] {text}")

        # Si le client dit au revoir, on déclenche l'envoi à Flask
        if any(mot in text.lower() for mot in MOTS_FIN):
            asyncio.create_task(appeler_api())

    def on_agent_speech(event):
        text = getattr(event, "text", "").strip()
        if text:
            transcripts.append(f"agent: {text}")
            print(f"[AGENT] {text}")

    # Branche les événements aux fonctions correspondantes
    session.on("user_input_transcribed", on_speech)
    session.on("agent_speech_committed", on_agent_speech)
    # Appel de l'API même sans mot de fin detecter
    session.on("close", lambda e: asyncio.create_task(appeler_api()))

    # Démarre la session dans la room LiveKit
    await session.start(
        room=ctx.room,
        agent=Agent(instructions=SYSTEM_PROMPT),
        room_input_options=RoomInputOptions(noise_cancellation=True),
    )

    # Message d'introduction de l'agent
    await session.say("Bonjour ! Je suis votre assistant de prise de rendez-vous. Quelle date vous conviendrait ?")


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))