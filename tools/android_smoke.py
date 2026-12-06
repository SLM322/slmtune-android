"""Install a release APK and check TCP through Android's VPN from the shell UID."""

import argparse
import ipaddress
import json
import re
import select
import shlex
import socket
import socketserver
import subprocess
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile


PACKAGE = "com.slmtune.app"
PROBE_IP = "192.0.2.23"
HOST_IP = "10.0.2.2"
BODY = b"slmtune-tun-ok"
DNS_IP = "1.1.1.1"


class SocksFixture(socketserver.StreamRequestHandler):
    def handle(self):
        greeting = self.rfile.read(2)
        if len(greeting) != 2 or greeting[0] != 5:
            return
        self.rfile.read(greeting[1])
        self.wfile.write(b"\x05\x00")
        request = self.rfile.read(4)
        if request != b"\x05\x01\x00\x01":
            return
        target = self.rfile.read(6)
        if len(target) != 6:
            return
        ip = str(ipaddress.IPv4Address(target[:4]))
        port = int.from_bytes(target[4:], "big")
        if (ip, port) == (DNS_IP, 443):
            self.forward_dns()
            return
        if (ip, port) != (PROBE_IP, 80):
            self.wfile.write(b"\x05\x04\x00\x01" + bytes(6))
            return
        self.wfile.write(b"\x05\x00\x00\x01" + bytes(6))
        self.request.settimeout(8)
        while self.rfile.readline() not in (b"\r\n", b""):
            pass
        self.wfile.write(
            b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: "
            + str(len(BODY)).encode()
            + b"\r\n\r\n"
            + BODY
        )

    def forward_dns(self):
        with socket.create_connection((DNS_IP, 443), timeout=10) as upstream:
            self.wfile.write(b"\x05\x00\x00\x01" + bytes(6))
            self.server.dns_connections += 1
            while True:
                ready, _, _ = select.select([self.request, upstream], [], [], 10)
                if not ready:
                    return
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    destination = upstream if source is self.request else self.request
                    destination.sendall(data)


def adb(*args, check=True, timeout=30):
    return subprocess.run(
        ["adb", *args], check=check, timeout=timeout, capture_output=True, text=True
    ).stdout


