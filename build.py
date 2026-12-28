"""나라마다 마지막 실측을 골라 template.html 에 넣고 dist/index.html 을 굽는다."""
import datetime as dt
import json
import os
import pathlib
import shutil
from html import escape

import measure

H = pathlib.Path(__file__).resolve().parent
PREFER = {"지도": ["mapsme", "nmap"], "번역": ["papago", "deepl"], "연락": ["whatsapp", "line", "wechat"]}  # AI 추천 수가 같거나 없을 때


def rejudge(row):
    """옛 기록은 서비스가 거절한 응답(403, 451)도 열림으로 적었다. 그런 줄만 다시 판정한다."""
    if not any(p.get("code") in measure.REFUSED for p in row["probes"]):
        return row
    probes = [{**p, "ok": measure.opened(p.get("code"))} for p in row["probes"]]
    return {**row, "probes": probes, "verdict": measure.judge(probes)}


def latest(history, country):
    """그 나라를 통신사 인터넷으로 잰 앱마다의 마지막 기록. 없으면 None. n = 앱마다 (안 열린 지점, 잰 지점), at = 그 가운데 가장 오래된 때."""
    rows, n, used, most = {}, {}, [], 0
    for rec in reversed(history):
        if rec.get("net") != "eyeball" or country not in rec["countries"]:
            continue
        got = [r for r in rec["rows"] if country in r["verdict"] and r["id"] not in rows]
        if got:
            used.append(rec["at"])
        for r in got:
            ps = [p for p in r["probes"] if p["country"] == country]
            rows[r["id"]] = r["verdict"][country]
            n[r["id"]] = [sum(not p["ok"] for p in ps), len(ps)]
        most += 1
        if most > 6:  # 옛 기록까지 끝없이 뒤지지 않는다
            break
    return {"at": min(used), "rows": rows, "n": n} if rows else None


def swaps(apps, v, prefer):
    """막힌 앱 → 같은 갈래에서 그 나라에 열려 있는 앱. 없으면 뺀다."""
    out = {}
    for a in apps:
        if v.get(a["id"]) == "blocked":
            to = next((i for i in prefer.get(a["group"], []) if v.get(i) == "open"), None)
            if to:
                out[a["id"]] = to
    return out


def settle(history, country, rec):
    """기준 지점까지 안 열려 「확인 못 함」이 된 앱은, 앞뒤 이틀 안에 다른 나라에서 열린 기록이 있으면 「막힘」으로 본다."""
    at = dt.datetime.fromisoformat(rec["at"])
    alive = {r["id"] for h in history if abs(dt.datetime.fromisoformat(h["at"]) - at) < dt.timedelta(days=2)
             for r in h["rows"] if any(v == "open" for c, v in r["verdict"].items() if c != country)}
    return {i: "blocked" if v == "unknown" and i in alive else v for i, v in rec["rows"].items()}


def dead_spot(known):
    """앱이 하나도 안 열렸으면 나라가 막은 것이 아니라 재는 지점이 고장 난 것으로 보고 「재는 중」에 둔다(푸에르토리코 12/25). 세상 어디에도 스무 개를 다 막는 나라는 없다."""
    return bool(known) and "open" not in known.values()


def thin(known, n):
    """두 번밖에 못 재 보고 「막힘」이면 단정하지 않고 「곳마다 다름」으로 적는다(안도라 12/25)."""
    return {i: "mixed" if v == "blocked" and n.get(i, [0, 9])[1] < 3 else v for i, v in known.items()}


def by_ai(genrank, apps, prefer):
    """대신할 앱 순서 — AI 가 많이 추천한 것부터. 내려받기 주소가 없는 앱은 뺀다."""
    a = {x["id"]: x for x in apps}
    out = {}
    for g in {**prefer, **genrank["groups"]}:
        m = genrank["groups"].get(g, {"mentions": {}})["mentions"]
        ids = [i for i in sorted(m, key=lambda i: -m[i]) if a.get(i, {}).get("group") == g] + prefer.get(g, [])
        out[g] = [i for i in dict.fromkeys(ids) if a[i].get("store")]
    return out


