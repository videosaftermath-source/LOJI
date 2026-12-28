"""
The only way Claude touches the Discord API with LOJI's token (see CLAUDE.md, "Discord API").

    python tools/discord_guard.py get  /guilds/{id}/roles                  read anything, freely
    python tools/discord_guard.py plan PATCH /channels/{id} --body '{...}' --why "..."
                                                                            what would change and how it'd be undone; does nothing
    python tools/discord_guard.py do   PATCH /channels/{id} --body '{...}' --why "..." --ok "<the user's yes, quoted>"
    python tools/discord_guard.py undo <backup id> --ok "<the user's yes, quoted>"
    python tools/discord_guard.py list
    python tools/discord_guard.py prune [--keep N]          keep only the newest N backups (200 by default; done after every change)

Every change ("do", and "undo" too) first saves a backup of how things were and the steps to put them back, in two
places: this machine and the bot's server on HeavenCloud (/backups/discord/). If either copy can't be written, nothing
is changed. Changes that can't be fully undone (deleting a channel, a role or a message) also need --irreversible.

The token never passes through here: the session's proxy adds it to requests to discord.com.
"""

import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://discord.com/api/v10"
PANEL = "https://control.heavencloud.in/api/client/servers/" + os.environ.get("LOJI_PANEL_SERVER", "1b5279a3")
LOCAL = Path(os.environ.get("DISCORD_GUARD_DIR", Path.home() / ".discord-guard"))
CA = "/root/.ccr/ca-bundle.crt"
KEEP = int(os.environ.get("DISCORD_GUARD_KEEP", 200))  # backups kept (here and on the server); older ones are deleted
CTX = ssl.create_default_context(cafile=CA) if os.path.exists(CA) else ssl.create_default_context()


class Refused(Exception):
    pass


def Http(method: str, url: str, body=None, headers=None, raw: bytes | None = None):
    Data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    H = {"Accept": "application/json", "User-Agent": "DiscordBot (loji-guard, 1.0)", **(headers or {})}
    if Data is not None and raw is None:
        H["Content-Type"] = "application/json"
    Req = urllib.request.Request(url, data=Data, method=method, headers=H)
    for Try in range(4):
        try:
            with urllib.request.urlopen(Req, context=CTX, timeout=30) as R:
                Text = R.read().decode() or "null"
                return R.status, json.loads(Text) if Text.strip()[:1] in "[{n" else Text
        except urllib.error.HTTPError as e:
            Text = e.read().decode()
            if e.code == 429 and Try < 3:
                time.sleep(float(json.loads(Text or "{}").get("retry_after", 2)) + 0.5)
                continue
            return e.code, Text


def Discord(method: str, path: str, body=None, reason: str | None = None, files: list[str] | None = None):
    H = {"Authorization": "Bot dummy"}  # replaced by the proxy with the real token
    if reason:
        H["X-Audit-Log-Reason"] = urllib.parse.quote(("Claude: " + reason)[:400])
    if files:  # multipart: payload_json + files[n]
        Boundary = "----loji" + os.urandom(8).hex()
        Parts = [f"--{Boundary}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n".encode()
                 + json.dumps({**(body or {}), "attachments": [{"id": I, "filename": os.path.basename(F)} for I, F in enumerate(files)]}).encode() + b"\r\n"]
        for I, F in enumerate(files):
            Parts.append(f"--{Boundary}\r\nContent-Disposition: form-data; name=\"files[{I}]\"; filename=\"{os.path.basename(F)}\"\r\n"
                         f"Content-Type: application/octet-stream\r\n\r\n".encode() + Path(F).read_bytes() + b"\r\n")
        Raw = b"".join(Parts) + f"--{Boundary}--\r\n".encode()
        return Http(method, API + path, headers={**H, "Content-Type": f"multipart/form-data; boundary={Boundary}"}, raw=Raw)
    return Http(method, API + path, body, H)


def Get(path: str):
    Code, Data = Discord("GET", path)
    if Code != 200:
        raise Refused(f"GET {path} -> {Code}: {str(Data)[:300]}")
    return Data


# ---------------- backups ----------------


