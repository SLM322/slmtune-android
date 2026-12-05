#!/usr/bin/env python3
"""
Downloads the extra cores for the "full" build and puts them where Android can run them:
app/src/full/jniLibs/<abi>/lib<name>.so (Android 10+ only executes files from the APK's native
library folder, never downloaded ones). Every file is checked against the SHA-256 its project publishes:
GitHub's asset digest (Xray, Hysteria, TrustTunnel) and Tor's sha256sums-signed-build.txt.

    py -3 tools/fetch_cores.py            # pinned releases
    py -3 tools/fetch_cores.py --check    # only print what would be fetched

Cores: Xray (XHTTP, VLESS Encryption), Hysteria 2 (official), Tor + lyrebird (obfs4, webtunnel, meek,
snowflake), TrustTunnel client (Linux arm64 static build; arm64 only, experimental).
"""
import hashlib, io, json, os, sys, tarfile, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JNI = os.path.join(ROOT, "app", "src", "full", "jniLibs")
ASSETS = os.path.join(ROOT, "app", "src", "full", "assets")
UA = {"User-Agent": "SLMtune-build"}

ABIS = {
    "arm64-v8a": ("Xray-android-arm64-v8a.zip", "hysteria-android-arm64", "aarch64", True),
    "armeabi-v7a": (None, "hysteria-android-armv7", "armv7", False),
    "x86_64": ("Xray-android-amd64.zip", "hysteria-android-amd64", "x86_64", False),
}

VERSIONS = {"xray": "v26.10.31", "hysteria": "app/v2.13.0", "tor": "16.0", "trusttunnel": "v1.1.11"}
TT_ASSET = "trusttunnel_client-v1.1.11-linux-aarch64.tar.gz"
SHA256 = {
    "Xray-android-amd64.zip": "077f2f768de2356cea4a32598d333837fe0fa33ab540c4d508d9f17e2eb9e5b4",
    "Xray-android-arm64-v8a.zip": "ee7878bb47ce28ff5b068e2d173ba1a9fab20ca1aec94191644919ec08ba5f1d",
    "hysteria-android-amd64": "093c3f7b2d8cb255bd62148e2662d9054e1bc6fb69ae57ece4665016dfcd1a03",
    "hysteria-android-arm64": "13d5b85cd45e11cf02847dc2b6229d6f9a20b3cb87a00b9356cf244e3bd8db84",
    "hysteria-android-armv7": "41a4c3f1f03fac5da47af33902f34dce66a3b491a59c0879a057b5899037e604",
    TT_ASSET: "880e9c8afd5cce7ff38c53978f0ea530ff95e679bcfef69c5127b26b3692d110",
    "tor-expert-bundle-android-aarch64-16.0.tar.gz": "bf8f4c63652fd7daa62288713c7fa512f244a5b972808f6251450e5fdfca9120",
    "tor-expert-bundle-android-armv7-16.0.tar.gz": "13befa352b64c32ba460b63066179bb1c9eaf6c3ea7057ae860dcdd22b8acf7b",
    "tor-expert-bundle-android-x86_64-16.0.tar.gz": "ab3152ba164bcd49e50175086c62e40ffa2bf9002a4f6473f77111bd88b0462b",
}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def github_asset(repo, version, name):
    return fetch_checked(f"https://github.com/{repo}/releases/download/{version}/{name}", SHA256[name])


def fetch_checked(url, sha):
    data = get(url)
    got = hashlib.sha256(data).hexdigest()
    if got != sha:
        sys.exit(f"SHA-256 mismatch for {url}: {got} != {sha}")
    return data


def put(abi, name, data):
    d = os.path.join(JNI, abi)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"lib{name}.so"), "wb") as f:
        f.write(data)
    print(f"  {abi}/lib{name}.so  {len(data) / 1048576:.1f} MB")


def main():
    check = "--check" in sys.argv
    print("versions:", VERSIONS)
    if check:
        return
    torv = VERSIONS["tor"]
    tor_base = f"https://archive.torproject.org/tor-package-archive/torbrowser/{torv}/"

    for abi, (xa, ha, ta, with_trusttunnel) in ABIS.items():
        print(abi)
        if xa:
            data = github_asset("XTLS/Xray-core", VERSIONS["xray"], xa)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                put(abi, "xray", z.read("xray"))
        put(abi, "hysteria", github_asset("HyNetworks/hysteria", VERSIONS["hysteria"], ha))
        name = f"tor-expert-bundle-android-{ta}-{torv}.tar.gz"
        tgz = fetch_checked(tor_base + name, SHA256[name])
        with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as t:
            put(abi, "tor", t.extractfile("tor/libTor.so").read())
            put(abi, "lyrebird", t.extractfile("tor/pluggable_transports/lyrebird").read())
            os.makedirs(os.path.join(ASSETS, "tor"), exist_ok=True)
            with open(os.path.join(ASSETS, "tor", "pt_config.json"), "wb") as f:
                f.write(t.extractfile("tor/pluggable_transports/pt_config.json").read())
        if with_trusttunnel:
            data = github_asset("TrustTunnel/TrustTunnelClient", VERSIONS["trusttunnel"], TT_ASSET)
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
                member = next(m for m in t.getmembers() if m.name.endswith("/trusttunnel_client"))
                put(abi, "trusttunnel", t.extractfile(member).read())

    os.makedirs(ASSETS, exist_ok=True)
    with open(os.path.join(ASSETS, "cores.json"), "w") as f:
        json.dump(VERSIONS, f)


if __name__ == "__main__":
    main()