def sources(g):
    return (f'<div class="src"><p>AI 추천 출처 GenRank.com, 측정 주 {g["from"]}부터 {g["week"]}까지 네 번</p>' +
            "".join(f'<a href="{x["url"]}">{escape(x["question"])}</a>' for x in g["groups"].values()) + "</div>")


def merge(v, report):
    """막혔다는 공개 자료가 있는데 우리 측정에서 열렸으면 「말이 다름」, 못 쟀으면 자료를 따른다."""
    out = dict(v)
    for i in (report or {}).get("apps", []):
        out[i] = {"open": "mixed", "unknown": "blocked"}.get(v.get(i, "unknown"), v.get(i))
    return out


def status(p):
    """나라 이름 옆에 적을 말."""
    n = list(p["v"].values()).count("blocked")
    if n:
        return f'<small class="bad">{n}개 먹통</small>'
    if "mixed" in p["v"].values():
        return "<small>일부 주의</small>"
    return "<small>통화 주의</small>" if p.get("calls") else "<small>모두 열림</small>"


def css(spec):
    v = "".join(f"--{k}:{c};" for k, c in spec["color"].items())
    return ":root{" + v + f"--font:{spec['font']}" + "}"


WORD = {"open": "열림", "blocked": "안 열림", "mixed": "곳마다 다름", "unknown": "확인 못 함"}


def log(p, names, g):
    """나라 페이지 아래에 붙는 확인 기록. 첫 HTML 에 들어 있어 검색엔진이 읽는다."""
    order = ["blocked", "mixed", "unknown", "open"]
    li = "".join(f"<li><span>{escape(names[i])}</span>" + (f"<b>{WORD[v]}</b>" if v == "blocked" else f"<i>{WORD[v]}</i>") + "</li>"
                 for i, v in sorted(p["v"].items(), key=lambda x: order.index(x[1])))
    how = f'{p["at"]}에 {escape(p["name"])} 현지 인터넷에서 앱의 대표 주소를 눌러 본 결과예요. 앱 안의 모든 기능이 된다는 뜻은 아니에요.' if p["at"] else "우리가 직접 재지는 못했고, 공개 자료를 보고 적었어요."
    rep = f'<p>{escape(p["report"]["text"])} <a href="{p["report"]["url"]}">자료 보기</a></p>' if p.get("report") else ""
    return f'<section class="log"><h2>{escape(p["name"])}에서 확인한 앱</h2><p>{how}</p>{rep}<ul>{li}</ul>{sources(g)}</section>'