def Snapshot(method: str, path: str, body) -> dict:
    """How things are now, and the requests that put them back. Raises Refused if it can't be known."""
    M = method.upper()
    P = path.rstrip("/")
    Undo, Before, Irreversible = [], None, False

    if m := re.fullmatch(r"/webhooks/(\d+)/([\w-]+)", P.split("?")[0]):
        # Posting through a webhook (e.g. to sign as another name): undone by deleting that message.
        if M != "POST":
            raise Refused("Con un webhook solo sé publicar mensajes (POST).")
        Undo = [("DELETE", f"/webhooks/{m[1]}/{m[2]}/messages/{{created_id}}", None)]
    elif m := re.fullmatch(r"/channels/(\d+)/permissions/(\d+)", P):
        Ch = Get(f"/channels/{m[1]}")
        Old = next((O for O in Ch.get("permission_overwrites", []) if O["id"] == m[2]), None)
        Before = Old
        Undo = [("PUT", P, {"type": Old["type"], "allow": Old["allow"], "deny": Old["deny"]})] if Old else [("DELETE", P, None)]
    elif m := re.fullmatch(r"/channels/(\d+)/messages/(\d+)", P):
        Before = Get(P)
        if M == "PATCH":
            Undo = [("PATCH", P, {K: Before.get(K) for K in ("content", "embeds", "components", "flags") if K in (body or {}) or K == "flags"})]
        elif M == "DELETE":
            Irreversible = True
    elif m := re.fullmatch(r"/channels/(\d+)", P):
        Before = Get(P)
        if M == "PATCH":
            Undo = [("PATCH", P, {K: Before.get(K) for K in (body or {})})]
        elif M == "DELETE":
            Irreversible = True
            Before = {"channel": Before, "last_messages": Get(f"{P}/messages?limit=100") if Before.get("type") in (0, 5) else []}
            C = Before["channel"]
            Undo = [("POST", f"/guilds/{C['guild_id']}/channels", {K: C.get(K) for K in ("name", "type", "topic", "parent_id", "position", "nsfw",
                                                                                         "rate_limit_per_user", "bitrate", "user_limit", "permission_overwrites") if C.get(K) is not None})]
    elif m := re.fullmatch(r"/guilds/(\d+)/roles/(\d+)", P):
        Roles = Get(f"/guilds/{m[1]}/roles")
        Before = next((R for R in Roles if R["id"] == m[2]), None)
        if not Before:
            raise Refused("That role doesn't exist.")
        if M == "PATCH":
            Undo = [("PATCH", P, {K: Before.get(K) for K in (body or {})})]
        elif M == "DELETE":
            Irreversible = True
            Before = {"role": Before, "members_note": "members who had it are NOT restored automatically"}
            Undo = [("POST", f"/guilds/{m[1]}/roles", {K: Before["role"].get(K) for K in ("name", "permissions", "color", "hoist", "mentionable")})]
    elif m := re.fullmatch(r"/guilds/(\d+)/roles", P):
        Roles = Get(P)
        Before = [{"id": R["id"], "position": R["position"]} for R in Roles]
        if M == "PATCH":
            Undo = [("PATCH", P, Before)]
        elif M == "POST":
            Undo = [("DELETE", f"{P}/{{created_id}}", None)]
    elif m := re.fullmatch(r"/guilds/(\d+)/channels", P):
        Chs = Get(P)
        Before = [{"id": C["id"], "position": C["position"], "parent_id": C.get("parent_id")} for C in Chs]
        if M == "PATCH":
            Undo = [("PATCH", P, Before)]
        elif M == "POST":
            Undo = [("DELETE", "/channels/{created_id}", None)]
    elif m := re.fullmatch(r"/guilds/(\d+)/members/(\d+)/roles/(\d+)", P):
        Member = Get(f"/guilds/{m[1]}/members/{m[2]}")
        Had = m[3] in Member["roles"]
        Before = {"had_role": Had}
        Undo = [("PUT" if Had else "DELETE", P, None)]
    elif m := re.fullmatch(r"/guilds/(\d+)/members/(\d+)", P):
        Before = Get(P)
        if M == "PATCH":
            Undo = [("PATCH", P, {K: Before.get(K) for K in (body or {}) if K in ("nick", "roles", "mute", "deaf", "channel_id", "communication_disabled_until")})]
        elif M == "DELETE":
            Irreversible = True  # a kick: they have to join again
    elif m := re.fullmatch(r"/guilds/(\d+)", P):
        Before = Get(P)
        if M == "PATCH":
            Undo = [("PATCH", P, {K: Before.get(K) for K in (body or {})})]
    elif m := re.fullmatch(r"/channels/(\d+)/messages", P) and M == "POST":
        Before = None
        Undo = [("DELETE", f"{P}/{{created_id}}", None)]
    elif (m := re.fullmatch(r"/applications/(\d+)/emojis", P)) and M == "POST":
        Before = None
        Undo = [("DELETE", f"{P}/{{created_id}}", None)]
    elif m := re.fullmatch(r"/applications/(\d+)/emojis/(\d+)", P):
        Before = Get(P)
        if M == "DELETE":
            Irreversible = True  # the image would have to be uploaded again
    elif m := re.fullmatch(r"/guilds/(\d+)/bans/(\d+)", P):
        Before = {"banned": Discord("GET", P)[0] == 200}
        Undo = [("DELETE" if M == "PUT" else "PUT", P, None)] if M in ("PUT", "DELETE") else []
    else:
        raise Refused(f"No sé guardar cómo estaba {M} {P}: no lo hago. Añade el caso a Snapshot() primero.")
    if M == "DELETE" and not Undo and not Irreversible:
        Irreversible = True
    return {"before": Before, "undo": Undo, "irreversible": Irreversible}


