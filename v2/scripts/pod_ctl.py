#!/usr/bin/env python3
"""Minimal RunPod REST v2 controller reading ~/.runpod/config.toml (never prints secrets)."""
import argparse
import json
import pathlib
import subprocess
import sys
import time
import tomllib

API = "https://api.runpod.io/v2"


def api_key():
    cfg = tomllib.loads((pathlib.Path.home() / ".runpod" / "config.toml").read_text())
    return cfg["apikey"]


def curl_json(method, path, payload_file=None):
    cmd = ["curl", "-sS", "-w", "\n%{http_code}", "-X", method, "-H", f"Authorization: Bearer {api_key()}"]
    if payload_file:
        cmd += ["-H", "Content-Type: application/json", "-d", f"@{payload_file}"]
    cmd.append(f"{API}{path}")
    p = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    body, _, code = p.stdout.rpartition("\n")
    if p.returncode != 0 or not code.startswith("2"):
        raise RuntimeError(f"RunPod API {method} {path} failed (HTTP {code}): {body.strip()} {p.stderr.strip()}")
    return json.loads(body) if body.strip() else {}


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create")
    c.add_argument("request_json", type=pathlib.Path)
    c.add_argument("out_json", type=pathlib.Path)

    w = sub.add_parser("wait")
    w.add_argument("pod_json", type=pathlib.Path)
    w.add_argument("--timeout", type=int, default=600)

    s = sub.add_parser("status")
    s.add_argument("pod_id")

    d = sub.add_parser("delete")
    d.add_argument("pod_id")

    args = p.parse_args()
    if args.cmd == "create":
        data = curl_json("POST", "/pods", args.request_json)
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(data, indent=2) + "\n")
        print(json.dumps({"id": data.get("id"), "status": data.get("status"), "cost": data.get("cost")}))
    elif args.cmd == "wait":
        pod_id = json.loads(args.pod_json.read_text())["id"]
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            data = curl_json("GET", f"/pods/{pod_id}")
            direct = (data.get("ssh") or {}).get("direct") or {}
            if data.get("status") == "RUNNING" and direct.get("host") and direct.get("port"):
                args.pod_json.write_text(json.dumps(data, indent=2) + "\n")
                print(json.dumps({"id": pod_id, "status": data["status"], "host": direct["host"], "port": direct["port"], "cost": data.get("cost")}))
                return
            time.sleep(5)
        sys.exit(f"Timed out waiting for pod {pod_id}")
    elif args.cmd == "status":
        data = curl_json("GET", f"/pods/{args.pod_id}")
        print(json.dumps({"id": args.pod_id, "status": data.get("status"), "cost": data.get("cost"), "ssh": data.get("ssh")}))
    elif args.cmd == "delete":
        curl_json("DELETE", f"/pods/{args.pod_id}")
        code = subprocess.check_output(
            ["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}", "-H", f"Authorization: Bearer {api_key()}", f"{API}/pods/{args.pod_id}"],
            text=True,
        ).strip()
        print(json.dumps({"id": args.pod_id, "deleted": True, "verify_http": code}))


if __name__ == "__main__":
    main()