def main():
    read = lambda f: json.loads((H / f).read_text(encoding="utf-8"))
    cfg, g, rep = read("data/apps.json"), read("data/genrank.json"), read("data/reports.json")
    spec = read("spec.json")
    history = [json.loads(x) for x in (H / "data/history.jsonl").read_text(encoding="utf-8").splitlines() if x]
    history = [{**h, "rows": [rejudge(r) for r in h["rows"]]} for h in history]
    names = {a["id"]: a["name"] for a in cfg["apps"]}
    places, waiting = [], []
    for c in cfg["countries"]:
        code, r = c["code"], rep["countries"].get(c["code"])
        rec = latest(history, code)
        if not rec and not r:  # 잰 기록도 공개 자료도 없으면 적을 말이 없다(카보베르데 12/28)
            waiting.append({"code": code, "name": c["name"]})
            continue
        known = settle(history, code, rec) if rec else {}
        if rec and dead_spot(known):
            waiting.append({"code": code, "name": c["name"]})
            continue
        known = thin(known, rec["n"] if rec else {})
        v = merge({i: known.get(i, "unknown") for i in names if not rec or i in known}, r)  # 새로 넣어 아직 안 재 본 앱은 그 나라에서 빼 둔다
        p = {"code": code, "name": c["name"], "v": v, "at": "", "swap": swaps(cfg["apps"], v, by_ai(g, cfg["apps"], PREFER))}
        if rec:
            at = dt.datetime.fromisoformat(rec["at"])
            p.update(at=f"{at.month}월 {at.day}일 {at:%H:%M}", n={i: x for i, x in rec["n"].items() if x[0]})
        if r:
            p.update(report={"text": r["text"], "url": rep["base"] + r["page"]}, calls=bool(r.get("calls")))
        places.append(p)
    base = {"apps": [{k: a[k] for k in ("id", "name", "group", "store", "kr") if k in a} for a in cfg["apps"]],
            "waiting": waiting, "geo": read("data/latlng.json"), "roamSource": cfg["roamSource"], "genrank": {"from": g["from"], "week": g["week"], "groups": g["groups"]}}
    tpl = (H / "template.html").read_text(encoding="utf-8").replace("/*SPEC*/", css(spec)).replace("/*SCAN*/", (H / "scan.js").read_text(encoding="utf-8"))
    assert tpl.count("/*DATA*/null") == 1
    foot = (f'<section class="log"><p>날마다 현지 인터넷에서 앱 {len(names)}개의 대표 주소를 눌러 보고 적어요.</p>{sources(g)}</section>')

    site = os.environ.get("SITE", "")

    def page(path, code, up, title, desc, tail):
        rows = "".join(f'<li><a href="{up}{p["code"].lower()}/" data-code="{p["code"]}">{escape(p["name"])}{status(p)}</a></li>' for p in places)
        html = tpl
        if code != "all":
            html = html.replace("<h1>내가 쓰는 한국 앱, 거기서도 될까요?</h1>", f"<h1>{escape(title.split(' — ')[0])}</h1>")
        if site:
            html = html.replace("</title>", f'</title><link rel="canonical" href="{site}{"" if code == "all" else code.lower() + "/"}">', 1)
        for k, v in {"PLACES": rows, "LOG": tail, "TITLE": escape(title), "DESC": escape(desc), "CODE": code, "BASE": site or up}.items():
            html = html.replace(f"<!--{k}-->", v)
        data = json.dumps({**base, "places": places, "up": up, "start": code if code != "all" else ""}, ensure_ascii=False).replace("<", "\\u003c")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html.replace("/*DATA*/null", data), encoding="utf-8", newline="\n")

    dist = H / "dist"
    shutil.copytree(H / "data/flags", dist / "flags", dirs_exist_ok=True)
    shutil.copytree(H / "data/logos", dist / "logos", dirs_exist_ok=True)
    lack = [a["id"] for a in cfg["apps"] if not (dist / "logos" / f'{a["id"]}.webp').is_file()]
    assert not lack, f"로고가 없는 앱: {lack}"
    shutil.copy(H / "data/earth.webp", dist / "earth.webp")
    page(dist / "index.html", "all", "", "먹통주의보 — 내가 쓰는 한국 앱, 거기서도 될까요?",
         f"중국을 비롯한 {len(places)}개 나라에서 카카오톡과 유튜브가 열리는지 현지 인터넷으로 눌러 보고, 떠나기 전에 할 일을 하나씩 알려 줍니다.", foot)
    for p in places:
        dead = [names[i] for i, v in p["v"].items() if v == "blocked"]
        title = f"{p['name']}에서 안 열리는 앱 {len(dead)}개 — 먹통주의보" if dead else f"{p['name']}에서 카카오톡·유튜브 열리나요 — 먹통주의보"
        desc = f"{p['name']}에서 카카오톡, 유튜브 등 앱 {len(p['v'])}개가 열리는지 확인했습니다. " + (f"안 열린 앱: {', '.join(dead)}." if dead else "안 열린 앱을 못 찾았습니다.")
        page(dist / p["code"].lower() / "index.html", p["code"], "../", title, desc, log(p, names, g))
    (dist / "robots.txt").write_text("User-agent: *\nAllow: /\n" + (f"Sitemap: {site}sitemap.xml\n" if site else ""), encoding="utf-8")
    if site:  # 공개 주소가 정해진 뒤에만 나라 쪽 목록을 검색엔진에 건넨다
        urls = [site] + [f'{site}{p["code"].lower()}/' for p in places]
        (dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>", encoding="utf-8")
    print(dist, len(places), "나라, 재는 중", len(waiting))


if __name__ == "__main__":
    main()
