import discord
from discord.ext import commands
import os
import json
import logging
from pathlib import Path

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("data/logs/bot.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("GamerBot")

# ── Config ────────────────────────────────────────────────────────────────────
CONFIG_PATH = Path("config.json")
if not CONFIG_PATH.exists():
    raise FileNotFoundError("config.json not found. Copy config.example.json and fill in your values.")

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

# ── Intents ───────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
intents.reactions = True

# ── Bot ───────────────────────────────────────────────────────────────────────
class GamerBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=config.get("prefix", "!"),
            intents=intents,
            help_command=None,           # Custom help in fun cog
            case_insensitive=True,
        )
        self.config = config

    async def setup_hook(self):
        cogs = [
            "cogs.music",
            "cogs.gamestats",
            "cogs.tickets",
            "cogs.moderation",
            "cogs.roles",
            "cogs.xp",
            "cogs.fun",
            "cogs.help",
        ]
        for cog in cogs:
            try:
                await self.load_extension(cog)
                log.info(f"✅ Loaded {cog}")
            except Exception as e:
                log.error(f"❌ Failed to load {cog}: {e}")

        await self.tree.sync()
        log.info("Slash commands synced.")

    async def on_ready(self):
        activity = discord.Activity(
            type=discord.ActivityType.playing,
            name=f"{self.config.get('prefix', '!')}help | GamerBot 🎮"
        )
        await self.change_presence(activity=activity)
        log.info(f"GamerBot is online as {self.user} (ID: {self.user.id})")

    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ You don't have permission to use this command.")
        elif isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(f"❌ Missing argument: `{error.param.name}`. Use `{self.command_prefix}help {ctx.command}` for usage.")
        elif isinstance(error, commands.BadArgument):
            await ctx.send(f"❌ Bad argument. Use `{self.command_prefix}help {ctx.command}` for usage.")
        else:
            log.error(f"Unhandled error in {ctx.command}: {error}", exc_info=error)
            await ctx.send("⚠️ An unexpected error occurred. Check the logs.")


bot = GamerBot()

if __name__ == "__main__":
    token = config.get("token")
    if not token or token == "YOUR_BOT_TOKEN_HERE":
        raise ValueError("Set your bot token in config.json!")
    bot.run(token, log_handler=None)
