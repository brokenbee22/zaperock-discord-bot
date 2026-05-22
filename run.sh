#!/usr/bin/env bash
# Auto-restarts the bot on crash (useful for VPS)
echo "Starting GamerBot..."
while true; do
    python3 bot.py
    echo "Bot exited. Restarting in 5 seconds..."
    sleep 5
done
