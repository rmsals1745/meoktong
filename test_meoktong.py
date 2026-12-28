import json

import build
import measure


def P(**kw):
    return [{"country": c, "ok": o} for c, oks in kw.items() for o in oks]


def test_judge():
    assert measure.judge(P(CN=[0, 0], KR=[1])) == {"CN": "blocked", "KR": "open"}
    assert measure.judge(P(CN=[1, 0], KR=[1]))["CN"] == "mixed"
    # 어디서도 안 열리면 막힘이라고 하지 않는다
    assert set(measure.judge(P(CN=[0], KR=[0])).values()) == {"unknown"}
    assert measure.judge([]) == {}


def test_most_carriers_blocked_is_blocked():
    """통신사 셋 중 둘에서 안 열리면 막힘, 셋 중 하나면 곳마다 다름(12/23 러시아)."""
    assert measure.judge(P(RU=[0, 0, 1], KR=[1]))["RU"] == "blocked"
    assert measure.judge(P(RU=[0, 1, 1], KR=[1]))["RU"] == "mixed"
    assert measure.judge(P(RU=[0, 1], KR=[1]))["RU"] == "mixed"


def test_one_hour_can_measure_a_watched_country():
    apps = json.loads((measure.HERE / "data/apps.json").read_text(encoding="utf-8"))["apps"]
    assert 3 * len(apps) + 30 <= measure.HOUR


def test_swap_only_open_and_same_group():
    apps = [{"id": "a", "name": "A", "group": "g"}, {"id": "b", "name": "B", "group": "g"},
            {"id": "c", "name": "C", "group": "h"}]
    prefer = {"g": ["a", "b"], "h": ["c"]}
    assert build.swaps(apps, {"a": "blocked", "b": "open", "c": "blocked"}, prefer) == {"a": "b"}
    assert build.swaps(apps, {"a": "blocked", "b": "mixed", "c": "open"}, prefer) == {}


def test_latest_uses_only_carrier_records():
    row = lambda v, ok: [{"id": "a", "verdict": {"CN": v}, "probes": [{"country": "CN", "city": "X", "ok": ok}]}]
    old = {"at": "1", "net": "eyeball", "countries": ["CN"], "rows": row("blocked", False)}
    server = {"at": "2", "group": "cn", "rows": row("open", True)}
    got = build.latest([old, server], "CN")
    assert got["rows"]["a"] == "blocked" and got["n"]["a"] == [1, 1]
    assert build.latest([old], "JP") is None


def test_report_fills_what_we_cannot_see():
    r = {"apps": ["discord", "signal", "line"]}
    got = build.merge({"discord": "open", "signal": "unknown", "line": "blocked", "x": "open"}, r)
    assert got == {"discord": "mixed", "signal": "blocked", "line": "blocked", "x": "open"}


def test_settle_uses_other_countries_as_reference():
    """한국 기준 지점까지 안 열린 날에도, 같은 날 홍콩에서 열렸으면 중국 막힘이다(12/23 카카오톡)."""
    cn = {"at": "2026-12-23T22:49:26+09:00", "rows": {"k": "unknown", "z": "unknown"}}
    hist = [{"at": "2026-12-23T21:49:15+09:00", "rows": [{"id": "k", "verdict": {"HK": "open"}}, {"id": "z", "verdict": {"HK": "unknown"}}]}]
    assert build.settle(hist, "CN", cn) == {"k": "blocked", "z": "unknown"}
    hist[0]["at"] = "2026-12-01T00:00:00+09:00"
    assert build.settle(hist, "CN", cn)["k"] == "unknown"


def test_country_with_nothing_open_is_a_broken_spot():
    assert build.dead_spot({"a": "blocked", "b": "unknown"})
    assert not build.dead_spot({"a": "blocked", "b": "open"}) and not build.dead_spot({})


def test_two_tries_are_not_enough_to_call_it_blocked():
    assert build.thin({"a": "blocked", "b": "blocked", "c": "open"}, {"a": [2, 2], "b": [3, 3]}) == {"a": "mixed", "b": "blocked", "c": "open"}


def test_genrank_counts_each_answer_once():
    import fetch_genrank as f
    r = [{"entities": [{"name": "Amap"}, {"name": "Gaode Map"}, {"name": "모르는 앱"}]}, {"entities": [{"name": "Amap"}]}]
    assert f.count(r) == {"amap": 2}


