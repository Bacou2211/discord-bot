import discord
from discord.ext import commands
from deep_translator import GoogleTranslator
import os
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise ValueError("DISCORD_TOKEN ist nicht gesetzt!")



intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Bot ist online als {bot.user}")


@bot.event
async def on_message(message):
    # Eigene Nachrichten ignorieren
    if message.author == bot.user:
        return

    if not message.content:
        return

    text = message.content.strip()

    try:
        translation = GoogleTranslator(source="auto", target="en").translate(text)

        # Wenn Text gleich bleibt → vermutlich schon Englisch
        if translation.lower() != text.lower():
            await message.reply(
                f"🌍 **English:** {translation}",
                mention_author=False
            )

    except Exception:
        pass

    await bot.process_commands(message)


bot.run(TOKEN)

