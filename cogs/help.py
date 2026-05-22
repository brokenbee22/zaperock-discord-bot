"""
Help Cog — categorized embed help menu.
"""

import discord
from discord.ext import commands


HELP_DATA = {
    "🎵 Music / DJ": [
        ("!join",       "Join your voice channel"),
        ("!play <q>",   "Play a song / search YouTube"),
        ("!skip",       "Vote to skip (DJs force-skip)"),
        ("!pause",      "Pause playback"),
        ("!resume",     "Resume playback"),
        ("!stop",       "Stop & clear queue"),
        ("!queue",      "Show the queue"),
        ("!shuffle",    "Shuffle the queue (DJ)"),
        ("!loop",       "Toggle current song loop"),
        ("!volume <n>", "Set volume 0-100 (DJ)"),
        ("!nowplaying", "Show current track"),
        ("!remove <n>", "Remove song by queue position"),
        ("!leave",      "Disconnect bot"),
    ],
    "🎮 Game Stats": [
        ("!steam <id>",       "Steam profile (ID64 or vanity)"),
        ("!stats <game> <user>","Tracker.gg stats (valorant, apex, cs2, r6, rl…)"),
    ],
    "🎫 Tickets": [
        ("!ticketpanel",      "Post the ticket open panel (Admin)"),
        ("!adduser <@user>",  "Add user to ticket (Mod)"),
        ("!removeuser <@u>",  "Remove user from ticket (Mod)"),
    ],
    "🛡️ Moderation": [
        ("!kick <@u> [reason]",  "Kick a member"),
        ("!ban <@u> [reason]",   "Ban a member"),
        ("!unban <id>",          "Unban by user ID"),
        ("!mute <@u> [mins]",    "Timeout a member"),
        ("!unmute <@u>",         "Remove timeout"),
        ("!warn <@u> <reason>",  "Warn a member"),
        ("!warnings <@u>",       "List warnings"),
        ("!clearwarns <@u>",     "Clear all warnings (Admin)"),
        ("!purge [n] [@u]",      "Delete up to 200 messages"),
        ("!slowmode [secs]",     "Set channel slowmode"),
        ("!lock / !unlock",      "Lock or unlock channel"),
    ],
    "🎭 Roles": [
        ("!rolepanel",           "Post self-role panel (Admin)"),
        ("!giverole <@u> <role>","Give a role (Mod)"),
        ("!removerole <@u> <r>","Remove a role (Mod)"),
    ],
    "⬆️ XP / Levels": [
        ("!rank [@u]",      "Show rank card"),
        ("!leaderboard",    "Top 10 XP leaderboard"),
        ("!setxp <@u> <n>", "Set XP (Admin)"),
        ("!resetxp <@u>",   "Reset XP (Admin)"),
    ],
    "🎉 Fun": [
        ("!coinflip",              "Flip a coin"),
        ("!roll [NdN]",            "Roll dice (e.g. 2d20)"),
        ("!8ball <question>",      "Ask the magic 8-ball"),
        ("!meme",                  "Random gaming meme from Reddit"),
        ("!poll <question>",       "Quick 👍/👎 poll"),
        ("!multipoll \"Q\" o1 o2…","Multi-option reaction poll"),
        ("!trivia",                "Gaming trivia (20s to answer)"),
        ("!rps <rock|paper|scissors>","Play Rock Paper Scissors"),
        ("!serverinfo",            "Server info"),
        ("!userinfo [@u]",         "User info"),
    ],
}


class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help", aliases=["h", "commands"])
    async def help_cmd(self, ctx, *, category: str = None):
        """Show all commands, or details for a specific category."""
        prefix = self.bot.command_prefix

        if category:
            # Find matching category
            match = next(
                (k for k in HELP_DATA if category.lower() in k.lower()),
                None
            )
            if not match:
                return await ctx.send(f"❌ Category `{category}` not found. Use `{prefix}help` to see all categories.")
            cmds = HELP_DATA[match]
            em = discord.Embed(title=match, color=0x5865f2)
            em.description = "\n".join(f"`{c}` — {d}" for c, d in cmds)
            return await ctx.send(embed=em)

        # Overview
        em = discord.Embed(
            title="🤖 GamerBot — Command Help",
            description=f"Prefix: `{prefix}`  •  Use `{prefix}help <category>` for details\n\u200b",
            color=0x5865f2
        )
        for section, cmds in HELP_DATA.items():
            cmd_names = " • ".join(f"`{c.split()[0]}`" for c, _ in cmds[:6])
            more = f" +{len(cmds)-6} more" if len(cmds) > 6 else ""
            em.add_field(name=section, value=cmd_names + more, inline=False)

        em.set_footer(text=f"GamerBot • {len(ctx.guild.members)} members")
        await ctx.send(embed=em)


async def setup(bot):
    await bot.add_cog(Help(bot))
