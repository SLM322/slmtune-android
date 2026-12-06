"""Install a release APK and check TCP through Android's VPN from the shell UID."""

import argparse
import re
import socketserver
import subprocess
import threading
import time
import xml.etree.ElementTree as ET


PACKAGE = "com.slmtune.app"
PROBE_IP = "192.0.2.23"
BODY = b"slmtune-tun-ok"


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
        if target != bytes((192, 0, 2, 23, 0, 80)):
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


def adb(*args, check=True, timeout=30):
    return subprocess.run(
        ["adb", *args], check=check, timeout=timeout, capture_output=True, text=True
    ).stdout


def tap(label):
    for _ in range(10):
        adb("shell", "uiautomator", "dump", "/sdcard/slmtune-smoke.xml", check=False)
        raw = adb("shell", "cat", "/sdcard/slmtune-smoke.xml", check=False)
        if raw.startswith("<?xml"):
            for node in ET.fromstring(raw).iter("node"):
                if node.get("text") == label:
                    x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds")))
                    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
                    return
        time.sleep(1)
    raise RuntimeError(f"Button missing: {label}: {raw}")


def probe():
    command = f"printf 'GET / HTTP/1.1\r\nHost: {PROBE_IP}\r\nConnection: close\r\n\r\n' | toybox nc -w 3 {PROBE_IP} 80"
    return BODY.decode() in adb("shell", command, check=False, timeout=12)


def verify(apk, port):
    adb("install", "-g", apk, timeout=120)
    adb("shell", "appops", "set", PACKAGE, "ACTIVATE_VPN", "allow")
    adb(
        "shell", "am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity",
        "-a", "android.intent.action.SEND", "-t", "text/plain", "--es",
        "android.intent.extra.TEXT", f"socks://127.0.0.1:{port}#Smoke",
    )
    tap("Подключить")
    for _ in range(25):
        if probe():
            print("TCP request from another UID reached the SOCKS fixture via VPN.", flush=True)
            break
        time.sleep(2)
    else:
        raise RuntimeError("VPN probe never reached the SOCKS fixture")
    tap("Отключить")
    tap_check = adb("shell", "dumpsys", "connectivity")
    for _ in range(10):
        if not re.search(r"Transports: VPN[^\n]*OwnerUid:", tap_check) and not probe():
            print("VPN stopped; probe no longer reaches fixture.", flush=True)
            return
        time.sleep(2)
        tap_check = adb("shell", "dumpsys", "connectivity")
    raise RuntimeError("VPN is still active after disconnect")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk")
    args = parser.parse_args()
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), SocksFixture) as server:
        server.daemon_threads = True
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            adb("reverse", f"tcp:{port}", f"tcp:{port}")
            verify(args.apk, port)
        except Exception:
            print(adb("logcat", "-d", "-t", "650", "-s", "AndroidRuntime", "SLMtuneVpn", "Vpn"))
            raise
        finally:
            adb("reverse", "--remove", f"tcp:{port}", check=False)


if __name__ == "__main__":
    main()
