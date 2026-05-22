"""
Ticket System Cog
Creates private channels per ticket, logs transcripts on close.
"""

import discord
from discord.ext import commands
from datetime import datetime
import json, os, logging
from pathlib import Path

log = logging.getLogger("GamerBot.tickets")
TICKETS_FILE = Path("data/tickets/tickets.json")


def load_tickets():
    if TICKETS_FILE.exists():
        with open(TICKETS_FILE) as f:
            return json.load(f)
    return {}


def save_tickets(data):
    TICKETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(TICKETS_FILE, "w") as f:
        json.dump(data, f, indent=2)


class TicketView(discord.ui.View):
    """Persistent view with Close / Claim buttons inside a ticket channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ticket:close")
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Closing ticket in 5 seconds…", ephemeral=True)
        await interaction.channel.send("🔒 Ticket is being closed…")
        import asyncio
        await asyncio.sleep(5)
        await interaction.channel.delete(reason=f"Ticket closed by {interaction.user}")

    @discord.ui.button(label="📌 Claim", style=discord.ButtonStyle.secondary, custom_id="ticket:claim")
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.channel.set_permissions(interaction.user, send_messages=True, read_messages=True)
        await interaction.response.send_message(f"✅ {interaction.user.mention} has claimed this ticket.", ephemeral=False)


class OpenTicketView(discord.ui.View):
    """The 'Open a Ticket' button posted in a channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎫 Open a Ticket", style=discord.ButtonStyle.primary, custom_id="ticket:open")
    async def open_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        user = interaction.user
        tickets = load_tickets()
        guild_tickets = tickets.get(str(guild.id), {})

        # Check if user already has an open ticket
        for ch_id in guild_tickets.values():
            ch = guild.get_channel(int(ch_id))
            if ch and ch.name == f"ticket-{user.name.lower()}":
                return await interaction.followup.send(f"❌ You already have an open ticket: {ch.mention}", ephemeral=True)

        # Category
        config = interaction.client.config
        cat_id = config.get("ticket_category_id")
        category = guild.get_channel(cat_id) if cat_id else None

        # Permissions
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True, manage_channels=True),
        }
        # Add mod role
        mod_role = discord.utils.get(guild.roles, name=config.get("mod_role_name", "Moderator"))
        if mod_role:
            overwrites[mod_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

        channel = await guild.create_text_channel(
            f"ticket-{user.name.lower()}",
            category=category,
            overwrites=overwrites,
            topic=f"Support ticket for {user} (ID: {user.id})"
        )

        # Save
        guild_tickets[str(user.id)] = str(channel.id)
        tickets[str(guild.id)] = guild_tickets
        save_tickets(tickets)

        em = discord.Embed(
            title="🎫 Ticket Opened",
            description=(
                f"Hello {user.mention}! Support staff will be with you shortly.\n\n"
                "**Please describe your issue in as much detail as possible.**\n"
                "Use the buttons below to manage this ticket."
            ),
            color=0x5865f2,
            timestamp=datetime.utcnow()
        )
        em.set_footer(text=f"Ticket by {user}", icon_url=user.display_avatar.url)
        await channel.send(embed=em, view=TicketView())
        await interaction.followup.send(f"✅ Ticket created: {channel.mention}", ephemeral=True)

        # Log
        log_ch_id = config.get("ticket_log_channel_id")
        if log_ch_id:
            log_ch = guild.get_channel(log_ch_id)
            if log_ch:
                lem = discord.Embed(title="📋 Ticket Opened", color=0x57f287, timestamp=datetime.utcnow())
                lem.add_field(name="User", value=user.mention)
                lem.add_field(name="Channel", value=channel.mention)
                await log_ch.send(embed=lem)


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(OpenTicketView())
        bot.add_view(TicketView())

    @commands.command(name="ticketpanel")
    @commands.has_permissions(administrator=True)
    async def ticket_panel(self, ctx):
        """Post the ticket open panel in the current channel."""
        em = discord.Embed(
            title="🎫 Support Tickets",
            description=(
                "Need help? Have an issue to report?\n"
                "Click the button below to open a private support ticket.\n\n"
                "📌 One ticket per user at a time."
            ),
            color=0x5865f2
        )
        em.set_footer(text=ctx.guild.name)
        await ctx.send(embed=em, view=OpenTicketView())
        await ctx.message.delete()

    @commands.command(name="adduser")
    @commands.has_permissions(manage_channels=True)
    async def add_user(self, ctx, member: discord.Member):
        """Add a user to the current ticket channel."""
        await ctx.channel.set_permissions(member, read_messages=True, send_messages=True)
        await ctx.send(f"✅ Added {member.mention} to the ticket.")

    @commands.command(name="removeuser")
    @commands.has_permissions(manage_channels=True)
    async def remove_user(self, ctx, member: discord.Member):
        """Remove a user from the current ticket channel."""
        await ctx.channel.set_permissions(member, overwrite=None)
        await ctx.send(f"✅ Removed {member.mention} from the ticket.")


async def setup(bot):
    await bot.add_cog(Tickets(bot))
