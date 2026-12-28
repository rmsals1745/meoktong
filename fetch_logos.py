"""앱스토어에 올라온 진짜 앱 로고를 data/logos/ 에 받는다. 로고가 바뀌었을 때만 다시 돌린다(pip install pillow)."""
import io
import json
import pathlib
import re
import urllib.request

from PIL import Image

H = pathlib.Path(__file__).resolve().parent
# 앱스토어 번호, 만든 회사 이름에 든 낱말(이름이 비슷한 딴 앱을 받지 않게)
APPS = {"kakaotalk": (362057947, "kakao"), "youtube": (544007664, "google"), "gmap": (585027354, "google"), "insta": (389801252, "instagram"),
        "gtrans": (414706506, "google"), "papago": (1147874819, "naver"), "kmap": (304608425, "kakao"), "chatgpt": (6448311069, "openai"),
        "nmap": (311867728, "naver"), "line": (443904275, "ly corporation"), "whatsapp": (310633997, "whatsapp"), "telegram": (686449807, "telegram"),
        "discord": (985746746, "discord"), "wechat": (414478124, "wechat"), "signal": (874139669, "signal"), "deepl": (1552407475, "deepl"),
        "mapsme": (510623322, "convexity"), "omaps": (1567437057, "organic maps"), "baidu": (452186370, "baidu"), "amap": (461703208, "autonavi"),
        "naver": (393499958, "naver"), "toss": (839333328, "viva republica"), "coupang": (454434967, "coupang"), "baemin": (378084485, "woowa")}

PLAY = {"kakaotalk": "com.kakao.talk", "naver": "com.nhn.android.search", "nmap": "com.nhn.android.nmap", "kmap": "net.daum.android.map", "papago": "com.naver.labs.translator", "toss": "viva.republica.toss",
        "coupang": "com.coupang.mobile", "baemin": "com.sampleapp", "youtube": "com.google.android.youtube", "gmap": "com.google.android.apps.maps", "insta": "com.instagram.android",
        "gtrans": "com.google.android.apps.translate", "chatgpt": "com.openai.chatgpt", "line": "jp.naver.line.android", "whatsapp": "com.whatsapp", "telegram": "org.telegram.messenger",
        "discord": "com.discord", "wechat": "com.tencent.mm", "signal": "org.thoughtcrime.securesms", "deepl": "com.deepl.mobiletranslator", "mapsme": "com.mapswithme.maps.pro",
        "omaps": "app.organicmaps", "baidu": "com.baidu.BaiduMap", "amap": "com.autonavi.minimap"}


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def main():
    ids = ",".join(str(i) for i, _ in APPS.values())
    found = {}
    for land in ("kr", "us", "cn"):  # 나라마다 없는 앱이 있어 차례로 찾는다
        for x in json.loads(get(f"https://itunes.apple.com/lookup?id={ids}&country={land}"))["results"]:
            found.setdefault(x["trackId"], x)
    out = H / "data/logos"
    out.mkdir(parents=True, exist_ok=True)
    bad = []
    for name, (num, maker) in APPS.items():
        x = found.get(num)
        who = f'{x["sellerName"]} {x["artistName"]}' if x else ""
        ok = maker in who.lower()
        print("맞음" if ok else "확인", name, "|", x["trackName"] if x else "없음", "|", who)
        if not ok:
            bad.append(name)
            continue
        im = Image.open(io.BytesIO(get(x["artworkUrl512"]))).convert("RGB").resize((180, 180), Image.LANCZOS)
        im.save(out / f"{name}.webp", quality=90)
        # 안드로이드 아이콘은 모양이 조금 달라 홈 화면 캡처에서 찾을 때 같이 견준다
        pkg = PLAY[name]
        page = urllib.request.urlopen(urllib.request.Request(f"https://play.google.com/store/apps/details?id={pkg}&hl=ko&gl=KR", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
        g = Image.open(io.BytesIO(get(re.sub(r"=.*$", "", re.search(r'<meta property="og:image" content="([^"]+)"', page)[1]) + "=s180"))).convert("RGBA")
        flat = Image.new("RGB", g.size, "white")
        flat.paste(g, (0, 0), g)
        flat.resize((96, 96), Image.LANCZOS).save(out / f"{name}-g.webp", quality=88)
    if bad:
        raise SystemExit("만든 회사가 다르거나 못 찾은 앱: " + ", ".join(bad))


if __name__ == "__main__":
    main()
