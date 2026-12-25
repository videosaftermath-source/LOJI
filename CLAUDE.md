# Discord API (LOJI's token)

The session's proxy adds LOJI's bot token to requests to discord.com. It can do everything LOJI can, so the owner set
two conditions, and without BOTH nothing in Discord is changed:

1. **Explain first.** Before any change (create, edit, move, delete, give/remove roles, send messages…), tell the user
   in plain Spanish what will change, why, how it looked before and how it would be undone, and wait for their yes.
   Reading needs no permission.
2. **Backup first.** Every change goes through `tools/discord_guard.py` and nothing else (no curl, no ad-hoc scripts):
   - `get <path>` to read; `plan <METHOD> <path> --body '{…}' --why "…"` to show the user what would happen;
   - `do <METHOD> <path> --body '{…}' --why "…" --ok "<the user's yes, quoted>"` once they approved;
   - `undo <backup id> --ok "…"` to put it back; `list` for the backups. Only the newest 200 backups are kept (here and
     on the server); older ones are deleted after each change (`prune` does it by hand).
   For changes to **channels or roles** (creating/editing/moving/deleting channels or permissions, creating/editing roles,
   giving/removing roles) it saves how things were and the undo steps on this machine and on the bot's server (HeavenCloud,
   `/backups/discord/`) BEFORE changing anything, and refuses if it can't. Everything else (messages, bans, kicks, timeouts,
   nicknames…) is not backed up — the owner's decision of 25/12/2026; explaining first still applies. Things that can't be fully undone (deleting channels, roles,
   messages, kicks) also need `--irreversible`, and the user must have been told so.

Never print, log or commit the token or anything from the server's `.env`.