def Store(record: dict):
    """Both copies or nothing."""
    LOCAL.mkdir(parents=True, exist_ok=True)
    Text = json.dumps(record, ensure_ascii=False, indent=2, default=str)
    (LOCAL / f"{record['id']}.json").write_text(Text)
    H = {"Authorization": "Bearer dummy"}  # replaced by the proxy with the panel key
    Http("POST", PANEL + "/files/create-folder", {"root": "/", "name": "backups"}, H)
    Http("POST", PANEL + "/files/create-folder", {"root": "/backups", "name": "discord"}, H)
    Code, Data = Http("POST", PANEL + f"/files/write?file=%2Fbackups%2Fdiscord%2F{record['id']}.json", headers={**H, "Content-Type": "text/plain"}, raw=Text.encode())
    if Code not in (200, 204):
        raise Refused(f"No pude guardar la copia en HeavenCloud ({Code}: {str(Data)[:200]}): no cambio nada.")


def Prune(keep: int = KEEP) -> int:
    """Only the newest `keep` backups stay, here and on the server (ids start with the date, so they sort by age)."""
    Removed = 0
    if LOCAL.exists():
        for F in sorted(LOCAL.glob("*.json"))[:-keep] if keep else []:
            F.unlink(missing_ok=True)
            Removed += 1
    H = {"Authorization": "Bearer dummy"}
    Code, Data = Http("GET", PANEL + "/files/list?directory=%2Fbackups%2Fdiscord", headers=H)
    if Code == 200 and isinstance(Data, dict):
        Names = sorted(F["attributes"]["name"] for F in Data.get("data", []) if F["attributes"]["name"].endswith(".json"))
        Old = Names[:-keep] if keep else []
        for I in range(0, len(Old), 50):
            Http("POST", PANEL + "/files/delete", {"root": "/backups/discord", "files": Old[I:I + 50]}, H)
        Removed += len(Old)
    return Removed


def Load(backup_id: str) -> dict:
    F = LOCAL / f"{backup_id}.json"
    if F.exists():
        return json.loads(F.read_text())
    Code, Data = Http("GET", PANEL + f"/files/contents?file=%2Fbackups%2Fdiscord%2F{backup_id}.json", headers={"Authorization": "Bearer dummy"})
    if Code != 200:
        raise Refused(f"No encuentro la copia {backup_id}.")
    return Data if isinstance(Data, dict) else json.loads(Data)


# ---------------- commands ----------------


def Describe(method, path, body, snap) -> str:
    Lines = [f"Cambio: {method.upper()} {path}", f"Datos: {json.dumps(body, ensure_ascii=False)[:600] if body is not None else '—'}",
             "Cómo está ahora: " + json.dumps(snap["before"], ensure_ascii=False, default=str)[:600],
             "Para deshacerlo: " + ("; ".join(f"{M} {P} {json.dumps(B, ensure_ascii=False)[:300] if B is not None else ''}" for M, P, B in snap["undo"]) or "—")]
    if snap["irreversible"]:
        Lines.append("⚠️ NO se puede deshacer del todo (se guarda una copia, pero lo recreado tendría IDs nuevos).")
    return "\n".join(Lines)