def test_page_script_parses(tmp_path):
    """화면 글자에 섞인 오타로 앱이 통째로 멈추지 않게."""
    import re
    import subprocess
    build.main()
    js = re.search(r"<script>\n(.*?)</script>", (build.H / "dist/index.html").read_text(encoding="utf-8"), re.S)[1]
    (tmp_path / "a.js").write_text(js, encoding="utf-8")
    assert subprocess.run(["node", "--check", str(tmp_path / "a.js")]).returncode == 0


def test_every_country_has_a_place_and_a_flag():
    """자리가 없는 나라를 누르면 화면이 멈췄다(엘살바도르 2026-12-27)."""
    geo = json.loads((build.H / "data/latlng.json").read_text(encoding="utf-8"))
    codes = [c["code"] for c in json.loads((build.H / "data/apps.json").read_text(encoding="utf-8"))["countries"]]
    assert [c for c in codes if c not in geo or not (build.H / f"data/flags/{c.lower()}.svg").is_file()] == []


def test_refused_by_the_service_is_not_open():
    """홍콩에서 챗GPT 는 주소에 닿지만 403 으로 거절한다. 열림이라고 적던 것(12/27)."""
    assert not measure.opened(403) and not measure.opened(451) and not measure.opened(None)
    assert measure.opened(200) and measure.opened(405)
    row = {"id": "chatgpt", "verdict": {"HK": "open", "US": "open"}, "probes": [{"country": "HK", "city": "x", "code": 403, "ok": True}] * 3 + [{"country": "US", "city": "y", "code": 200, "ok": True}]}
    assert build.rejudge(row)["verdict"] == {"HK": "blocked", "US": "open"}


def test_new_app_record_does_not_hide_the_old_ones():
    row = lambda i, v: {"id": i, "verdict": {"CN": v}, "probes": [{"country": "CN", "city": "X", "ok": v == "open"}]}
    full = {"at": "1", "net": "eyeball", "countries": ["CN"], "rows": [row("a", "blocked")]}
    part = {"at": "2", "net": "eyeball", "part": True, "countries": ["CN"], "rows": [row("new", "open")]}
    got = build.latest([full, part], "CN")
    assert got["rows"] == {"a": "blocked", "new": "open"} and got["at"] == "1"


def test_one_request_stays_within_the_network_limit():
    """앱이 넷뿐이면 한 번에 60곳을 부탁해 400 으로 여덟 번 실패했다(12/28)."""
    todo = ["CN", "RU"] + [f"X{i}" for i in range(90)]
    got = measure.pick(todo, {c: 5 for c in todo}, 4, 250)
    assert got["CN"] == 3 and 45 <= sum(got.values()) <= 50
    assert measure.pick(todo, {c: 5 for c in todo}, 24, 40) == {}


def test_search_engines_get_a_page_list_once_the_address_is_set(monkeypatch):
    monkeypatch.setenv("SITE", "https://example.com/")
    build.main()
    site = (build.H / "dist/sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://example.com/cn/</loc>" in site
    assert "<h1>중국" in (build.H / "dist/cn/index.html").read_text(encoding="utf-8")
    (build.H / "dist/sitemap.xml").unlink()
    monkeypatch.delenv("SITE")
    build.main()


def test_city_names_point_to_countries_we_know():
    import re
    codes = {c["code"] for c in json.loads((build.H / "data/apps.json").read_text(encoding="utf-8"))["countries"]}
    table = re.search(r"const CITY=\{(.*?)\};", (build.H / "template.html").read_text(encoding="utf-8"))[1]
    assert set(re.findall(r"([A-Z]{2}):'", table)) <= codes


def test_every_listed_country_has_a_source():
    """지점이 잠깐 꺼진 나라를 근거 없이 「공개 자료를 보고 적었어요」로 보여 주던 것(카보베르데 12/28)."""
    build.main()
    t = (build.H / "dist/index.html").read_text(encoding="utf-8")
    d = json.JSONDecoder().raw_decode(t[t.index('{"apps"'):])[0]
    assert [p["name"] for p in d["places"] if not p["at"] and not p.get("report")] == []
