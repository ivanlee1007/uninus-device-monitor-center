#!/usr/bin/env python3
"""M7 gate: release install-chain on a clean HA 2026.12 instance.

Ported from the lineage repo (uninus-device-monitor, same author) M6 gate —
Apache-2.0 lineage, see docs/00-project-lineage.md. Two adaptations:

1. The lineage gate drove the HACS chain on HA 2026.10. On HA 2026.12 the
   first-party ``marketplace`` integration replaces HACS (it adopts legacy
   HACS config entries), and its ``repositories/add`` requires a connected
   GitHub account — obtained only through the interactive OAuth device flow
   (a human types a code on github.com), which CI cannot complete headlessly
   (core comment: the anonymous rate limit is too small for background work).
   The Marketplace download path therefore stays verified on the real target
   host (.223) with every deploy.
2. This gate verifies what the Marketplace layer delivers, byte-for-byte:
   the release's tag archive installed into a pristine HA 2026.12 container,
   then the full lifecycle — config entry, the full service contract,
   served card bytes, entry delete with zero service residue.

Runs on Linux (CI ubuntu runner). Usage:
    python scripts/hacs_gate.py --config DIR --python PY --version v0.7.1
        [--release-zip PATH] [--repo SLUG] [--ha-version TAG]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
import zipfile

DOMAIN = "uninus_device_monitor_center"
CARD_MEMBER = f"custom_components/{DOMAIN}/www/uninus-device-monitor-center-card.js"
CARD_FILENAME = "uninus-device-monitor-center-card.js"
# The full domain service contract — keep in sync with const.ALL_SERVICES
# (hardcoded on purpose: the gate is an independent acceptance check).
# The residue assertion below enumerates the WHOLE domain dict, so removal
# needs no list here; this tuple only verifies registration after load.
SERVICES = (
    "set_display_order",
    "test_alert_rule",
    "export_audit",
    "add_device",
    "update_device",
    "remove_device",
    "save_severity_rules",
    "save_alert_rules",
    "save_groups",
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


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def first_diff(a: bytes, b: bytes) -> int:
    return next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y),
                min(len(a), len(b)))


def main() -> int:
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
    tag_url = f"https://github.com/{args.repo}/archive/refs/tags/{args.version}.tar.gz"
    tag_path = download(tag_url, scratch / f"tag-{args.version}.tar.gz")

    # Install the release's tag archive into the (mounted) config before the
    # first boot — HA discovers custom components at startup, exactly like
    # the Marketplace write-then-restart path, minus the download layer.
    prefix = f"custom_components/{DOMAIN}/"
    installed = 0
    with tarfile.open(tag_path) as tf:
        for member in tf.getmembers():
            parts = member.name.split("/", 1)
            if len(parts) != 2 or not member.isfile():
                continue
            rel = parts[1]
            if not rel.startswith(prefix):
                continue
            handle = tf.extractfile(member)
            if handle is None:
                raise SystemExit(f"gate: unreadable tag member: {rel}")
            dest = cfg / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(handle.read())
            installed += 1
    if not installed:
        raise SystemExit(f"gate: tag archive has no {prefix} files")
    print(f"tag archive installed ({installed} files)", flush=True)

    # Byte equality against both authoritative sources before boot:
    #  * the git tag archive (what the Marketplace fetches)
    #  * the release asset zip (built from the same tree bytes)
    checked = 0
    with zipfile.ZipFile(release_zip) as zf:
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
                off = first_diff(disk_bytes, zip_bytes)
                raise SystemExit(
                    f"gate: byte mismatch: {member} "
                    f"disk={len(disk_bytes)}B zip={len(zip_bytes)}B firstdiff={off} "
                    f"disk[{off}:{off + 60}]={disk_bytes[off:off + 60]!r} "
                    f"zip[{off}:{off + 60}]={zip_bytes[off:off + 60]!r}"
                )
            checked += 1
    print(f"disk bytes == release zip bytes ({checked} files)", flush=True)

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

        # Config entry + services + served card. On 2026.12 the flow
        # progression body is the form fields DIRECTLY (wrapping them in
        # {"user_input": …} is rejected: "not a valid option").
        status, body = http_json("POST", base + "/api/config/config_entries/flow",
                                 token=token, body={"handler": DOMAIN})
        flow_id = body.get("flow_id")
        while flow_id and isinstance(body, dict) and body.get("type") not in (
            "create_entry", None
        ):
            status, body = http_json(
                "POST",
                base + f"/api/config/config_entries/flow/{flow_id}",
                token=token,
                body={},
            )
            flow_id = body.get("flow_id")
        if not (isinstance(body, dict) and body.get("result")):
            raise SystemExit(f"gate: config entry flow failed: {body}")
        # Entries finish setup tens of seconds after the core answers HTTP.
        ours = []
        our_entry = None
        for _ in range(30):
            entries = http_json(
                "GET", base + "/api/config/config_entries/entry", token=token
            )[1]
            ours = [e for e in entries if e.get("domain") == DOMAIN]
            if ours and ours[0].get("state") == "loaded":
                our_entry = ours[0]
                break
            time.sleep(2)
        if our_entry is None:
            raise SystemExit(f"gate: config entry never loaded: {ours}")
        status, services = http_json("GET", base + "/api/services", token=token)
        registered = {
            name
            for dom in services
            if dom.get("domain") == DOMAIN
            for name in dom.get("services", [])
        }
        missing = set(SERVICES) - registered
        if missing:
            raise SystemExit(f"gate: missing services: {missing}")
        print(
            f"config entry loaded, {len(SERVICES)} services registered", flush=True
        )

        req = urllib.request.Request(
            base + f"/{DOMAIN}/{CARD_FILENAME}",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            # CRLF-normalized like the disk comparison: the tag archive
            # carries the LF blob, the Windows-built zip carries CRLF —
            # content equality is the assertion, line endings a platform
            # artifact.
            served = resp.read().replace(b"\r\n", b"\n")
        with zipfile.ZipFile(release_zip) as zf:
            if sha16(served) != sha16(
                zf.read(CARD_MEMBER).replace(b"\r\n", b"\n")
            ):
                raise SystemExit("gate: served card bytes != release zip")
        print("served card bytes == release zip", flush=True)

        # Uninstall: entry delete -> zero service residue (the integration's
        # async_unload_entry owns service-level cleanup).
        status, body = http_json(
            "DELETE",
            base + f"/api/config/config_entries/entry/{our_entry['entry_id']}",
            token=token,
        )
        if status not in (200, 204):
            raise SystemExit(f"gate: entry delete failed {status}")
        time.sleep(5)
        services = http_json("GET", base + "/api/services", token=token)[1]
        residue = [
            name
            for dom in services
            if dom.get("domain") == DOMAIN
            for name in dom.get("services", [])
        ]
        if residue:
            raise SystemExit(f"gate: service residue after uninstall: {residue}")
        print("uninstall: zero service residue", flush=True)
        print("INSTALL_CHAIN_GATE_PASS", flush=True)
        return 0
    finally:
        logs = (
            subprocess.run(
                ["docker", "logs", container], capture_output=True, text=True
            ).stdout
            or ""
        )
        (cfg / "hass-gate.log").write_text(logs, encoding="utf-8")
        subprocess.run(["docker", "rm", "-f", container], capture_output=True)


if __name__ == "__main__":
    raise SystemExit(main())