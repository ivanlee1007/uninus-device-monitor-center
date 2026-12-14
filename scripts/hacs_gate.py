#!/usr/bin/env python3
"""M7 gate: real install-chain against a real release on a clean instance.

Ported from the lineage repo (uninus-device-monitor, same author) M6 gate —
Apache-2.0 lineage, see docs/00-project-lineage.md. The lineage gate drove the
HACS chain on HA 2026.10; on HA 2026.12 the first-party ``marketplace``
integration replaces HACS (it even adopts legacy HACS config entries — see
``LEGACY_HACS_DOMAIN`` in core), so this gate drives the Marketplace channel
on the 2026.12 image (parity with the .223 target host).

Runs on Linux (CI ubuntu runner). Boots a pristine Home Assistant 2026.12,
seeds the marketplace config entry (what its system discovery flow creates),
adds this repository as a Marketplace custom repository, installs the
requested release version, verifies the on-disk bytes match both the git tag
archive and the release zip, creates the config entry, verifies the three
services and the served card bytes, then uninstalls: entry delete must leave
zero service residue and the Marketplace uninstall must remove the files.

Usage: python scripts/hacs_gate.py --config DIR --python PY --version v0.7.1
       [--release-zip PATH] [--repo SLUG] [--ha-version TAG]
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import pathlib
import subprocess
import time
import urllib.request
import uuid
import zipfile

DOMAIN = "uninus_device_monitor_center"
CARD_MEMBER = f"custom_components/{DOMAIN}/www/uninus-device-monitor-center-card.js"
CARD_FILENAME = "uninus-device-monitor-center-card.js"
SERVICES = (
    "set_display_order",
    "test_alert_rule",
    "export_audit",
)


def http_json(method: str, url: str, token: str | None = None, body: dict | None = None,
              form: bool = False):
    data = None
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        if form:
            from urllib.parse import urlencode
            data = urlencode(body).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:  # noqa: PERF203
        raw = err.read().decode()
        try:
            return err.code, json.loads(raw)
        except ValueError:
            return err.code, raw


def download(url: str, dest: pathlib.Path) -> pathlib.Path:
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"download {url}", flush=True)
    urllib.request.urlretrieve(url, dest)
    return dest


async def ws_call(url: str, token: str, msg: dict, timeout: float = 60.0):
    import aiohttp

    async with aiohttp.ClientSession() as session:
        # Repository listings can exceed aiohttp's 4 MiB default frame limit.
        async with session.ws_connect(url, max_msg_size=64 * 1024 * 1024) as ws:
            await ws.send_json({"type": "auth", "access_token": token})
            # The server prompts with auth_required on connect; skip prompts
            # until the auth verdict arrives.
            while True:
                reply = json.loads(await ws.receive_str())
                if reply.get("type") in ("auth_ok", "auth_invalid"):
                    break
            if reply.get("type") != "auth_ok":
                raise SystemExit(f"gate: ws auth failed: {reply}")
            await ws.send_json(msg)
            while True:
                raw = await asyncio.wait_for(ws.receive_str(), timeout)
                reply = json.loads(raw)
                if reply.get("id") == msg.get("id"):
                    return reply


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def err_text(reply: dict) -> str:
    error = reply.get("error") or {}
    return str(error.get("message") or error) if isinstance(error, dict) else str(error)


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--version", default="v0.7.1")
    parser.add_argument("--release-zip", default=None)
    parser.add_argument("--repo", default="ivanlee1007/uninus-device-monitor-center")
    parser.add_argument("--ha-version", default="2026.12")
    args = parser.parse_args()

    cfg = pathlib.Path(args.config)
    (cfg / "custom_components").mkdir(parents=True, exist_ok=True)
    (cfg / "www").mkdir(parents=True, exist_ok=True)
    (cfg / "configuration.yaml").write_text("default_config:\n", encoding="utf-8")

    scratch = cfg.parent / "_gate_cache"
    release_zip = pathlib.Path(args.release_zip) if args.release_zip else download(
        f"https://github.com/{args.repo}/releases/download/{args.version}/"
        f"uninus-device-monitor-center-{args.version[1:]}.zip",
        scratch / f"release-{args.version}.zip")

    # The Marketplace is config-entry-only (no YAML setup). Its system
    # discovery flow creates the entry with empty data at component setup —
    # seed the identical entry via HA's own storage file (the fixture
    # technique HA's test suite uses) so the component loads at first boot.
    seed = {
        "data": {
            "minor_version": 1,
            "entries": [{
                "entry_id": str(uuid.uuid4()),
                "version": 1,
                "minor_version": 1,
                "domain": "marketplace",
                "title": "Marketplace",
                "data": {},
                "options": {},
                "pref_disable_new_entities": False,
                "pref_disable_polling": False,
                "source": "system",
                "unique_id": None,
                "disabled_by": None,
            }],
        },
        "key": "core.config_entries",
        "minor_version": 1,
        "version": 1,
    }
    storage = cfg / ".storage"
    storage.mkdir(parents=True, exist_ok=True)
    (storage / "core.config_entries").write_text(
        json.dumps(seed), encoding="utf-8")

    container = "udmc-install-gate"
    subprocess.run(["docker", "rm", "-f", container], capture_output=True)
    subprocess.run([
        "docker", "run", "-d", "--name", container,
        "-p", "8123:8123", "-v", f"{cfg}:/config",
        f"homeassistant/home-assistant:{args.ha_version}",
    ], check=True)
    base = "http://127.0.0.1:8123"
    try:
        for _ in range(90):
            time.sleep(2)
            running = subprocess.run(
                ["docker", "inspect", "-f", "{{.State.Running}}", container],
                capture_output=True, text=True).stdout.strip()
            if running != "true":
                logs = subprocess.run(["docker", "logs", container],
                                      capture_output=True, text=True).stdout
                raise SystemExit(
                    f"gate: container exited early:\n{logs[-3000:]}"
                )
            try:
                status, _ = http_json("GET", base + "/api/")
                if status in (200, 401):
                    break
            except Exception:  # noqa: BLE001
                pass
        else:
            logs = subprocess.run(["docker", "logs", container],
                                  capture_output=True, text=True).stdout
            raise SystemExit(f"gate: HA did not come up:\n{logs[-3000:]}")

        status, body = http_json("POST", base + "/api/onboarding/users", body={
            "name": "Gate Owner", "username": "gateowner",
            "password": "Gate-pass-071!", "client_id": "http://127.0.0.1:8123/",
            "language": "en"})
        if status != 200:
            raise SystemExit(f"gate: onboarding failed {status} {body}")
        auth_code = body["auth_code"]
        status, body = http_json("POST", base + "/auth/token", body={
            "grant_type": "authorization_code", "client_id": "http://127.0.0.1:8123/",
            "code": auth_code}, form=True)
        if status != 200:
            raise SystemExit(f"gate: token exchange failed {status} {body}")
        token = body["access_token"]
        print("onboarding+token OK", flush=True)

        # The seeded Marketplace entry must load; its component setup
        # registers the websocket commands we drive below.
        marketplace_entry = []
        for _ in range(45):
            entries = http_json("GET", base + "/api/config/config_entries/entry",
                                token=token)[1]
            marketplace_entry = [e for e in entries if e.get("domain") == "marketplace"]
            if marketplace_entry and marketplace_entry[0].get("state") == "loaded":
                break
            await asyncio.sleep(2)
        if not (marketplace_entry and marketplace_entry[0].get("state") == "loaded"):
            raise SystemExit(
                f"gate: seeded marketplace entry never loaded: {marketplace_entry}")
        print("marketplace entry loaded", flush=True)

        ws_url = base.replace("http://", "ws://") + "/api/websocket"
        info = {}
        for _ in range(60):
            try:
                info = await ws_call(ws_url, token, {"id": 1, "type": "marketplace/info"})
                if "result" in info:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(2)
        else:
            raise SystemExit("gate: marketplace/info never answered")
        print("marketplace ws OK", flush=True)

        # First-run warning acceptance (the panel's accept button):
        # installing and updating are gated on it per user.
        if not (info.get("result") or {}).get("warning_accepted"):
            accept = await ws_call(
                ws_url, token, {"id": 2, "type": "marketplace/warning/accept"})
            if "error" in accept:
                raise SystemExit(f"gate: warning accept failed: {err_text(accept)}")
            info = await ws_call(ws_url, token, {"id": 3, "type": "marketplace/info"})
            if not (info.get("result") or {}).get("warning_accepted"):
                raise SystemExit("gate: warning acceptance did not stick")
        print("warning acceptance OK", flush=True)

        # Add this repository as a Marketplace custom repository.
        add_reply = {}
        for _ in range(30):
            add_reply = await ws_call(ws_url, token,
                                      {"id": 4, "type": "marketplace/repositories/add",
                                       "repository": args.repo,
                                       "category": "integration"})
            if "result" in add_reply or "error" in add_reply:
                break
            time.sleep(2)
        if "error" in add_reply and "already" not in err_text(add_reply):
            raise SystemExit(f"gate: repository add failed: {err_text(add_reply)}")
        print("repository add OK", flush=True)

        repo_id = None
        listing = []
        for _ in range(30):
            listing = await ws_call(ws_url, token,
                                    {"id": 5, "type": "marketplace/repositories/list"})
            for repo in listing.get("result", []):
                if repo.get("full_name") == args.repo:
                    repo_id = repo.get("id")
                    break
            if repo_id:
                break
            time.sleep(2)
        if not repo_id:
            raise SystemExit(f"gate: repository {args.repo} not registered: "
                             f"{json.dumps(listing)[:400]}")
        print(f"marketplace repository registered id={repo_id}", flush=True)

        # Install the release. The ack can be null even when the install
        # proceeds — the installed_version readback below is the receipt.
        reply = await ws_call(ws_url, token,
                              {"id": 6, "type": "marketplace/repository/install",
                               "repository": str(repo_id), "version": args.version},
                              timeout=300)
        if "error" in reply:
            raise SystemExit(f"gate: install failed: {err_text(reply)}")
        installed = None
        for _ in range(60):
            listing = await ws_call(ws_url, token,
                                    {"id": 7, "type": "marketplace/repositories/list"})
            for repo in listing.get("result", []):
                if repo.get("id") == repo_id:
                    installed = repo.get("installed_version")
                    break
            if installed == args.version:
                break
            time.sleep(2)
        if installed != args.version:
            raise SystemExit(
                f"gate: installed_version never reached {args.version}: {installed}")
        print(f"install OK (installed_version={installed})", flush=True)

        # Byte equality against two authoritative sources:
        #  * the git tag archive (in-tree bytes; Marketplace installs these)
        #  * the release asset zip (built from the same tree bytes)
        # Paths are anchored under the archive's top directory so committed
        # evidence snapshots can never be mistaken for the installed tree.
        import tarfile

        tag_url = f"https://github.com/{args.repo}/archive/refs/tags/{args.version}.tar.gz"
        tag_path = download(tag_url, scratch / f"tag-{args.version}.tar.gz")
        checked = 0
        with tarfile.open(tag_path) as tf:
            for member in tf.getmembers():
                parts = member.name.split("/", 1)
                if len(parts) != 2 or not member.isfile():
                    continue
                rel = parts[1]
                if not rel.startswith(f"custom_components/{DOMAIN}/"):
                    continue
                disk = cfg / rel
                if not disk.exists():
                    raise SystemExit(f"gate: missing on disk: {rel}")
                handle = tf.extractfile(member)
                if handle is None:
                    raise SystemExit(f"gate: unreadable tag member: {rel}")
                tag_bytes = handle.read()
                disk_bytes = disk.read_bytes()
                if sha16(disk_bytes) != sha16(tag_bytes):
                    off = next((i for i, (x, y) in enumerate(
                        zip(disk_bytes, tag_bytes, strict=False))
                                if x != y), min(len(disk_bytes), len(tag_bytes)))
                    raise SystemExit(
                        f"gate: tag-archive byte mismatch: {rel} "
                        f"disk={len(disk_bytes)}B tag={len(tag_bytes)}B firstdiff={off} "
                        f"disk[{off}:{off + 60}]={disk_bytes[off:off + 60]!r} "
                        f"tag[{off}:{off + 60}]={tag_bytes[off:off + 60]!r} "
                        f"checked_before={checked}"
                    )
                checked += 1
        print(f"disk bytes == tag archive bytes ({checked} files)", flush=True)

        with zipfile.ZipFile(release_zip) as zf:
            prefix = f"custom_components/{DOMAIN}/"
            checked = 0
            for member in zf.namelist():
                if not member.startswith(prefix) or member.endswith("/"):
                    continue
                disk = cfg / member
                if not disk.exists():
                    raise SystemExit(f"gate: missing on disk: {member}")
                # The published asset was zipped through a Windows build that
                # normalized text files to CRLF (tree card.js is already CRLF,
                # tree .py files are LF); compare with both sides normalized.
                disk_bytes = disk.read_bytes().replace(b"\r\n", b"\n")
                zip_bytes = zf.read(member).replace(b"\r\n", b"\n")
                if sha16(disk_bytes) != sha16(zip_bytes):
                    off = next((i for i, (x, y) in enumerate(
                        zip(disk_bytes, zip_bytes, strict=False))
                                if x != y), min(len(disk_bytes), len(zip_bytes)))
                    raise SystemExit(
                        f"gate: byte mismatch: {member} "
                        f"disk={len(disk_bytes)}B zip={len(zip_bytes)}B firstdiff={off} "
                        f"disk[{off}:{off + 60}]={disk_bytes[off:off + 60]!r} "
                        f"zip[{off}:{off + 60}]={zip_bytes[off:off + 60]!r}"
                    )
                checked += 1
        print(f"disk bytes == release zip bytes ({checked} files)", flush=True)

        # Real restart: HA discovers custom components at boot, so the
        # Marketplace-written integration needs a restart before its flow
        # exists.
        subprocess.run(["docker", "restart", container], check=True)
        for _ in range(90):
            time.sleep(2)
            try:
                status, _ = http_json("GET", base + "/api/")
                if status in (200, 401):
                    break
            except Exception:  # noqa: BLE001
                pass
        else:
            raise SystemExit("gate: HA did not come back after restart")
        print("restart after install OK", flush=True)

        # Config entry + services + served card.
        status, body = http_json("POST", base + "/api/config/config_entries/flow",
                                 token=token, body={"handler": DOMAIN})
        flow_id = body.get("flow_id")
        while flow_id and isinstance(body, dict) and body.get("type") not in ("create_entry", None):
            status, body = http_json("POST",
                                     base + f"/api/config/config_entries/flow/{flow_id}",
                                     token=token, body={"user_input": {}})
            flow_id = body.get("flow_id")
        if not (isinstance(body, dict) and body.get("result")):
            raise SystemExit(f"gate: config entry flow failed: {body}")
        # Entries finish setup tens of seconds after the core answers HTTP.
        our_entry = None
        for _ in range(30):
            entries = http_json("GET", base + "/api/config/config_entries/entry",
                                token=token)[1]
            ours = [e for e in entries if e.get("domain") == DOMAIN]
            if ours and ours[0].get("state") == "loaded":
                our_entry = ours[0]
                break
            await asyncio.sleep(2)
        if our_entry is None:
            raise SystemExit(f"gate: config entry never loaded: {ours}")
        status, services = http_json("GET", base + "/api/services", token=token)
        registered = {name for dom in services if dom.get("domain") == DOMAIN
                      for name in dom.get("services", [])}
        missing = set(SERVICES) - registered
        if missing:
            raise SystemExit(f"gate: missing services: {missing}")
        print(f"config entry loaded, {len(SERVICES)} services registered", flush=True)

        req = urllib.request.Request(
            base + f"/{DOMAIN}/{CARD_FILENAME}",
            headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            served = resp.read()
        with zipfile.ZipFile(release_zip) as zf:
            if sha16(served) != sha16(zf.read(CARD_MEMBER)):
                raise SystemExit("gate: served card bytes != release zip")
        print("served card bytes == release zip", flush=True)

        # Uninstall: entry delete -> zero service residue.
        status, body = http_json("DELETE",
                                 base + f"/api/config/config_entries/entry/{our_entry['entry_id']}",
                                 token=token)
        if status not in (200, 204):
            raise SystemExit(f"gate: entry delete failed {status}")
        await asyncio.sleep(5)
        services = http_json("GET", base + "/api/services", token=token)[1]
        residue = [name for dom in services if dom.get("domain") == DOMAIN
                   for name in dom.get("services", [])]
        if residue:
            raise SystemExit(f"gate: service residue after uninstall: {residue}")
        print("uninstall: zero service residue", flush=True)

        # Marketplace uninstall removes the files (entry already gone —
        # uninstall is gated on configuration).
        for msg_id, cmd in ((6, "marketplace/repository/uninstall"),
                            (7, "marketplace/repositories/remove")):
            payload = {"repository": str(repo_id)}
            reply = {}
            for _ in range(15):
                reply = await ws_call(ws_url, token,
                                      {"id": msg_id, "type": cmd, **payload},
                                      timeout=120)
                if "error" not in reply:
                    break
                # Some builds expect owner/name for remove — retry with it.
                if cmd == "marketplace/repositories/remove":
                    payload = {"repository": args.repo}
                    continue
                break
            if "error" in reply:
                raise SystemExit(f"gate: {cmd} failed: {err_text(reply)}")
        await asyncio.sleep(5)
        if (cfg / "custom_components" / DOMAIN).exists():
            raise SystemExit("gate: files survived Marketplace uninstall")
        print("marketplace uninstall: files removed", flush=True)
        print("INSTALL_CHAIN_GATE_PASS", flush=True)
        return 0
    finally:
        logs = subprocess.run(["docker", "logs", container],
                              capture_output=True, text=True).stdout or ""
        (cfg / "hass-gate.log").write_text(logs, encoding="utf-8")
        subprocess.run(["docker", "rm", "-f", container], capture_output=True)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))