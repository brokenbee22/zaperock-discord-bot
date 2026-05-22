# zaperock gaming discord bot

this is a discord bot i made in python for gaming servers and community servers. it has a bunch of stuff in different cogs so the code is not all in one file. i made it mostly to practice python, discord.py, sqlite, APIs, and how bigger projects are organized.

the bot can do music, moderation, tickets, xp levels, reaction roles, some game stat/profile lookups, and random fun commands like polls, dice, memes, and 8ball. it is not perfect yet but most of the main features are there and working.

## what it has

- music commands like play, queue, skip, pause, resume, stop, shuffle, loop, and volume
- moderation commands like kick, ban, mute, warn, purge, slowmode, lock, and unlock
- ticket system with buttons so users can open private support channels
- xp system that gives users xp when they chat
- leaderboard and rank commands
- reaction roles from config
- steam profile lookup and tracker.gg profile links
- fun commands like memes, polls, trivia, dice, 8ball, rps, serverinfo, and userinfo
- help menu separated by categories

## why i made this

i wanted to make a discord bot that feels like something a real gaming server could use, not just a small command bot. i also wanted to get better at making a project with different files and cogs instead of putting everything in one script.

## tech used

- python
- discord.py
- sqlite
- yt-dlp
- ffmpeg
- aiohttp
- python-dotenv

## notes

music needs ffmpeg installed on the computer or server that is hosting the bot. users in the discord server do not need to install anything, only the machine running the bot needs it.

some game stats depend on outside websites or APIs, so that part may need API keys or more work later depending on what service is being used.

## status

the bot runs and the main commands work. i still want to clean up some parts, add better error messages, improve the music system, and maybe add slash commands later.