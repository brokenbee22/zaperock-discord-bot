"""
XP / Leveling Cog
- XP per message with cooldown
- Level-up announcements
- Leaderboard
- !rank, !leaderboard, !setxp (admin)
"""

import discord
from discord.ext import commands
from datetime import datetime, timezone
import json, math, logging, time
from pathlib import Path

log = logging.getLogger("GamerBot.xp")
XP_FILE = Path("data/xp/xp.json")


def load_xp():
    if XP_FILE.exists():
        with open(XP_FILE) as f:
            return json.load(f)
    return {}


def save_xp(data):
    XP_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(XP_FILE, "w") as f:
        json.dump(data, f, indent=2)


def xp_for_level(level: int) -> int:
    """XP needed to reach a given level. Exponential curve."""
    return 5 * (level ** 2) + 50 * level + 100


def level_from_xp(xp: int) -> int:
    level = 0
    while xp >= xp_for_level(level):
        xp -= xp_for_level(level)
        level += 1
    return level


def xp_progress(total_xp: int):
    """Returns (current_level, xp_in_level, xp_needed_for_next)."""
    level = 0
    remaining = total_xp
    while remaining >= xp_for_level(level):
        remaining -= xp_for_level(level)
        level += 1
    return level, remaining, xp_for_level(level)


# Level-up role thresholds: {level: "Role Name"}
LEVEL_ROLES = {
    5:  "Level 5",
    10: "Level 10",
    20: "Level 20",
    30: "Level 30",
    50: "Level 50",
}


class XP(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._cooldowns: dict[str, float] = {}   # "guild_user" → timestamp

    def _key(self, guild_id, user_id):
        return f"{guild_id}_{user_id}"

    def _get_data(self, xp_db, guild_id, user_id):
        gid = str(guild_id)
        uid = str(user_id)
        if gid not in xp_db:
            xp_db[gid] = {}
        if uid not in xp_db[gid]:
            xp_db[gid][uid] = {"xp": 0, "messages": 0}
        return xp_db[gid][uid]

    # ── Message listener ───────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        cooldown = self.bot.config.get("xp_cooldown_seconds", 60)
        xp_gain  = self.bot.config.get("xp_per_message", 10)
        key = self._key(message.guild.id, message.author.id)
        now = time.time()

        if now - self._cooldowns.get(key, 0) < cooldown:
            return
        self._cooldowns[key] = now

        xp_db = load_xp()
        entry = self._get_data(xp_db, message.guild.id, message.author.id)
        old_level, _, _ = xp_progress(entry["xp"])

        entry["xp"] += xp_gain
        entry["messages"] = entry.get("messages", 0) + 1
        save_xp(xp_db)

        new_level, _, _ = xp_progress(entry["xp"])
        if new_level > old_level:
            await self._on_level_up(message, new_level)

    async def _on_level_up(self, message: discord.Message, level: int):
        # Announce
        ch_id = self.bot.config.get("level_up_channel_id")
        ch = message.guild.get_channel(ch_id) if ch_id else message.channel
        em = discord.Embed(
            title="⬆️ Level Up!",
            description=f"🎉 {message.author.mention} reached **Level {level}**!",
            color=0xffd700
        )
        if ch:
            await ch.send(embed=em)

        # Assign level role if configured
        role_name = LEVEL_ROLES.get(level)
        if role_name:
            role = discord.utils.get(message.guild.roles, name=role_name)
            if role:
                try:
                    await message.author.add_roles(role, reason=f"Reached level {level}")
                except discord.Forbidden:
                    pass

    # ── !rank ──────────────────────────────────────────────────────────────────
    @commands.command(name="rank", aliases=["level", "xp"])
    async def rank(self, ctx, member: discord.Member = None):
        """Show your (or another member's) rank card."""
        member = member or ctx.author
        xp_db = load_xp()
        entry = self._get_data(xp_db, ctx.guild.id, member.id)
        total_xp = entry["xp"]
        level, current, needed = xp_progress(total_xp)

        bar_length = 20
        filled = int(bar_length * current / max(needed, 1))
        bar = "█" * filled + "░" * (bar_length - filled)

        em = discord.Embed(color=member.color or 0x5865f2)
        em.set_author(name=member.display_name, icon_url=member.display_avatar.url)
        em.add_field(name="Level", value=str(level))
        em.add_field(name="Total XP", value=str(total_xp))
        em.add_field(name="Messages", value=str(entry.get("messages", 0)))
        em.add_field(
            name=f"Progress to Level {level + 1}",
            value=f"`{bar}` {current}/{needed} XP",
            inline=False
        )
        await ctx.send(embed=em)

    # ── !leaderboard ───────────────────────────────────────────────────────────
    @commands.command(name="leaderboard", aliases=["lb", "top"])
    async def leaderboard(self, ctx):
        """Show the top 10 XP leaderboard."""
        xp_db = load_xp()
        guild_data = xp_db.get(str(ctx.guild.id), {})
        sorted_users = sorted(guild_data.items(), key=lambda x: x[1].get("xp", 0), reverse=True)[:10]

        if not sorted_users:
            return await ctx.send("📭 No XP data yet!")

        lines = []
        medals = ["🥇", "🥈", "🥉"]
        for i, (uid, data) in enumerate(sorted_users):
            member = ctx.guild.get_member(int(uid))
            name = member.display_name if member else f"Unknown ({uid})"
            level, _, _ = xp_progress(data.get("xp", 0))
            prefix = medals[i] if i < 3 else f"`{i+1}.`"
            lines.append(f"{prefix} **{name}** — Level {level} ({data.get('xp', 0)} XP)")

        em = discord.Embed(title="🏆 XP Leaderboard", description="\n".join(lines), color=0xffd700)
        em.set_footer(text=ctx.guild.name)
        await ctx.send(embed=em)

    # ── !setxp (admin) ─────────────────────────────────────────────────────────
    @commands.command(name="setxp")
    @commands.has_permissions(administrator=True)
    async def set_xp(self, ctx, member: discord.Member, amount: int):
        """Manually set a member's XP."""
        xp_db = load_xp()
        entry = self._get_data(xp_db, ctx.guild.id, member.id)
        entry["xp"] = max(0, amount)
        save_xp(xp_db)
        level, _, _ = xp_progress(entry["xp"])
        await ctx.send(f"✅ Set **{member}**'s XP to **{amount}** (Level {level}).")

    # ── !resetxp (admin) ───────────────────────────────────────────────────────
    @commands.command(name="resetxp")
    @commands.has_permissions(administrator=True)
    async def reset_xp(self, ctx, member: discord.Member):
        """Reset a member's XP to 0."""
        xp_db = load_xp()
        xp_db.get(str(ctx.guild.id), {}).pop(str(member.id), None)
        save_xp(xp_db)
        await ctx.send(f"✅ Reset **{member}**'s XP.")


async def setup(bot):
    await bot.add_cog(XP(bot))