def find_button(label):
    for _ in range(10):
        adb("shell", "uiautomator", "dump", "/sdcard/slmtune-smoke.xml", check=False)
        raw = adb("shell", "cat", "/sdcard/slmtune-smoke.xml", check=False)
        if raw.startswith("<?xml"):
            for node in ET.fromstring(raw).iter("node"):
                if node.get("text") == label:
                    x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds")))
                    return str((x1 + x2) // 2), str((y1 + y2) // 2)
        time.sleep(1)
    raise RuntimeError(f"Button missing: {label}: {raw}")


def tap(label):
    adb("shell", "input", "tap", *find_button(label))


def probe(port=None):
    address, target_port = (HOST_IP, port) if port else (PROBE_IP, 80)
    socks = bytes((5, 1, 0, 5, 1, 0, 1, 192, 0, 2, 23, 0, 80)) if port else b""
    http = f"GET / HTTP/1.1\r\nHost: {PROBE_IP}\r\nConnection: close\r\n\r\n".encode()
    result = subprocess.run(
        ["adb", "shell", "-T", "toybox", "nc", "-w", "3", "-W", "5", address, str(target_port)],
        input=socks + http, capture_output=True, timeout=12,
    )
    if port:
        print(f"Fixture control: exit={result.returncode} stdout={result.stdout!r} stderr={result.stderr!r}", flush=True)
    return BODY in result.stdout


def start_xhttp(apk, socks_port, directory):
    profile_id = str(uuid.uuid4())
    port = 17443
    with zipfile.ZipFile(apk) as archive:
        executable = archive.extract("lib/x86_64/libxray.so", directory)
    config = {
        "inbounds": [{
            "listen": "127.0.0.1",
            "port": port,
            "protocol": "vless",
            "settings": {"decryption": "none", "clients": [{"id": profile_id}]},
            "streamSettings": {
                "network": "xhttp",
                "xhttpSettings": {"path": "/slmtune-smoke", "mode": "stream-one"},
            },
        }],
        "outbounds": [{
            "protocol": "socks",
            "settings": {"servers": [{"address": HOST_IP, "port": socks_port}]},
        }],
    }
    config_path = f"{directory}/server.json"
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(config, file)
    adb("push", executable, "/data/local/tmp/slmtune-xray")
    adb("push", config_path, "/data/local/tmp/slmtune-xray-server.json")
    adb("shell", "chmod", "700", "/data/local/tmp/slmtune-xray")
    process = subprocess.Popen([
        "adb", "shell", "/data/local/tmp/slmtune-xray", "run", "-c",
        "/data/local/tmp/slmtune-xray-server.json",
    ])
    url = f"vless://{profile_id}@127.0.0.1:{port}?type=xhttp&mode=stream-one&path=%2Fslmtune-smoke#Smoke"
    return process, url


def verify(apk, server, profile):
    port = server.server_address[1]
    adb("install", "-g", apk, timeout=120)
    adb("shell", "svc", "wifi", "enable")
    for attempt in range(24):
        if probe(port):
            break
        if attempt == 5:
            print(adb("shell", "cmd", "wifi", "status", check=False))
            print(adb("shell", "cmd", "wifi", "connect-network", "AndroidWifi", "open", check=False))
        time.sleep(3)
    else:
        raise RuntimeError("Guest did not get a working network route after boot")
    adb("shell", "appops", "set", PACKAGE, "ACTIVATE_VPN", "allow")
    adb(
        "shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity",
        "-a", "android.intent.action.SEND", "-t", "text/plain", "--es",
        "android.intent.extra.TEXT", shlex.quote(profile),
    )
    find_button("Smoke")
    tap("Всё кроме РФ")
    tap("Весь трафик")
    tap("Подключить")
    find_button("Отключить")
    for _ in range(25):
        if probe():
            print("TCP request from another UID reached the SOCKS fixture via VPN.", flush=True)
            break
        time.sleep(2)
    else:
        raise RuntimeError("VPN probe never reached the SOCKS fixture")
    dns_result = adb("shell", "ping", "-c", "1", "-W", "2", "example.com", check=False, timeout=30)
    if "PING example.com (" not in dns_result or not server.dns_connections:
        raise RuntimeError(f"Android DNS through the VPN failed: {dns_result!r}; DoH connections: {server.dns_connections}")
    print("Android resolved example.com through the VPN DNS transport.", flush=True)
    tap("Отключить")
    find_button("Подключить")
    assert not probe(), "VPN traffic continues after disconnect"
    print("VPN stopped; probe no longer reaches fixture.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    parser.add_argument("--transport", choices=("socks", "xhttp"), default="socks")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory, socketserver.ThreadingTCPServer(("127.0.0.1", 0), SocksFixture) as server:
        server.daemon_threads = True
        server.dns_connections = 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        peer = None
        try:
            port = server.server_address[1]
            profile = f"socks://{HOST_IP}:{port}#Smoke"
            if args.transport == "xhttp":
                peer, profile = start_xhttp(args.apk, port, directory)
            verify(args.apk, server, profile)
        except Exception:
            adb("shell", "uiautomator", "dump", "/sdcard/slmtune-smoke.xml", check=False)
            print(adb("shell", "cat", "/sdcard/slmtune-smoke.xml", check=False))
            print(adb("shell", "ip", "addr"))
            print(adb("logcat", "-d", "-s", "AndroidRuntime", "SLMtuneVpn", "Vpn"))
            raise
        finally:
            if peer:
                peer.terminate()
                peer.wait(timeout=10)


if __name__ == "__main__":
    main()
