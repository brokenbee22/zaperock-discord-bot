"""
Fun / Gamer Cog
- !coinflip, !roll, !8ball, !meme
- !poll (reaction poll)
- !trivia (gaming trivia)
- !rps (rock paper scissors)
- !serverinfo, !userinfo
"""

import discord
from discord.ext import commands
import random, asyncio, aiohttp, logging

log = logging.getLogger("GamerBot.fun")

EIGHT_BALL_RESPONSES = [
    "✅ It is certain.", "✅ It is decidedly so.", "✅ Without a doubt.",
    "✅ Yes, definitely.", "✅ You may rely on it.", "✅ As I see it, yes.",
    "✅ Most likely.", "✅ Outlook good.", "✅ Yes.", "✅ Signs point to yes.",
    "🤔 Reply hazy, try again.", "🤔 Ask again later.", "🤔 Better not tell you now.",
    "🤔 Cannot predict now.", "🤔 Concentrate and ask again.",
    "❌ Don't count on it.", "❌ My reply is no.", "❌ My sources say no.",
    "❌ Outlook not so good.", "❌ Very doubtful.",
]

TRIVIA = [
    {"q": "What year was the first *Counter-Strike* released?", "a": "2000"},
    {"q": "What is the max level in the original *Diablo II*?", "a": "99"},
    {"q": "Which game popularized the 'Battle Royale' genre on PC with 100 players?", "a": "PUBG"},
    {"q": "What color is the health bar in *Dark Souls*?", "a": "Red"},
    {"q": "In *Minecraft*, what material do you need to create a Nether Portal?", "a": "Obsidian"},
    {"q": "Which FPS game features operators like Jäger and Ash?", "a": "Rainbow Six Siege"},
    {"q": "What company developed *Valorant*?", "a": "Riot Games"},
    {"q": "Name the currency in *Fortnite*'s Battle Royale mode.", "a": "V-Bucks"},
    {"q": "What is the rarest item rarity in most RPGs called?", "a": "Legendary"},
    {"q": "In *League of Legends*, how many players are on each team?", "a": "5"},
    {"q": "What is the name of the main protagonist in *The Witcher 3*?", "a": "Geralt"},
    {"q": "*Elden Ring* was developed by which studio?", "a": "FromSoftware"},
]


