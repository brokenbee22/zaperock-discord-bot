"""
Roles Cog
- Reaction-role panel (from config self_roles)
- !giverole / !removerole for mods
"""

import discord
from discord.ext import commands
import json, logging
from pathlib import Path

log = logging.getLogger("GamerBot.roles")
ROLE_MSG_FILE = Path("data/logs/role_messages.json")


def load_role_msgs():
    if ROLE_MSG_FILE.exists():
        with open(ROLE_MSG_FILE) as f:
            return json.load(f)
    return {}


def save_role_msgs(data):
    ROLE_MSG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(ROLE_MSG_FILE, "w") as f:
        json.dump(data, f, indent=2)


class Roles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ── Role panel ─────────────────────────────────────────────────────────────
    @commands.command(name="rolepanel")
    @commands.has_permissions(administrator=True)
    async def role_panel(self, ctx):
        """Post the self-role selection panel in the current channel."""
        self_roles = self.bot.config.get("self_roles", [])
        if not self_roles:
            return await ctx.send("❌ No self_roles configured in config.json.")

        lines = "\n".join(
            f"{r['emoji']} — **{r['role_name']}** — {r.get('description', '')}"
            for r in self_roles
        )
        em = discord.Embed(
            title="🎮 Self-Roles",
            description=f"React to assign yourself a role!\n\n{lines}",
            color=0x5865f2
        )
        em.set_footer(text="React to get a role • React again to remove it")
        msg = await ctx.send(embed=em)

        for r in self_roles:
            try:
                await msg.add_reaction(r["emoji"])
            except Exception:
                log.warning(f"Could not add reaction {r['emoji']}")

        # Store message ID → role map
        role_msgs = load_role_msgs()
        role_msgs[str(msg.id)] = {r["emoji"]: r["role_name"] for r in self_roles}
        save_role_msgs(role_msgs)

        await ctx.message.delete()

    # ── Reaction add ───────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id:
            return
        role_msgs = load_role_msgs()
        if str(payload.message_id) not in role_msgs:
            return

        emoji = str(payload.emoji)
        role_name = role_msgs[str(payload.message_id)].get(emoji)
        if not role_name:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        role = discord.utils.get(guild.roles, name=role_name)
        if not role:
            return
        member = guild.get_member(payload.user_id)
        if member:
            await member.add_roles(role, reason="Self-role panel")

    # ── Reaction remove ────────────────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id:
            return
        role_msgs = load_role_msgs()
        if str(payload.message_id) not in role_msgs:
            return

        emoji = str(payload.emoji)
        role_name = role_msgs[str(payload.message_id)].get(emoji)
        if not role_name:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        role = discord.utils.get(guild.roles, name=role_name)
        if not role:
            return
        member = guild.get_member(payload.user_id)
        if member:
            await member.remove_roles(role, reason="Self-role panel removal")

    # ── Manual give/remove ─────────────────────────────────────────────────────
    @commands.command(name="giverole")
    @commands.has_permissions(manage_roles=True)
    async def give_role(self, ctx, member: discord.Member, *, role: discord.Role):
        """Give a role to a member."""
        await member.add_roles(role)
        await ctx.send(f"✅ Gave **{role.name}** to {member.mention}.")

    @commands.command(name="removerole")
    @commands.has_permissions(manage_roles=True)
    async def remove_role(self, ctx, member: discord.Member, *, role: discord.Role):
        """Remove a role from a member."""
        await member.remove_roles(role)
        await ctx.send(f"✅ Removed **{role.name}** from {member.mention}.")


async def setup(bot):
    await bot.add_cog(Roles(bot))
