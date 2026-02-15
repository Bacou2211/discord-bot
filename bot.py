import os
import time
import logging
import discord
from discord.ext import commands, tasks
from deep_translator import GoogleTranslator
import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise ValueError("DISCORD_TOKEN ist nicht gesetzt!")

NEWS_CHANNEL_ID = int(os.getenv("NEWS_CHANNEL_ID", "0"))
if NEWS_CHANNEL_ID == 0:
    raise ValueError("NEWS_CHANNEL_ID ist nicht gesetzt!")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# --- Anti-Spam / Duplikat-Schutz für Übersetzungen ---
last_user_ts = {}  # user_id -> timestamp
COOLDOWN_SECONDS = 2.0

# --- News State (damit nichts doppelt gepostet wird) ---
last_news_key = None  # merken wir im RAM (reicht meist; bei Neustart kann 1x repost passieren)

KINGSBOT_URLS = [
    "https://kingshot.net/game-announcements",  # falls das bei dir genau so ist
    "https://kingshot.net/changelog",
]

def fetch_latest_title_and_link(url: str):
    """
    Sehr simple Scrape-Logik:
    - holt Seite
    - nimmt den ersten sinnvollen Link/Title
    Du kannst das später feiner machen, wenn du willst.
    """
    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    # heuristisch: erster Link mit Text, der nicht leer ist
    for a in soup.select("a"):
        title = (a.get_text() or "").strip()
        href = a.get("href")
        if title and href and len(title) > 10:
            if href.startswith("/"):
                href = "https://kingshot.net" + href
            return title, href

    return None, None

@bot.event
async def on_ready():
    logging.info(f"Bot ist online als {bot.user}")
    news_loop.start()

@bot.event
async def on_message(message: discord.Message):
    # eigene Nachrichten / andere Bots ignorieren
    if message.author.bot:
        return

    # Commands ignorieren (damit !tr usw. nicht übersetzt wird)
    if message.content and message.content.strip().startswith("!"):
        await bot.process_commands(message)
        return

    # nur Text
    if not message.content:
        return

    # Cooldown pro User
    now = time.time()
    last = last_user_ts.get(message.author.id, 0)
    if now - last < COOLDOWN_SECONDS:
        return
    last_user_ts[message.author.id] = now

    text = message.content.strip()

    try:
        translation = GoogleTranslator(source="auto", target="en").translate(text)

        # wenn "gleich" bleibt => vermutlich schon Englisch => nicht spammen
        if translation and translation.lower() != text.lower():
            await message.reply(f"🌍 **English:** {translation}", mention_author=False)

    except Exception as e:
        logging.warning(f"Translate Fehler: {e}")

    await bot.process_commands(message)

@tasks.loop(minutes=10)
async def news_loop():
    global last_news_key

    channel = bot.get_channel(NEWS_CHANNEL_ID)
    if channel is None:
        logging.warning("NEWS_CHANNEL_ID Channel nicht gefunden (Bot hat Zugriff?)")
        return

    try:
        best_title = None
        best_link = None
        best_key = None

        # wir checken beide Seiten und nehmen den "ersten gefundenen" aktuellen Eintrag
        for url in KINGSBOT_URLS:
            title, link = fetch_latest_title_and_link(url)
            if title and link:
                key = f"{title}|{link}"
                # nimm den ersten gültigen Treffer (oder du kannst später Priorität bauen)
                best_title, best_link, best_key = title, link, key
                break

        if not best_key:
            logging.info("Keine News gefunden.")
            return

        if best_key == last_news_key:
            logging.info("Keine neuen News.")
            return

        last_news_key = best_key
        await channel.send(f"📰 **Kingshot Update/News:** {best_title}\n{best_link}")
        logging.info("News gepostet.")

    except Exception as e:
        logging.warning(f"News Loop Fehler: {e}")

bot.run(TOKEN)