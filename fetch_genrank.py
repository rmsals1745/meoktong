"""GenRank.com API 에서 세 질문의 최근 네 주 답변을 읽어 data/genrank.json 을 만든다. 한 주에 한 번이면 된다.

  GENRANK_API_KEY=grk_... python fetch_genrank.py

열쇠는 환경 변수나 ~/.secrets/genrank.key 에서만 읽는다. 답변 원문은 저장하지 않고 센 숫자만 남긴다.
"""
import datetime as dt
import json
import os
import pathlib
import time
import urllib.parse
import urllib.request

H = pathlib.Path(__file__).resolve().parent
API = "https://www.genrank.com/api/v2"
WEEKS = 4
QUESTIONS = {"지도": "lifestyle-navigation-best-general-3", "번역": "lifestyle-translation-best-general", "연락": "social-messaging-best-general"}
# 같은 앱을 부르는 여러 이름. API 의 이름과 정확히 같은 것만 센다.
ALIAS = {"gmap": ["구글 지도", "구글맵", "Google Maps"], "mapsme": ["Maps.me", "맵스미"], "baidu": ["Baidu Maps", "바이두 지도", "바이두맵"],
         "omaps": ["Organic Maps"], "nmap": ["네이버 지도"], "kmap": ["카카오맵"], "amap": ["Amap", "Gaode Map", "고덕지도", "고덕 지도"],
         "gtrans": ["구글 번역", "Google 번역", "Google Translate"], "papago": ["파파고", "Papago"], "deepl": ["DeepL"],
         "kakaotalk": ["카카오톡", "KakaoTalk"], "line": ["라인", "LINE"], "whatsapp": ["WhatsApp", "WhatsApp Messenger", "왓츠앱"], "telegram": ["텔레그램", "Telegram"],
         "discord": ["디스코드", "Discord"], "wechat": ["위챗", "WeChat", "위챗 (WeChat)"], "signal": ["시그널", "Signal"], "insta": ["인스타그램", "Instagram", "Instagram DM"], "chatgpt": ["ChatGPT", "챗GPT"]}


def key():
    f = pathlib.Path.home() / ".secrets/genrank.key"
    k = os.environ.get("GENRANK_API_KEY") or (f.read_text(encoding="utf-8").strip() if f.is_file() else "")
    if not k:
        raise SystemExit("GENRANK_API_KEY 가 없다")
    return k


def get(path, **q):
    url = f"{API}{path}?" + urllib.parse.urlencode({"language": "ko", **q})
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key(), "User-Agent": "reachability-check"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def count(responses):
    """답변 묶음 → {앱: 추천한 답변 수}. 이름이 둘이어도 답변 하나는 한 번만 센다."""
    out = {}
    for r in responses:
        names = {e["name"] for e in r["entities"]}
        for app, alias in ALIAS.items():
            if names & set(alias):
                out[app] = out.get(app, 0) + 1
    return out


def main():
    last = next(r["week_start"] for r in get("/runs")["runs"] if r["status"] == "completed" and r["scope"] == "national")
    weeks = [(dt.date.fromisoformat(last) - dt.timedelta(weeks=i)).isoformat() for i in range(WEEKS)]
    groups = {}
    for name, slug in QUESTIONS.items():
        answers, text = [], ""
        for w in weeks:
            time.sleep(7)  # 1분에 10번까지
            d = get(f"/questions/{slug}/results", week=w)
            text = d["question"]["text"]
            answers += [r for r in d["responses"] if r["status"] == "ok"]
        c = count(answers)
        groups[name] = {"question": text, "url": f"https://www.genrank.com/ko-kr/q/{slug}", "answers": len(answers),
                        "mentions": dict(sorted(c.items(), key=lambda x: -x[1]))}
        print(name, text, len(answers), groups[name]["mentions"], flush=True)
    out = {"how": "api", "week": last, "from": weeks[-1], "groups": groups}
    (H / "data/genrank.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