class Fun(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.session: aiohttp.ClientSession | None = None

    async def cog_load(self):
        self.session = aiohttp.ClientSession()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    # ── Coin flip ──────────────────────────────────────────────────────────────
    @commands.command(name="coinflip", aliases=["flip", "coin"])
    async def coinflip(self, ctx):
        """Flip a coin."""
        result = random.choice(["🪙 Heads!", "🪙 Tails!"])
        await ctx.send(result)

    # ── Dice roll ──────────────────────────────────────────────────────────────
    @commands.command(name="roll")
    async def roll(self, ctx, dice: str = "1d6"):
        """Roll dice. Usage: !roll 2d20"""
        try:
            parts = dice.lower().split("d")
            num, sides = int(parts[0]), int(parts[1])
            if not (1 <= num <= 20 and 2 <= sides <= 1000):
                raise ValueError
        except (ValueError, IndexError):
            return await ctx.send("❌ Usage: `!roll 2d20` (max 20 dice, up to d1000)")
        results = [random.randint(1, sides) for _ in range(num)]
        total = sum(results)
        rolls_str = ", ".join(str(r) for r in results)
        await ctx.send(f"🎲 **{dice}** → [{rolls_str}] = **{total}**")

    # ── 8Ball ──────────────────────────────────────────────────────────────────
    @commands.command(name="8ball", aliases=["ask"])
    async def eight_ball(self, ctx, *, question: str):
        """Ask the Magic 8-Ball a question."""
        em = discord.Embed(color=0x2b2d31)
        em.add_field(name="❓ Question", value=question, inline=False)
        em.add_field(name="🎱 Answer", value=random.choice(EIGHT_BALL_RESPONSES), inline=False)
        await ctx.send(embed=em)

    # ── Meme ───────────────────────────────────────────────────────────────────
    @commands.command(name="meme")
    async def meme(self, ctx):
        """Fetch a random gaming meme from Reddit."""
        async with ctx.typing():
            try:
                r = await self.session.get(
                    "https://www.reddit.com/r/gaming/random/.json",
                    headers={"User-Agent": "GamerBot/1.0"}
                )
                data = await r.json()
                post = data[0]["data"]["children"][0]["data"]
                if post.get("over_18") and not ctx.channel.is_nsfw():
                    return await ctx.send("🔞 That meme is NSFW — use an NSFW channel.")
                em = discord.Embed(title=post["title"], url=f"https://reddit.com{post['permalink']}", color=0xff4500)
                em.set_image(url=post.get("url", ""))
                em.set_footer(text=f"👍 {post['ups']} | r/gaming")
                await ctx.send(embed=em)
            except Exception as e:
                await ctx.send(f"❌ Could not fetch meme: {e}")

    # ── Poll ───────────────────────────────────────────────────────────────────
    @commands.command(name="poll")
    async def poll(self, ctx, *, question: str):
        """Create a quick 👍/👎 poll."""
        em = discord.Embed(title="📊 Poll", description=question, color=0x5865f2)
        em.set_footer(text=f"Poll by {ctx.author.display_name}")
        msg = await ctx.send(embed=em)
        await msg.add_reaction("👍")
        await msg.add_reaction("👎")
        await ctx.message.delete()

    # ── Advanced poll ──────────────────────────────────────────────────────────
    @commands.command(name="multipoll")
    async def multipoll(self, ctx, question: str, *options):
        """
        Create a multi-option poll.
        Usage: !multipoll "Favourite game?" "Valorant" "CS2" "Apex"
        """
        if len(options) < 2 or len(options) > 9:
            return await ctx.send("❌ Provide 2–9 options (quoted). Example:\n`!multipoll \"Best FPS?\" \"Valorant\" \"CS2\" \"Apex\"`")
        EMOJIS = ["1️⃣","2️⃣","3️⃣","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣"]
        lines = "\n".join(f"{EMOJIS[i]} {opt}" for i, opt in enumerate(options))
        em = discord.Embed(title=f"📊 {question}", description=lines, color=0x5865f2)
        em.set_footer(text=f"Poll by {ctx.author.display_name}")
        msg = await ctx.send(embed=em)
        for i in range(len(options)):
            await msg.add_reaction(EMOJIS[i])

    # ── Trivia ─────────────────────────────────────────────────────────────────
    @commands.command(name="trivia")
    async def trivia(self, ctx):
        """Answer a random gaming trivia question. 20 seconds to answer."""
        q = random.choice(TRIVIA)
        em = discord.Embed(title="🎮 Gaming Trivia", description=q["q"], color=0x5865f2)
        em.set_footer(text="You have 20 seconds!")
        await ctx.send(embed=em)

        def check(m):
            return m.channel == ctx.channel and not m.author.bot

        try:
            msg = await self.bot.wait_for("message", timeout=20.0, check=check)
            if q["a"].lower() in msg.content.lower():
                await ctx.send(f"✅ Correct, {msg.author.mention}! The answer was **{q['a']}** 🏆")
            else:
                await ctx.send(f"❌ Wrong! The answer was **{q['a']}**.")
        except asyncio.TimeoutError:
            await ctx.send(f"⏰ Time's up! The answer was **{q['a']}**.")

    # ── Rock Paper Scissors ────────────────────────────────────────────────────
    @commands.command(name="rps")
    async def rps(self, ctx, choice: str):
        """Play Rock Paper Scissors. !rps rock/paper/scissors"""
        choice = choice.lower()
        moves = ["rock", "paper", "scissors"]
        if choice not in moves:
            return await ctx.send("❌ Choose `rock`, `paper`, or `scissors`.")
        bot_choice = random.choice(moves)
        emojis = {"rock": "🪨", "paper": "📄", "scissors": "✂️"}
        if choice == bot_choice:
            result = "🤝 It's a tie!"
        elif (choice == "rock" and bot_choice == "scissors") or \
             (choice == "scissors" and bot_choice == "paper") or \
             (choice == "paper" and bot_choice == "rock"):
            result = "🏆 You win!"
        else:
            result = "💀 Bot wins!"
        await ctx.send(f"{emojis[choice]} vs {emojis[bot_choice]} — **{result}**")

    # ── Server info ────────────────────────────────────────────────────────────
    @commands.command(name="serverinfo", aliases=["si"])
    async def serverinfo(self, ctx):
        """Display server information."""
        g = ctx.guild
        em = discord.Embed(title=g.name, color=0x5865f2)
        em.set_thumbnail(url=g.icon.url if g.icon else "")
        em.add_field(name="Owner", value=str(g.owner))
        em.add_field(name="Members", value=g.member_count)
        em.add_field(name="Channels", value=len(g.channels))
        em.add_field(name="Roles", value=len(g.roles))
        em.add_field(name="Boosts", value=g.premium_subscription_count)
        em.add_field(name="Created", value=g.created_at.strftime("%b %d, %Y"))
        await ctx.send(embed=em)

    # ── User info ──────────────────────────────────────────────────────────────
    @commands.command(name="userinfo", aliases=["ui", "whois"])
    async def userinfo(self, ctx, member: discord.Member = None):
        """Display info about a user."""
        m = member or ctx.author
        roles = [r.mention for r in m.roles if r != ctx.guild.default_role]
        em = discord.Embed(color=m.color or 0x5865f2)
        em.set_author(name=str(m), icon_url=m.display_avatar.url)
        em.set_thumbnail(url=m.display_avatar.url)
        em.add_field(name="ID", value=m.id)
        em.add_field(name="Nickname", value=m.nick or "None")
        em.add_field(name="Account Created", value=m.created_at.strftime("%b %d, %Y"))
        em.add_field(name="Joined Server", value=m.joined_at.strftime("%b %d, %Y") if m.joined_at else "N/A")
        em.add_field(name=f"Roles ({len(roles)})", value=" ".join(roles[:10]) or "None", inline=False)
        await ctx.send(embed=em)


async def setup(bot):
    await bot.add_cog(Fun(bot))
