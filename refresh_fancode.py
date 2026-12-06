#!/usr/bin/env python3
"""Refresh the Nepal-vs-Uganda (and any helytv FanCode) line in playlist.m3u.

helytv encrypts stream URLs in api.helytv.com/data/streams.json with CryptoJS
AES (passphrase "alZhFnbE5b"). FanCode rotates the stream hash whenever the DAI
session resets (e.g. after an innings break), so the m3u8 URL goes stale. This
script pulls the current URL, swaps the geo-blocked India CDN (in-mc-vod) for the
Nepal CDN (np-mc-vod), forces the master index.m3u8 (ABR, avoids mid-match
stalls), and rewrites the matching line in playlist.m3u.

Usage:
    python3 refresh_fancode.py            # match_id cwc1 (Nepal vs Uganda)
    python3 refresh_fancode.py <match_id> # any helytv match
"""
import base64, json, re, sys, urllib.request
from hashlib import md5

PLAYLIST = __file__.rsplit("/", 1)[0] + "/playlist.m3u"
PASSPHRASE = b"alZhFnbE5b"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=20).read()


def evp(pw, salt, kl=32, il=16):
    d = b""; prev = b""
    while len(d) < kl + il:
        prev = md5(prev + pw + salt).digest(); d += prev
    return d[:kl], d[kl:kl + il]


def dec(b64):
    from Crypto.Cipher import AES
    raw = base64.b64decode(b64); salt = raw[8:16]
    k, iv = evp(PASSPHRASE, salt)
    pt = AES.new(k, AES.MODE_CBC, iv).decrypt(raw[16:])
    return pt[:-pt[-1]].decode("utf-8", "replace")


def main():
    mid = sys.argv[1] if len(sys.argv) > 1 else "cwc1"
    streams = json.loads(get("https://api.helytv.com/data/streams.json"))
    urls = []
    for s in streams:
        if s.get("Match_ID") == mid:
            u = s.get("url", "")
            u = dec(u[5:]) if u.startswith("aes::") else u
            urls.append((s.get("Server_Name"), s.get("type"), u))
    m3u8 = None
    for name, typ, u in urls:
        print(f"  [{name}] ({typ}) -> {u}")
        if ".m3u8" in u and m3u8 is None:
            m3u8 = u
    if not m3u8:
        print("No direct m3u8 found (only iframe sources). Open one in a browser.")
        return 1
    # prefer reachable Nepal CDN + master playlist
    m3u8 = m3u8.replace("in-mc-vod.fancode.com", "np-mc-vod.fancode.com")
    m3u8 = re.sub(r"/\d+p\.m3u8", "/index.m3u8", m3u8)
    print(f"\nChosen: {m3u8}")

    with open(PLAYLIST) as f:
        txt = f.read()
    new = re.sub(
        r"https://[a-z-]+\.fancode\.com/[^\s]*4251178[^\s]*\.m3u8",
        m3u8, txt)
    if new == txt:
        print("WARNING: no matching fancode line replaced — check playlist.")
        return 1
    with open(PLAYLIST, "w") as f:
        f.write(new)
    print("playlist.m3u updated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
