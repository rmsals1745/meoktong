// 측정 지점이 있는 나라를 전부 뽑아 data/apps.json 의 countries 를 만든다. 이름은 한국어 표준 이름표(Intl). 핵심 자료 칸이 부른다.
import fs from "node:fs";
const F = new URL("./apps.json", import.meta.url), cfg = JSON.parse(fs.readFileSync(F, "utf8"));
const probes = await (await fetch("https://api.globalping.io/v1/probes", { headers: { "User-Agent": "reachability-check" } })).json();
const ko = new Intl.DisplayNames(["ko"], { type: "region" });
const POP = ["CN", "JP", "VN", "TH", "PH", "TW", "HK", "US", "SG", "MY", "ID", "MO", "KH", "LA", "GU", "RU", "TR", "AE", "IN", "FR", "ES", "IT", "GB", "DE", "CH", "AU", "NZ", "CA", "EG", "PK", "IR", "QA", "OM", "MM", "NP", "UA", "BY"];
const NAME = { CN: "중국 본토", HK: "홍콩", MO: "마카오", TR: "튀르키예", MM: "미얀마", GU: "괌", GB: "영국", TM: "투르크메니스탄" };
const old = Object.fromEntries(cfg.countries.map((c) => [c.code, c]));
const REP = JSON.parse(fs.readFileSync(new URL("./reports.json", import.meta.url), "utf8")).countries;
const seen = new Set(probes.map((p) => p.location.country));
const codes = [...new Set([...cfg.countries.map((c) => c.code), ...seen, ...Object.keys(REP)])].filter((c) => c !== "KR");
const rank = (c) => (POP.indexOf(c) + 1 || 999);
cfg.countries = codes.map((code) => ({ code, name: NAME[code] || ko.of(code), ...(seen.has(code) ? {} : { reportOnly: true }) })).sort((a, b) => rank(a.code) - rank(b.code) || a.name.localeCompare(b.name, "ko"));
fs.writeFileSync(F, JSON.stringify(cfg, null, 1));
fs.mkdirSync(new URL("./flags/", import.meta.url), { recursive: true });
for (const c of codes) { const u = new URL(`./flags/${c.toLowerCase()}.svg`, import.meta.url); if (fs.existsSync(u)) continue; const r = await fetch(`https://cdn.jsdelivr.net/gh/HatScripts/circle-flags@2.7.0/flags/${c.toLowerCase()}.svg`); if (r.ok) fs.writeFileSync(u, await r.text()); else console.log("국기 없음", c); }
// 새 나라가 들어오면 지구 위 자리도 채운다. 빠지면 그 나라를 눌렀을 때 화면이 멈췄다(엘살바도르 2026-12-27)
const G = new URL("./latlng.json", import.meta.url), geo = JSON.parse(fs.readFileSync(G, "utf8")), lack = codes.filter((c) => !geo[c]);
if (lack.length) { for (const x of await (await fetch("https://cdn.jsdelivr.net/gh/mledoze/countries@v5.1.0/countries.json")).json()) if (lack.includes(x.cca2)) geo[x.cca2] = x.latlng; fs.writeFileSync(G, JSON.stringify(geo)); }
console.log(cfg.countries.length, cfg.countries.map((c) => c.name).join(" "));