def NeedsBackup(path: str, body=None) -> bool:
    """The owner's rule: only changes to channels or roles are backed up (not messages, bans, timeouts, nicknames…)."""
    P = path.split("?")[0].rstrip("/")
    if "/roles" in P or (isinstance(body, dict) and "roles" in body):  # creating/editing roles, or giving/removing them
        return True
    if re.fullmatch(r"/guilds/\d+/channels", P) or re.fullmatch(r"/channels/\d+(/permissions/\d+)?", P):
        return True
    return False


def Do(method, path, body, why, ok, irreversible=False, kind="do", undo_of=None, files=None):
    if not why or not ok:
        raise Refused("Falta --why (qué y por qué) o --ok (el sí del usuario, citado). Sin las dos cosas no actúo.")
    Snap = Snapshot(method, path, body)
    if Snap["irreversible"] and not irreversible:
        raise Refused("Esto no se puede deshacer del todo: hace falta --irreversible, y que el usuario lo haya aprobado sabiéndolo.\n" + Describe(method, path, body, Snap))
    Record = {"id": time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid() % 1000:03d}", "kind": kind, "undo_of": undo_of, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "method": method.upper(), "path": path, "body": body, "files": [os.path.basename(F) for F in files or []], "why": why, "ok": ok, **Snap, "result": None}
    Backup = NeedsBackup(path, body) or kind == "undo"
    if Backup:
        Store(Record)  # before anything changes
    Code, Data = Discord(method.upper(), path, body, why, files=files)
    Record["result"] = {"status": Code, "data": Data}
    Created = Data.get("id") if isinstance(Data, dict) else None
    if Created:
        Record["undo"] = [(M, P.replace("{created_id}", str(Created)), B) for M, P, B in Record["undo"]]
    if Backup:
        Store(Record)
        try:
            Prune()
        except Exception as e:  # a failed clean-up never undoes a change that worked
            print(f"(no pude limpiar copias viejas: {e!r})", file=sys.stderr)
    print(json.dumps({"backup": Record["id"] if Backup else None, "status": Code, "undo": Record["undo"]}, ensure_ascii=False, default=str, indent=2))
    if Code >= 300:
        print(f"Discord respondió {Code}: {str(Data)[:500]}", file=sys.stderr)


def main():
    Ap = argparse.ArgumentParser()
    Sub = Ap.add_subparsers(dest="cmd", required=True)
    G = Sub.add_parser("get")
    G.add_argument("path")
    for Name in ("plan", "do"):
        S = Sub.add_parser(Name)
        S.add_argument("method")
        S.add_argument("path")
        S.add_argument("--body")
        S.add_argument("--why", default="")
        S.add_argument("--ok", default="")
        S.add_argument("--irreversible", action="store_true")
        S.add_argument("--file", action="append", help="attach a file (repeatable)")
    U = Sub.add_parser("undo")
    U.add_argument("backup")
    U.add_argument("--ok", default="")
    Sub.add_parser("list")
    Pr = Sub.add_parser("prune")
    Pr.add_argument("--keep", type=int, default=KEEP)
    A = Ap.parse_args()
    try:
        if A.cmd == "get":
            print(json.dumps(Get(A.path), ensure_ascii=False, indent=2))
        elif A.cmd == "plan":
            Body = json.loads(A.body) if A.body else None
            print(Describe(A.method, A.path, Body, Snapshot(A.method, A.path, Body)))
        elif A.cmd == "do":
            if A.method.upper() == "GET":
                raise Refused("Para leer usa get.")
            Do(A.method, A.path, json.loads(A.body) if A.body else None, A.why, A.ok, A.irreversible, files=A.file)
        elif A.cmd == "undo":
            R = Load(A.backup)
            if not R.get("undo"):
                raise Refused("Esa copia no tiene pasos para deshacer.")
            for M, P, B in R["undo"]:
                Do(M, P, B, f"deshacer {R['id']}: {R['why']}"[:300], A.ok, irreversible=True, kind="undo", undo_of=R["id"])
        elif A.cmd == "prune":
            print(f"Borradas {Prune(max(20, A.keep))} copias viejas.")
        elif A.cmd == "list":
            for F in sorted(LOCAL.glob("*.json")) if LOCAL.exists() else []:
                R = json.loads(F.read_text())
                print(f"{R['id']}  {R['kind']:4}  {R['method']:6} {R['path']}  ·  {R['why'][:80]}")
    except Refused as e:
        sys.exit(f"⛔ {e}")


if __name__ == "__main__":
    main()
