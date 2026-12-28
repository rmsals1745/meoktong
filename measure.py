"""나라별 현지 통신사 인터넷에서 앱 대표 주소가 열리는지 재서 쌓는다.

  python measure.py                 지금 한도만큼, 잰 적 없거나 가장 오래된 나라부터 잰다 (한 시간에 한 번 돌린다)
  python measure.py CN,RU --wait    이 나라들을 꼭 잰다. 한도가 모자라면 풀릴 때까지 기다린다
새로 넣은 앱이 있으면 그 앱만 안 재 본 나라부터 먼저 채운다.

측정망 = Globalping(https://globalping.io) 공개 API. 한도는 시간당 250번(지점 하나 = 한 번).
통신사·가정용 인터넷 지점을 먼저 쓴다. 회사 서버용 인터넷은 차단이 안 걸려 다 열린다고 나올 수 있다(12/23 러시아).
한 지점에서 안 열린 앱은 그 자리에서 지점 셋을 더 써서 다시 잰다. 막힘이 알려진 나라는 처음부터 셋으로 잰다.
주소에 닿아도 서비스가 그 나라를 거절하면(403, 451) 안 열린 것이다(홍콩의 챗GPT, 러시아의 DeepL 12/27).
잰 것은 대표 주소 접속뿐이다. 앱 안의 기능, 통화, 앱스토어 내려받기는 재지 않는다.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import pathlib
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
HISTORY = HERE / "data/history.jsonl"
API = "https://api.globalping.io/v1"
WATCH = {"CN", "HK", "RU", "IR", "PK", "TR", "AE", "OM", "QA", "EG", "MM", "NP", "IN", "BY", "UA", "KE"}
HOUR = 250
REFUSED = {403, 451}


def call(path, body=None):
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(API + path, data=data, headers={
        "Content-Type": "application/json", "User-Agent": "reachability-check"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def opened(code):
    return bool(code) and code not in REFUSED


def judge(probes):
    """지점 기록 → {나라: open|blocked|mixed|unknown}. 셋 이상 재서 셋 중 둘 넘게 안 열리면 막힘이다."""
    countries = {}
    for p in probes:
        countries.setdefault(p["country"], []).append(bool(p["ok"]))
    out = {}
    for c, oks in countries.items():
        alive_elsewhere = any(any(v) for k, v in countries.items() if k != c)
        fail = oks.count(False) / len(oks)
        if fail == 0:
            out[c] = "open"
        elif fail == 1 and not alive_elsewhere:
            out[c] = "unknown"
        elif fail == 1 or (len(oks) >= 3 and fail > .6):
            out[c] = "blocked"
        else:
            out[c] = "mixed"
    return out


def probe(host, want, eyes):
    """want = {나라: 지점 수}. 통신사 지점이 모자라면 아무 지점이나 쓴다."""
    loc = [{"country": c, "limit": n, **({"tags": ["eyeball-network"]} if eyes.get(c, 0) >= min(n, 2) else {})} for c, n in want.items()]
    mid = call("/measurements", {"type": "http", "target": host, "locations": loc,
                                 "measurementOptions": {"protocol": "HTTPS", "request": {"method": "HEAD", "path": "/"}}})["id"]
    for _ in range(25):
        time.sleep(1.5)
        d = call(f"/measurements/{mid}")
        if d["status"] != "in-progress":
            break
    out = []
    for r in d["results"]:
        code = r["result"].get("statusCode")
        out.append({"country": r["probe"]["country"], "city": r["probe"]["city"], "network": r["probe"]["network"],
                    "eye": "eyeball-network" in r["probe"].get("tags", []), "code": code, "ok": opened(code)})
    return mid, out


def measure(app, want, eyes):
    row = {"id": app["id"], "host": app["host"], "probes": [], "verdict": {}}
    try:
        row["measurement"], row["probes"] = probe(app["host"], want, eyes)
        again = {p["country"] for p in row["probes"] if not p["ok"] and want[p["country"]] == 1}
        if again:
            row["probes"] += probe(app["host"], {c: 3 for c in again}, eyes)[1]
        row["verdict"] = judge(row["probes"])
    except Exception as e:  # 한 앱이 실패해도 나머지는 잰다
        row["error"] = repr(e)[:200]
    return row


def quota():
    return call("/limits")["rateLimit"]["measurements"]["create"]


def last_seen():
    """나라 → 통신사 방식으로 마지막에 잰 시각"""
    out = {}
    if HISTORY.is_file():
        for x in HISTORY.read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            if r.get("net") == "eyeball" and not r.get("part"):
                for c in r["countries"]:
                    out[c] = r["at"]
    return out


def never(apps, order):
    """{앱: 한 번도 안 재 본 나라들} 을 앱 묶음과 나라로. 새로 넣은 앱을 먼저 채운다."""
    had = {}
    for x in HISTORY.read_text(encoding="utf-8").splitlines() if HISTORY.is_file() else []:
        r = json.loads(x)
        if r.get("net") == "eyeball":
            for row in r["rows"]:
                had.setdefault(row["id"], set()).update(row["verdict"])
    known = set.intersection(*(had.get(a["id"], set()) for a in apps if len(had.get(a["id"], ())) > len(order) / 2)) if had else set()
    new = [a for a in apps if any(c not in had.get(a["id"], ()) for c in order if c in known)]
    return new, [c for c in order if c in known and any(c not in had.get(a["id"], ()) for a in new)]


def pick(todo, have, apps, left):
    """이번 한 번에 잴 나라와 지점 수. 측정망은 한 요청에 지점 50개까지만 받는다(12/28 하루 여덟 번 400 으로 실패)."""
    batch, cost = {}, 0
    for c in todo:
        n = min(3 if c in WATCH else 1, have[c])
        if sum(batch.values()) + n > 50 or cost + n * apps > left - 30:  # 30 = 다시 재는 몫
            break
        batch[c] = n
        cost += n * apps
    return batch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("countries", nargs="?", default="")
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--new", action="store_true", help="새로 넣은 앱만")
    args = ap.parse_args()
    cfg = json.loads((HERE / "data/apps.json").read_text(encoding="utf-8"))
    apps, order = cfg["apps"], [c["code"] for c in cfg["countries"] if not c.get("reportOnly")]
    seen = last_seen()
    todo = [c for c in args.countries.split(",") if c] or sorted(order, key=lambda c: (seen.get(c, ""), order.index(c)))
    part = False
    if not args.countries or args.new:
        new, where = never(apps, order)
        where = [c for c in where if not args.countries or c in args.countries.split(",")]
        if new and where:
            apps, todo, part = new, where, True
        elif args.new:
            return 0
    eyes, have = {}, {}
    for p in call("/probes"):
        c = p["location"]["country"]
        have[c] = have.get(c, 0) + 1
        eyes[c] = eyes.get(c, 0) + ("eyeball-network" in p.get("tags", []))
    todo = [c for c in todo if have.get(c)]
    while todo:
        q = quota()
        batch = pick(todo, have, len(apps), q["remaining"])
        if not batch:
            if not args.wait:
                print("한도가 모자라 다음 시간에 잰다")
                return 0
            print(f"한도 {q['remaining']}, {q['reset']}초 뒤 풀림", flush=True)
            time.sleep(q["reset"] + 10)
            continue
        at = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
        with cf.ThreadPoolExecutor(5) as ex:
            rows = list(ex.map(lambda a: measure(a, batch, eyes), apps))
        failed = [r["id"] for r in rows if "error" in r]
        if len(failed) > 2:  # 반쪽 기록은 쌓지 않는다
            print("측정 실패", failed, next(r["error"] for r in rows if "error" in r))
            return 1
        with HISTORY.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"at": at, "net": "eyeball", "countries": list(batch), **({"part": True} if part else {}), "rows": rows}, ensure_ascii=False) + "\n")
        for c in batch:
            print(c, {r["id"]: r["verdict"].get(c) for r in rows if r["verdict"].get(c) != "open"}, flush=True)
        todo = [c for c in todo if c not in batch]
        if not args.wait:
            return 0
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
