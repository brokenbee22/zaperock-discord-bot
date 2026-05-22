"""
Music / DJ Cog
Requires: yt-dlp, PyNaCl, FFmpeg on PATH
"""

import discord
from discord.ext import commands
import asyncio
import yt_dlp
import functools
import itertools
import math
import logging
from async_timeout import timeout

log = logging.getLogger("GamerBot.music")

# ── YT-DLP options ─────────────────────────────────────────────────────────────
YTDL_OPTIONS = {
    "format": "bestaudio/best",
    "outtmpl": "%(extractor)s-%(id)s-%(title)s.%(ext)s",
    "restrictfilenames": True,
    "noplaylist": False,
    "nocheckcertificate": True,
    "ignoreerrors": False,
    "logtostderr": False,
    "quiet": True,
    "no_warnings": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}

ytdl = yt_dlp.YoutubeDL(YTDL_OPTIONS)


# ── Audio Source ───────────────────────────────────────────────────────────────
class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get("title")
        self.url = data.get("webpage_url")
        self.thumbnail = data.get("thumbnail")
        self.duration = data.get("duration", 0)
        self.uploader = data.get("uploader", "Unknown")

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=True):
        loop = loop or asyncio.get_event_loop()
        data = await loop.run_in_executor(
            None, functools.partial(ytdl.extract_info, url, download=not stream)
        )
        if "entries" in data:
            data = data["entries"][0]
        filename = data["url"] if stream else ytdl.prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **FFMPEG_OPTIONS), data=data)

    @staticmethod
    def fmt_duration(seconds):
        m, s = divmod(int(seconds), 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


# ── Song Queue ─────────────────────────────────────────────────────────────────
class SongQueue(asyncio.Queue):
    def __getitem__(self, item):
        if isinstance(item, slice):
            return list(itertools.islice(self._queue, item.start, item.stop, item.step))
        return list(self._queue)[item]

    def __len__(self):
        return self.qsize()

    def clear(self):
        self._queue.clear()

    def shuffle(self):
        import random
        random.shuffle(self._queue)

    def remove(self, index):
        del self._queue[index]


# ── Voice State ────────────────────────────────────────────────────────────────
class VoiceState:
    def __init__(self, bot, ctx):
        self.bot = bot
        self._ctx = ctx
        self.current = None
        self.voice = None
        self.next = asyncio.Event()
        self.songs = SongQueue()
        self.loop = False
        self.volume = 0.5
        self.skip_votes = set()
        self.audio_player = bot.loop.create_task(self.audio_player_task())

    def is_playing(self):
        return self.voice and self.current

    async def audio_player_task(self):
        while True:
            self.next.clear()
            if not self.loop:
                try:
                    async with timeout(180):
                        self.current = await self.songs.get()
                except asyncio.TimeoutError:
                    self.bot.loop.create_task(self.stop())
                    return
            self.current.volume = self.volume
            self.voice.play(self.current, after=self.play_next_song)
            await self.current.channel.send(embed=self._now_playing_embed())
            await self.next.wait()

    def play_next_song(self, error=None):
        if error:
            log.error(f"Audio player error: {error}")
        self.next.set()

    def _now_playing_embed(self):
        src = self.current
        em = discord.Embed(title="🎵 Now Playing", color=0x00ff88)
        em.description = f"[{src.title}]({src.url})"
        em.set_thumbnail(url=src.thumbnail or "")
        em.add_field(name="Duration", value=YTDLSource.fmt_duration(src.duration))
        em.add_field(name="Uploader", value=src.uploader)
        em.add_field(name="Volume", value=f"{int(self.volume * 100)}%")
        em.set_footer(text=f"Requested by {src.requester}")
        return em

    async def stop(self):
        self.songs.clear()
        if self.voice:
            await self.voice.disconnect()
            self.voice = None


# ── Cog ────────────────────────────────────────────────────────────────────────
class Music(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.voice_states = {}

    def get_voice_state(self, ctx):
        state = self.voice_states.get(ctx.guild.id)
        if not state or not state.voice:
            state = VoiceState(self.bot, ctx)
            self.voice_states[ctx.guild.id] = state
        return state

    def cog_unload(self):
        for state in self.voice_states.values():
            self.bot.loop.create_task(state.stop())

    def _is_dj(self, ctx):
        dj_role = discord.utils.get(ctx.guild.roles, name=ctx.bot.config.get("dj_role_name", "DJ"))
        return dj_role in ctx.author.roles or ctx.author.guild_permissions.administrator

    async def cog_before_invoke(self, ctx):
        ctx.voice_state = self.get_voice_state(ctx)

    # ── Join ───────────────────────────────────────────────────────────────────
    @commands.command(name="join", aliases=["connect"])
    async def join(self, ctx):
        """Join your voice channel."""
        if not ctx.author.voice:
            return await ctx.send("❌ You're not in a voice channel.")
        channel = ctx.author.voice.channel
        if ctx.voice_state.voice:
            await ctx.voice_state.voice.move_to(channel)
        else:
            ctx.voice_state.voice = await channel.connect()
        await ctx.send(f"🔊 Joined **{channel.name}**")

    # ── Play ───────────────────────────────────────────────────────────────────
    @commands.command(name="play", aliases=["p"])
    async def play(self, ctx, *, query: str):
        """Play a song or add it to the queue. Accepts URLs or search terms."""
        if not ctx.voice_state.voice:
            await ctx.invoke(self.join)

        async with ctx.typing():
            try:
                source = await YTDLSource.from_url(query, loop=self.bot.loop, stream=True)
                source.requester = ctx.author.display_name
                source.channel = ctx.channel
            except Exception as e:
                return await ctx.send(f"❌ Could not process: {e}")

            await ctx.voice_state.songs.put(source)
            pos = len(ctx.voice_state.songs)
            em = discord.Embed(color=0x5865f2)
            em.description = f"✅ **Queued:** [{source.title}]({source.url}) — `{YTDLSource.fmt_duration(source.duration)}`"
            if pos > 1:
                em.set_footer(text=f"Position in queue: #{pos}")
            await ctx.send(embed=em)

    # ── Skip ───────────────────────────────────────────────────────────────────
    @commands.command(name="skip", aliases=["s"])
    async def skip(self, ctx):
        """Vote to skip. DJ/Admin can force skip."""
        if not ctx.voice_state.is_playing():
            return await ctx.send("❌ Nothing is playing.")
        if self._is_dj(ctx):
            ctx.voice_state.voice.stop()
            return await ctx.send("⏭️ Force skipped.")

        ctx.voice_state.skip_votes.add(ctx.author.id)
        needed = math.ceil(len(ctx.voice_state.voice.channel.members) * 0.5)
        if len(ctx.voice_state.skip_votes) >= needed:
            ctx.voice_state.voice.stop()
            await ctx.send("⏭️ Skip vote passed!")
        else:
            await ctx.send(f"⏩ Skip vote: {len(ctx.voice_state.skip_votes)}/{needed}")

    # ── Pause / Resume ─────────────────────────────────────────────────────────
    @commands.command(name="pause")
    async def pause(self, ctx):
        """Pause playback."""
        if ctx.voice_state.voice.is_playing():
            ctx.voice_state.voice.pause()
            await ctx.send("⏸️ Paused.")

    @commands.command(name="resume", aliases=["res"])
    async def resume(self, ctx):
        """Resume playback."""
        if ctx.voice_state.voice.is_paused():
            ctx.voice_state.voice.resume()
            await ctx.send("▶️ Resumed.")

    # ── Stop ───────────────────────────────────────────────────────────────────
    @commands.command(name="stop")
    async def stop(self, ctx):
        """Stop and clear the queue."""
        ctx.voice_state.songs.clear()
        if ctx.voice_state.voice.is_playing():
            ctx.voice_state.voice.stop()
        await ctx.send("⏹️ Stopped and queue cleared.")

    # ── Volume ─────────────────────────────────────────────────────────────────
    @commands.command(name="volume", aliases=["vol"])
    async def volume(self, ctx, volume: int):
        """Set volume (0–100). DJ only."""
        if not self._is_dj(ctx):
            return await ctx.send("❌ Only DJs can change volume.")
        if not 0 <= volume <= 100:
            return await ctx.send("❌ Volume must be between 0 and 100.")
        ctx.voice_state.volume = volume / 100
        if ctx.voice_state.current:
            ctx.voice_state.current.volume = volume / 100
        await ctx.send(f"🔊 Volume set to **{volume}%**")

    # ── Queue ──────────────────────────────────────────────────────────────────
    @commands.command(name="queue", aliases=["q"])
    async def queue(self, ctx, page: int = 1):
        """Show the current queue."""
        if not ctx.voice_state.songs and not ctx.voice_state.current:
            return await ctx.send("📭 Queue is empty.")

        items_per_page = 10
        pages = math.ceil(len(ctx.voice_state.songs) / items_per_page)
        start = (page - 1) * items_per_page
        end = start + items_per_page

        queue_list = "\n".join(
            f"`{i + 1}.` [{s.title}]({s.url}) — `{YTDLSource.fmt_duration(s.duration)}`"
            for i, s in enumerate(ctx.voice_state.songs[start:end], start=start)
        )

        em = discord.Embed(title="🎶 Queue", color=0x5865f2)
        if ctx.voice_state.current:
            em.add_field(
                name="Now Playing",
                value=f"[{ctx.voice_state.current.title}]({ctx.voice_state.current.url})",
                inline=False
            )
        em.add_field(name="Up Next", value=queue_list or "Nothing queued", inline=False)
        em.set_footer(text=f"Page {page}/{max(pages, 1)} • {len(ctx.voice_state.songs)} songs queued")
        await ctx.send(embed=em)

    # ── Shuffle ────────────────────────────────────────────────────────────────
    @commands.command(name="shuffle")
    async def shuffle(self, ctx):
        """Shuffle the queue. DJ only."""
        if not self._is_dj(ctx):
            return await ctx.send("❌ Only DJs can shuffle.")
        if not ctx.voice_state.songs:
            return await ctx.send("❌ Queue is empty.")
        ctx.voice_state.songs.shuffle()
        await ctx.send("🔀 Queue shuffled!")

    # ── Loop ───────────────────────────────────────────────────────────────────
    @commands.command(name="loop")
    async def loop(self, ctx):
        """Toggle loop for the current song."""
        ctx.voice_state.loop = not ctx.voice_state.loop
        await ctx.send(f"🔁 Loop {'enabled' if ctx.voice_state.loop else 'disabled'}.")

    # ── Now Playing ────────────────────────────────────────────────────────────
    @commands.command(name="nowplaying", aliases=["np"])
    async def nowplaying(self, ctx):
        """Show what's currently playing."""
        if not ctx.voice_state.current:
            return await ctx.send("❌ Nothing is playing right now.")
        await ctx.send(embed=ctx.voice_state._now_playing_embed())

    # ── Leave ──────────────────────────────────────────────────────────────────
    @commands.command(name="leave", aliases=["dc", "disconnect"])
    async def leave(self, ctx):
        """Disconnect the bot from voice."""
        if not ctx.voice_state.voice:
            return await ctx.send("❌ Not connected to a voice channel.")
        await ctx.voice_state.stop()
        await ctx.send("👋 Disconnected.")
        del self.voice_states[ctx.guild.id]

    # ── Remove ─────────────────────────────────────────────────────────────────
    @commands.command(name="remove")
    async def remove(self, ctx, index: int):
        """Remove a song from the queue by position."""
        if not ctx.voice_state.songs:
            return await ctx.send("❌ Queue is empty.")
        if not 1 <= index <= len(ctx.voice_state.songs):
            return await ctx.send("❌ Invalid index.")
        ctx.voice_state.songs.remove(index - 1)
        await ctx.send(f"🗑️ Removed song #{index} from the queue.")


async def setup(bot):
    await bot.add_cog(Music(bot))
