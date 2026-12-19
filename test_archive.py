"""Archive safety checks.

The date→ticker mapping is compared to todaysPuzzleIndex() in template.html
(via schedule_eval.js). A separate 1000-day simulation must match the schedule
captured before the replay hook existed — that hook is not allowed to change
which puzzle plays on any date.
"""
import base64, json, os, re, subprocess, sys
import html as html_lib
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

import build_archive as arch

D = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(D, "test", "schedule_golden.json")


def run_node(cmd, tz="UTC"):
    env = dict(os.environ)
    env["TZ"] = tz
    proc = subprocess.run(
        ["node", os.path.join(D, "schedule_eval.js"), *cmd],
        text=True, capture_output=True, cwd=D, env=env,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"node {' '.join(cmd)} failed")
    return proc.stdout


def test_answer_waits_seven_ny_days():
    # 16:26 UTC on Nov 19 is 11:26am in New York. Nov 12 is 7 days earlier and
    # may name the company. Nov 13 is only 6 days earlier and must not.
    now = datetime(2026, 11, 19, 16, 26, tzinfo=timezone.utc)
    assert arch.ny_date(now) == date(2026, 11, 19)
    assert arch.answer_public(date(2026, 11, 12), now)
    assert not arch.answer_public(date(2026, 11, 13), now)
    assert not arch.answer_public(date(2026, 11, 18), now)
    assert not arch.answer_public(date(2026, 11, 19), now)
    assert not arch.answer_public(date(2026, 11, 20), now)


def test_cutoff_waits_out_sunday():
    # Monday 05:30 UTC, the night after a Sunday: UTC−12 is still Sunday evening.
    # That Sunday boss must not be archived yet.
    monday = datetime(2026, 11, 2, 5, 30, tzinfo=timezone.utc)
    assert arch.cutoff_date(monday) == date(2026, 11, 1)
    sunday = date(2026, 11, 1)
    assert not sunday < arch.cutoff_date(monday)
    # Tuesday 05:30 UTC: Sunday has been over everywhere since Monday 12:00 UTC.
    tuesday = datetime(2026, 11, 3, 5, 30, tzinfo=timezone.utc)
    assert arch.cutoff_date(tuesday) == date(2026, 11, 2)
    assert sunday < arch.cutoff_date(tuesday)
    # The assertion itself has to fail closed.
    try:
        arch.assert_past([date(2026, 11, 4)], datetime(2026, 11, 4, 15, tzinfo=timezone.utc))
    except SystemExit:
        pass
    else:
        raise SystemExit("assert_past allowed today")


def test_accept_gate():
    out = run_node(["accept"])
    assert "accept ok" in out


def _same_except_new_bosses(new, old):
    """Sundays before Nov 22 2026 stay on the length-9 map. From that Sunday
    the boss ticker may differ from the older golden file. Daily puzzles stay
    put through Dec 20 2026. From Dec 21 the daily may change, and from Dec 27
    the Sunday boss may change. The day number and the boss flag never move."""
    if new["d"] < "2026-11-22":
        return new == old
    if new.get("day") != old.get("day") or new.get("boss") != old.get("boss") or new.get("d") != old.get("d"):
        return False
    if new["d"] < "2026-12-21" and not new.get("boss"):
        return new.get("t") == old.get("t") and new.get("i") == old.get("i")
    return True


def test_boss_cutover():
    # 200 days from EPOCH (2026-07-20) reaches into February 2027.
    rows = {r["d"]: r for r in json.loads(run_node(["simulate", "220"]))}
    golden = {r["d"]: r for r in json.load(open(GOLDEN, encoding="utf-8"))}
    d = date(2026, 8, 2)
    while d <= date(2026, 11, 15):
        key = d.isoformat()
        assert rows[key]["boss"] and rows[key]["t"] == golden[key]["t"], (key, rows[key]["t"], golden[key]["t"])
        assert rows[key]["b"] == golden[key]["b"], (key, rows[key]["b"], golden[key]["b"])
        d += timedelta(days=7)
    assert rows["2026-10-04"]["t"] == "GME"
    assert rows["2026-11-22"]["t"] == "ZM" and rows["2026-11-22"]["b"] == 9
    assert rows["2026-11-29"]["t"] == "BABA" and rows["2026-11-29"]["b"] == 10
    assert rows["2026-12-06"]["t"] == "AIG" and rows["2026-12-06"]["b"] == 11
    assert rows["2026-12-13"]["t"] == "GME" and rows["2026-12-13"]["b"] == 0
    assert rows["2026-12-20"]["t"] == "CSCO" and rows["2026-12-20"]["b"] == 1
    assert rows["2026-12-27"]["t"] == "PTON" and rows["2026-12-27"]["b"] == 12
    assert rows["2027-01-03"]["t"] == "BB" and rows["2027-01-03"]["b"] == 13
    assert rows["2027-01-10"]["t"] == "SNAP" and rows["2027-01-10"]["b"] == 14
    assert rows["2027-01-17"]["t"] == "TDOC" and rows["2027-01-17"]["b"] == 15
    assert rows["2027-01-24"]["t"] == "PLUG" and rows["2027-01-24"]["b"] == 16
    assert rows["2027-01-31"]["t"] == "GME" and rows["2027-01-31"]["b"] == 0
    print("boss cutover ok · through Dec 20 unchanged · Dec 27 PTON, then BB, SNAP, TDOC, PLUG")


