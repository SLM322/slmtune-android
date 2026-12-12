"""Install a release APK and check TCP through Android's VPN from the shell UID."""

import argparse
import hashlib
import io
import ipaddress
import json
import os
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
import urllib.request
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


def probe(port=None, host=HOST_IP):
    address, target_port = (host, port) if port else (PROBE_IP, 80)
    socks = bytes((5, 1, 0, 5, 1, 0, 1, 192, 0, 2, 23, 0, 80)) if port else b""
    http = f"GET / HTTP/1.1\r\nHost: {PROBE_IP}\r\nConnection: close\r\n\r\n".encode()
    # Keep the sending side open while VLESS establishes its upstream stream.
    # EOF on adb stdin would make nc send a TCP FIN before a browser normally would.
    with subprocess.Popen(
        ["adb", "shell", "-T", "toybox", "nc", "-w", "3", "-W", "5", address, str(target_port)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as process:
        try:
            process.stdin.write(socks + http)
            process.stdin.flush()
            deadline = time.monotonic() + 10
            response = bytearray()
            while time.monotonic() < deadline:
                reads, _, _ = select.select([process.stdout], [], [], max(0, deadline - time.monotonic()))
                if not reads:
                    break
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    break
                response.extend(chunk)
                if BODY in response:
                    return True
            return False
        finally:
            if process.poll() is None:
                process.kill()


def start_vless(socks_port, directory, transport):
    profile_id = str(uuid.uuid4())
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    archive_url = "https://github.com/XTLS/Xray-core/releases/download/v26.10.31/Xray-linux-64.zip"
    with urllib.request.urlopen(archive_url, timeout=60) as download:
        data = download.read()
    expected = "e4bd9119f50ae7c41658b1abd0679ae06f98bd864a2907ff33f2f2cf7081b214"
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError("Unexpected checksum for the Xray test server")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        executable = archive.extract("xray", directory)
    os.chmod(executable, 0o700)
    stream = {"network": "raw"} if transport == "vless" else {
        "network": "xhttp",
        "xhttpSettings": {"path": "/slmtune-smoke", "mode": "stream-one", "xPaddingBytes": "100-1000"},
    }
    config = {
        "log": {"loglevel": "debug"},
        "inbounds": [{
            "listen": "127.0.0.1",
            "port": port,
            "protocol": "vless",
            "settings": {"decryption": "none", "clients": [{"id": profile_id}]},
            "streamSettings": stream,
        }],
        "outbounds": [{
            "protocol": "socks",
            "settings": {"servers": [{"address": "127.0.0.1", "port": socks_port}]},
        }],
    }
    config_path = f"{directory}/server.json"
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(config, file)
    process = subprocess.Popen([executable, "run", "-c", config_path])
    try:
        check_vless_peer(executable, port, profile_id, stream, directory)
    except Exception:
        process.terminate()
        process.wait(timeout=10)
        raise
    query = "type=tcp" if transport == "vless" else "type=xhttp&mode=stream-one&path=%2Fslmtune-smoke"
    url = f"vless://{profile_id}@{HOST_IP}:{port}?{query}#Smoke"
    return process, url


def check_vless_peer(executable, port, profile_id, stream, directory):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        control_port = listener.getsockname()[1]
    client_config = {
        "log": {"loglevel": "debug"},
        "inbounds": [{"listen": "127.0.0.1", "port": control_port, "protocol": "socks"}],
        "outbounds": [{
            "protocol": "vless",
            "settings": {"vnext": [{
                "address": "127.0.0.1", "port": port,
                "users": [{"id": profile_id, "encryption": "none"}],
            }]},
            "streamSettings": stream,
        }],
    }
    config_path = f"{directory}/control.json"
    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(client_config, file)
    client = subprocess.Popen([executable, "run", "-c", config_path])
    try:
        for _ in range(10):
            try:
                connection = socket.create_connection(("127.0.0.1", control_port), timeout=5)
                break
            except ConnectionRefusedError:
                time.sleep(0.5)
        else:
            raise RuntimeError("The VLESS control client did not start")
        with connection, connection.makefile("rb") as response:
            connection.sendall(bytes((5, 1, 0)))
            assert response.read(2) == b"\x05\x00"
            connection.sendall(bytes((5, 1, 0, 1, 192, 0, 2, 23, 0, 80)))
            assert response.read(10).startswith(b"\x05\x00")
            connection.sendall(f"GET / HTTP/1.1\r\nHost: {PROBE_IP}\r\nConnection: close\r\n\r\n".encode())
            while response.readline() not in (b"\r\n", b""):
                pass
            assert response.read(len(BODY)) == BODY, "The VLESS test peer failed the host control probe"
        print("VLESS peer passed the independent host control probe.", flush=True)
    finally:
        client.terminate()
        client.wait(timeout=10)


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
    for _ in range(10):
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


def diagnose_xray():
    print(adb("root", check=False))
    adb("wait-for-device")
    root = f"/data/user/0/{PACKAGE}/no_backup/cores"
    configs = adb("shell", "find", root, "-name", "config.json", check=False).splitlines()
    for path in configs:
        config = json.loads(adb("shell", "cat", path))
        inbound = config["inbounds"][0]
        outbound = config["outbounds"][0]
        print(f"Android Xray inbound port: {inbound['port']}; transport: {outbound['streamSettings']}", flush=True)
        print(f"Android Xray direct SOCKS probe: {probe(inbound['port'], '127.0.0.1')}", flush=True)
    print(adb("shell", "ss", "-ltn", check=False))
    connectivity = adb("shell", "dumpsys", "connectivity", check=False)
    print("\n".join(line for line in connectivity.splitlines() if "tun0" in line or PACKAGE in line))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    parser.add_argument("--transport", choices=("socks", "vless", "xhttp"), default="socks")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory, socketserver.ThreadingTCPServer(("127.0.0.1", 0), SocksFixture) as server:
        server.daemon_threads = True
        server.dns_connections = 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        peer = None
        try:
            port = server.server_address[1]
            profile = f"socks://{HOST_IP}:{port}#Smoke"
            if args.transport in ("vless", "xhttp"):
                peer, profile = start_vless(port, directory, args.transport)
            verify(args.apk, server, profile)
        except Exception:
            adb("shell", "uiautomator", "dump", "/sdcard/slmtune-smoke.xml", check=False)
            print(adb("shell", "cat", "/sdcard/slmtune-smoke.xml", check=False))
            print(adb("shell", "ip", "addr"))
            print(adb("logcat", "-d", "-s", "AndroidRuntime", "SLMtuneVpn", "Vpn"))
            if args.transport == "xhttp":
                diagnose_xray()
            raise
        finally:
            if peer:
                peer.terminate()
                peer.wait(timeout=10)


if __name__ == "__main__":
    main()
