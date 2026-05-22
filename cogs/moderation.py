"""
Moderation Cog
kick, ban, unban, mute (timeout), warn, purge, slowmode, lockdown + logging
"""

import discord
from discord.ext import commands
from datetime import datetime, timedelta, timezone
import json, logging
from pathlib import Path

log = logging.getLogger("GamerBot.moderation")
WARNS_FILE = Path("data/logs/warns.json")


def load_warns():
    if WARNS_FILE.exists():
        with open(WARNS_FILE) as f:
            return json.load(f)
    return {}


def save_warns(data):
    WARNS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(WARNS_FILE, "w") as f:
        json.dump(data, f, indent=2)


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _log(self, guild, embed):
        ch_id = self.bot.config.get("mod_log_channel_id")
        if ch_id:
            ch = guild.get_channel(ch_id)
            if ch:
                await ch.send(embed=embed)

    def _mod_embed(self, action, mod, target, reason, color=0xed4245):
        em = discord.Embed(title=f"🔨 {action}", color=color, timestamp=datetime.utcnow())
        em.add_field(name="User", value=f"{target} ({target.id})")
        em.add_field(name="Moderator", value=str(mod))
        em.add_field(name="Reason", value=reason or "No reason provided", inline=False)
        return em

    # ── Kick ───────────────────────────────────────────────────────────────────
    @commands.command(name="kick")
    @commands.has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = None):
        """Kick a member."""
        await member.kick(reason=reason)
        await ctx.send(f"👟 **{member}** was kicked. Reason: {reason or 'None'}")
        await self._log(ctx.guild, self._mod_embed("Kick", ctx.author, member, reason))

    # ── Ban ────────────────────────────────────────────────────────────────────
    @commands.command(name="ban")
    @commands.has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason: str = None):
        """Ban a member."""
        await member.ban(reason=reason, delete_message_days=1)
        await ctx.send(f"🔨 **{member}** was banned. Reason: {reason or 'None'}")
        await self._log(ctx.guild, self._mod_embed("Ban", ctx.author, member, reason))

    # ── Unban ──────────────────────────────────────────────────────────────────
    @commands.command(name="unban")
    @commands.has_permissions(ban_members=True)
    async def unban(self, ctx, *, user_id: int):
        """Unban a user by ID."""
        user = await self.bot.fetch_user(user_id)
        await ctx.guild.unban(user)
        await ctx.send(f"✅ **{user}** was unbanned.")
        await self._log(ctx.guild, self._mod_embed("Unban", ctx.author, user, None, color=0x57f287))

    # ── Mute (Timeout) ─────────────────────────────────────────────────────────
    @commands.command(name="mute", aliases=["timeout"])
    @commands.has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, duration: int = 10, *, reason: str = None):
        """Timeout a member for N minutes (default 10)."""
        until = datetime.now(timezone.utc) + timedelta(minutes=duration)
        await member.timeout(until, reason=reason)
        await ctx.send(f"🔇 **{member}** muted for **{duration}m**. Reason: {reason or 'None'}")
        await self._log(ctx.guild, self._mod_embed(f"Mute ({duration}m)", ctx.author, member, reason, color=0xfee75c))

    # ── Unmute ─────────────────────────────────────────────────────────────────
    @commands.command(name="unmute", aliases=["untimeout"])
    @commands.has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member):
        """Remove a timeout from a member."""
        await member.timeout(None)
        await ctx.send(f"🔊 **{member}** has been unmuted.")

    # ── Warn ───────────────────────────────────────────────────────────────────
    @commands.command(name="warn")
    @commands.has_permissions(kick_members=True)
    async def warn(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        """Warn a member. Warns are stored persistently."""
        warns = load_warns()
        key = str(member.id)
        if key not in warns:
            warns[key] = []
        warns[key].append({"reason": reason, "mod": str(ctx.author), "time": str(datetime.utcnow())})
        save_warns(warns)
        count = len(warns[key])
        await ctx.send(f"⚠️ **{member}** warned ({count} total). Reason: {reason}")
        await self._log(ctx.guild, self._mod_embed(f"Warn (#{count})", ctx.author, member, reason, color=0xfee75c))
        try:
            await member.send(f"⚠️ You were warned in **{ctx.guild.name}**.\nReason: {reason}\nTotal warnings: {count}")
        except discord.Forbidden:
            pass

    # ── Warnings ───────────────────────────────────────────────────────────────
    @commands.command(name="warnings", aliases=["warns"])
    @commands.has_permissions(kick_members=True)
    async def warnings(self, ctx, member: discord.Member):
        """List a member's warnings."""
        warns = load_warns().get(str(member.id), [])
        if not warns:
            return await ctx.send(f"✅ **{member}** has no warnings.")
        lines = [f"`{i+1}.` {w['reason']} — *{w['mod']}* at {w['time'][:16]}" for i, w in enumerate(warns)]
        em = discord.Embed(title=f"⚠️ Warnings for {member}", description="\n".join(lines), color=0xfee75c)
        await ctx.send(embed=em)

    # ── Clearwarns ─────────────────────────────────────────────────────────────
    @commands.command(name="clearwarns")
    @commands.has_permissions(administrator=True)
    async def clearwarns(self, ctx, member: discord.Member):
        """Clear all warnings for a member."""
        warns = load_warns()
        warns.pop(str(member.id), None)
        save_warns(warns)
        await ctx.send(f"✅ Cleared all warnings for **{member}**.")

    # ── Purge ──────────────────────────────────────────────────────────────────
    @commands.command(name="purge", aliases=["clear"])
    @commands.has_permissions(manage_messages=True)
    async def purge(self, ctx, amount: int = 10, member: discord.Member = None):
        """Delete messages. Optionally filter by member."""
        await ctx.message.delete()
        if amount < 1 or amount > 200:
            return await ctx.send("❌ Amount must be between 1 and 200.")
        check = (lambda m: m.author == member) if member else None
        deleted = await ctx.channel.purge(limit=amount, check=check)
        msg = await ctx.send(f"🗑️ Deleted **{len(deleted)}** messages.")
        import asyncio
        await asyncio.sleep(4)
        await msg.delete()

    # ── Slowmode ───────────────────────────────────────────────────────────────
    @commands.command(name="slowmode")
    @commands.has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: int = 0):
        """Set slowmode in the current channel (0 to disable)."""
        await ctx.channel.edit(slowmode_delay=seconds)
        if seconds == 0:
            await ctx.send("✅ Slowmode disabled.")
        else:
            await ctx.send(f"✅ Slowmode set to **{seconds}s**.")

    # ── Lock / Unlock ──────────────────────────────────────────────────────────
    @commands.command(name="lock")
    @commands.has_permissions(manage_channels=True)
    async def lock(self, ctx):
        """Lock the channel so members can't send messages."""
        await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send("🔒 Channel locked.")

    @commands.command(name="unlock")
    @commands.has_permissions(manage_channels=True)
    async def unlock(self, ctx):
        """Unlock the channel."""
        await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send("🔓 Channel unlocked.")


async def setup(bot):
    await bot.add_cog(Moderation(bot))