def test_schedule_unchanged():
    got = json.loads(run_node(["simulate", "1000"]))
    golden = json.load(open(GOLDEN, encoding="utf-8"))
    if len(got) != len(golden):
        raise SystemExit(f"schedule length {len(got)} != golden {len(golden)}")
    for a, b in zip(got, golden):
        if not _same_except_new_bosses(a, b):
            raise SystemExit(f"schedule changed on {a['d']}: now {a} was {b}")
    assert len(got) == 1000
    # Frozen main, the schedule before batch 5. Dates through 2026-11-26 must not move.
    prefix_path = os.path.join(D, "test", "schedule_through_2026-11-26.json")
    prefix = json.load(open(prefix_path, encoding="utf-8"))
    assert prefix[-1]["d"] == "2026-11-26"
    for a, b in zip(got, prefix):
        if not _same_except_new_bosses(a, b):
            raise SystemExit(f"pre-batch5 date changed on {a['d']}: now {a} was {b}")
    # Dates through Dec 20, the day before batch 6, must match the schedule captured
    # before this batch. Dec 20 stays CSCO.
    before = {r["d"]: r for r in json.load(open(os.path.join(D, "test", "schedule_through_2026-12-20.json"), encoding="utf-8"))}
    for r in got:
        if r["d"] > "2026-12-20":
            break
        if r != before[r["d"]]:
            raise SystemExit(f"pre-batch6 date changed on {r['d']}: now {r} was {before[r['d']]}")
    assert got[[r["d"] for r in got].index("2026-12-21")]["t"] == "WFC"
    assert got[[r["d"] for r in got].index("2027-01-12")]["t"] == "XYZ"
    consts = json.loads(run_node(["consts"]))
    n = consts["puzzles"]
    # A lap is n calendar days containing every puzzle index once. The batch intros
    # are not laps; the longest aligned run is the rotation after the last batch.
    best = (0, None)
    for o in range(len(got)):
        laps = 0
        while o + (laps + 1) * n <= len(got):
            idxs = [r["i"] for r in got[o + laps * n:o + (laps + 1) * n]]
            if sorted(idxs) != list(range(n)):
                break
            laps += 1
        if laps > best[0]:
            best = (laps, o)
    laps, origin = best
    if laps < 3:
        raise SystemExit(f"expected full laps of {n}, longest run was {laps}")
    # No displayed ticker repeats inside 30 days from the batch-4 fix forward.
    # The one closer pair is UNH on 2026-09-19 and 2026-10-08 (19 days). It is
    # already in the frozen prefix above; the Sep 28 wrap is what batch 4 fixed
    # going forward, and this test is not allowed to move those two dates.
    last = {}
    min_forward = None
    for r in got:
        d = date.fromisoformat(r["d"])
        prev = last.get(r["t"])
        if prev is not None:
            gap = (d - prev).days
            if gap < 30 and not (r["t"] == "UNH" and prev == date(2026, 9, 19) and d == date(2026, 10, 8)):
                raise SystemExit(f"{r['t']} repeats within 30 days: {prev} then {r['d']} ({gap}d)")
            if d >= date(2026, 11, 4) and (min_forward is None or gap < min_forward[0]):
                min_forward = (gap, r["t"], prev.isoformat(), r["d"])
        last[r["t"]] = d
    if min_forward[0] < 30:
        raise SystemExit(f"forward repeat {min_forward}")
    print(f"schedule laps {laps} of {n} from {got[origin]['d']} · min repeat gap from 2026-11-04 {min_forward[0]}d ({min_forward[1]})")
    # Same calendar date, same puzzle, in the timezones where players actually are.
    for tz in ("America/New_York", "Pacific/Honolulu", "Etc/GMT+12"):
        other = json.loads(run_node(["simulate", "1000"], tz=tz))
        if other != got:
            raise SystemExit(f"schedule differs in {tz}")
    out = run_node(["match", "1000"])
    assert "match ok" in out


