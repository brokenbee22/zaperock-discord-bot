"""
Game Stats Cog
- Steam: profile, recent games (Steam API)
- Valorant / Apex / Fortnite: Tracker.gg public API
"""

import discord
from discord.ext import commands
import aiohttp
import logging

log = logging.getLogger("GamerBot.gamestats")

TRACKER_BASE = "https://public-api.tracker.gg/v2"
STEAM_BASE   = "https://api.steampowered.com"

GAME_SLUGS = {
    "valorant":  "valorant",
    "apex":      "apex",
    "fortnite":  "fortnite",
    "csgo":      "csgo",
    "cs2":       "csgo",
    "rocketleague": "rocket-league",
    "rl":        "rocket-league",
    "r6":        "r6siege",
    "rainbow6":  "r6siege",
}


class GameStats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.session: aiohttp.ClientSession | None = None

    async def cog_load(self):
        self.session = aiohttp.ClientSession()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    def _tracker_headers(self):
        return {"TRN-Api-Key": self.bot.config.get("tracker_api_key", "")}

    # ── Steam ──────────────────────────────────────────────────────────────────
    @commands.command(name="steam")
    async def steam_profile(self, ctx, steam_id: str):
        """Look up a Steam profile. Accepts SteamID64 or vanity URL."""
        key = self.bot.config.get("steam_api_key", "")
        if not key:
            return await ctx.send("❌ No Steam API key configured.")

        async with ctx.typing():
            # Resolve vanity URL
            if not steam_id.isdigit():
                r = await self.session.get(
                    f"{STEAM_BASE}/ISteamUser/ResolveVanityURL/v0001/",
                    params={"key": key, "vanityurl": steam_id}
                )
                data = await r.json()
                if data["response"].get("success") != 1:
                    return await ctx.send("❌ Could not resolve Steam vanity URL.")
                steam_id = data["response"]["steamid"]

            # Fetch summary
            r = await self.session.get(
                f"{STEAM_BASE}/ISteamUser/GetPlayerSummaries/v0002/",
                params={"key": key, "steamids": steam_id}
            )
            data = await r.json()
            players = data["response"].get("players", [])
            if not players:
                return await ctx.send("❌ Player not found.")
            p = players[0]

            # Recent games
            rg = await self.session.get(
                f"{STEAM_BASE}/IPlayerService/GetRecentlyPlayedGames/v0001/",
                params={"key": key, "steamid": steam_id, "count": 5}
            )
            rg_data = await rg.json()
            recent = rg_data.get("response", {}).get("games", [])

            status_map = {0: "Offline", 1: "Online", 2: "Busy", 3: "Away", 4: "Snooze", 5: "Looking to Trade", 6: "Looking to Play"}

            em = discord.Embed(
                title=p.get("personaname", "Unknown"),
                url=p.get("profileurl", ""),
                color=0x1b2838
            )
            em.set_thumbnail(url=p.get("avatarfull", ""))
            em.add_field(name="Status", value=status_map.get(p.get("personastate", 0), "Unknown"))
            em.add_field(name="SteamID64", value=steam_id)

            if recent:
                games_str = "\n".join(
                    f"• **{g['name']}** — {round(g['playtime_2weeks']/60, 1)}h (2 weeks)"
                    for g in recent[:5]
                )
                em.add_field(name="Recent Games", value=games_str, inline=False)

            em.set_footer(text="Steam")
            await ctx.send(embed=em)

    # ── Tracker.gg generic ─────────────────────────────────────────────────────
    @commands.command(name="stats")
    async def game_stats(self, ctx, game: str, *, username: str):
        """
        Look up stats for a game via Tracker.gg.
        Usage: !stats valorant RiotName#TAG
        Games: valorant, apex, fortnite, csgo/cs2, rl, r6
        """
        slug = GAME_SLUGS.get(game.lower())
        if not slug:
            keys = ", ".join(GAME_SLUGS.keys())
            return await ctx.send(f"❌ Unknown game. Supported: `{keys}`")

        key = self.bot.config.get("tracker_api_key", "")
        if not key:
            return await ctx.send("❌ No Tracker.gg API key configured.")

        async with ctx.typing():
            url = f"{TRACKER_BASE}/{slug}/standard/profile/riot/{username}"
            r = await self.session.get(url, headers=self._tracker_headers())
            if r.status == 404:
                return await ctx.send(f"❌ Profile `{username}` not found on Tracker.gg.")
            if r.status == 429:
                return await ctx.send("⚠️ Rate limited by Tracker.gg. Try again shortly.")
            if r.status != 200:
                return await ctx.send(f"❌ Tracker.gg returned status {r.status}.")

            data = await r.json()
            segments = data.get("data", {}).get("segments", [])
            if not segments:
                return await ctx.send("❌ No stats found.")

            overview = segments[0]
            meta = overview.get("metadata", {})
            stats = overview.get("stats", {})

            em = discord.Embed(
                title=f"{game.upper()} — {username}",
                color=0xff4655 if slug == "valorant" else 0xe8281b
            )
            em.set_footer(text="Powered by Tracker.gg")

            # Pull common stat keys
            WANTED = ["kills", "deaths", "kd", "kdRatio", "wins", "losses", "winPct",
                      "matchesPlayed", "damagePerMatch", "headshotsPercentage",
                      "rank", "peakRank", "timePlayed"]
            for key_name in WANTED:
                if key_name in stats:
                    stat = stats[key_name]
                    em.add_field(
                        name=stat.get("displayName", key_name),
                        value=stat.get("displayValue", "N/A")
                    )

            if meta.get("imageUrl"):
                em.set_thumbnail(url=meta["imageUrl"])

            await ctx.send(embed=em)


async def setup(bot):
    await bot.add_cog(GameStats(bot))