def test_pages_match_schedule():
    now = datetime.now(timezone.utc)
    cutoff = arch.cutoff_date(now)
    epoch = arch.epoch_from_template()
    dates = list(arch.daterange(epoch, cutoff))
    arch.assert_past(dates, now)
    rows = arch.query_schedule(dates)
    by_date = {r["d"]: r for r in rows}

    root = os.path.join(D, "archive")
    pages = sorted(
        name for name in os.listdir(root)
        if os.path.isdir(os.path.join(root, name)) and arch.DATE_RE.match(name)
    )
    assert pages == [d.isoformat() for d in dates], "archive folders are not exactly the past dates"
    arch.assert_past([date.fromisoformat(n) for n in pages], now)

    index = open(os.path.join(root, "index.html"), encoding="utf-8").read()
    sitemap_text = open(os.path.join(D, "sitemap.xml"), encoding="utf-8").read()
    html_escape = html_lib.escape
    assert "www.chartedgame.com" not in index
    assert 'href="/"' in index
    # Newest first: the first day link is the latest date.
    first_link = re.search(r'href="/archive/(\d{4}-\d{2}-\d{2})/"', index)
    assert first_link and first_link.group(1) == dates[-1].isoformat()

    for name in pages:
        html = open(os.path.join(root, name, "index.html"), encoding="utf-8").read()
        row = by_date[name]
        m = re.search(r'data-a="([^"]+)"', html)
        if m:
            decoded = json.loads(base64.b64decode(m.group(1)))
            assert decoded["t"] == row["t"], (name, decoded["t"], row["t"])
            assert decoded["n"] == row["name"]
        label = arch.pretty(date.fromisoformat(name))
        canon = f"https://chartedgame.com/archive/{name}/"
        assert f'rel="canonical" href="{canon}"' in html
        assert f'property="og:url" content="{canon}"' in html
        assert f'property="og:title"' in html
        assert f'property="og:description"' in html
        assert f'href="/?d={name}"' in html
        assert 'class="play"' in html
        assert html.find('class="play"') < html.find("</main>")
        assert "www.chartedgame.com" not in html
        assert ("Sunday Boss" in html) == bool(row["boss"])
        assert f'data-points="{len(row["closes"])}"' in html
        assert f'data-chart="{arch.chart_hash(row["closes"])}"' in html
        public = arch.answer_public(date.fromisoformat(name), now)
        link = re.search(rf'href="/archive/{name}/">(.*?)</a>', index)
        assert link, name
        if public:
            assert 'id="solved"' in html
            assert html.find('class="play"') < html.find('id="solved"')
            assert 'id="answer" hidden' not in html
            assert "data-a=" not in html
            assert "application/ld+json" not in html
            title = arch.day_title(row)
            assert f"<title>{html_escape(title)}</title>" in html
            assert html_escape(row["name"]) in html
            assert f'(${html_escape(row["t"])})' in html
            story = (row.get("story") or row.get("what") or "")
            assert story and html_escape(story) in html
            desc = arch.story_description(row)
            assert f'name="description" content="{html_escape(desc)}"' in html
            assert label in desc
            assert html_escape(row["name"]) in link.group(1)
            assert row["name"] not in sitemap_text
        else:
            assert m, name
            if arch.leaks_answer(html, m.group(1), row["t"], row["name"]):
                raise SystemExit(f"spoiler visible on {name}")
            # The same company can already be named on an older unlocked day (Sunday bosses repeat).
            # This day's own index entry, its page, and the sitemap must not name it.
            assert html_escape(row["name"]) not in link.group(1)
            assert f"<title>CHARTED {label}: guess the stock from its chart</title>" in html
            assert f'name="description" content="CHARTED {label}: guess the stock from its chart' in html
            assert 'id="answer" hidden' in html
            assert 'id="solved"' not in html
            assert "application/ld+json" not in html
            assert row["name"] not in sitemap_text


def test_sitemap_and_robots():
    now = datetime.now(timezone.utc)
    dates = list(arch.daterange(arch.epoch_from_template(), arch.cutoff_date(now)))
    path = os.path.join(D, "sitemap.xml")
    root = ET.parse(path).getroot()
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in root.findall("s:url/s:loc", ns)]
    expect = ["https://chartedgame.com/", "https://chartedgame.com/archive/"]
    expect += [f"https://chartedgame.com/archive/{d.isoformat()}/" for d in dates]
    assert locs == expect, (len(locs), len(expect))
    assert all(loc.startswith("https://chartedgame.com/") for loc in locs)
    assert not any("www." in loc for loc in locs)
    robots = open(os.path.join(D, "robots.txt"), encoding="utf-8").read()
    assert "Sitemap: https://chartedgame.com/sitemap.xml" in robots
    assert "www." not in robots


def test_home_links_archive():
    for name in ("template.html", "index.html"):
        text = open(os.path.join(D, name), encoding="utf-8").read()
        assert 'href="/archive/"' in text, name
        assert "function gameNow()" in text, name
        assert 'const VERSION = "2026-12-19a"' in text, name
        assert 'name="description" content="CHARTED is a free daily stock chart game.' in text, name
        assert 'application/ld+json' in text, name
        assert '"@type": "WebApplication"' in text, name
        assert '"price": "0"' in text, name
        assert '"operatingSystem": "Any"' in text, name
    assert open(os.path.join(D, "version.txt"), encoding="utf-8").read().strip() == "2026-12-19a"


def main():
    test_boss_cutover()
    test_answer_waits_seven_ny_days()
    test_cutoff_waits_out_sunday()
    test_accept_gate()
    test_schedule_unchanged()
    test_pages_match_schedule()
    test_sitemap_and_robots()
    test_home_links_archive()
    n = len([
        name for name in os.listdir(os.path.join(D, "archive"))
        if arch.DATE_RE.match(name)
    ])
    print(f"archive tests passed · {n} pages")


if __name__ == "__main__":
    main()
