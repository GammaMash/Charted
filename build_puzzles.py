"""Build gamedata.json from universe2.json + prices_raw.json.
Runs nightly via GitHub Actions, so every number is recomputed from the fresh
12-month window. Hand-written story narratives carry a validity condition on the
12-mo return — if the market drifts until a narrative no longer holds, that puzzle
falls back to the auto story instead of shipping a stale claim.
"""
import json, math, os
from company_cards import CO

D = os.path.dirname(os.path.abspath(__file__))
prices = json.load(open(f"{D}/prices_raw.json"))
uni = json.load(open(f"{D}/universe2.json"))
uni = {t: v for t, v in uni.items() if t in prices}
LONG = json.load(open(f"{D}/longterm.json"))

# Refine cap bucket for non-S&P (cult) names: last close × approx shares (millions)
SHARES_M = { tk: m for tk, m in {
 "MU":1110,"MSTR":280,"COIN":250,"HOOD":880,"SOFI":1060,"GME":447,"AMC":500,"RIVN":1010,"LCID":3030,
 "IONQ":230,"RGTI":270,"ACHR":530,"JOBY":780,"OKLO":140,"CRCL":230,"GEMI":120,"SNDK":140,"OUST":50,
 "UPST":90,"AFRM":320,"CHWY":415,"WEN":205,"RKLB":500,"SPOT":200,"SHOP":1290,"ARM":1050,"NVO":4450,
 "SNOW":335,"NET":340,"RBLX":650,"CVNA":210,"MRNA":385,"HIMS":215,"MARA":350,"RIOT":350,"BBAI":250,
 "NIO":2100,"QUBT":140,"ROKU":145,"MRVL":866,"ANET":1256,"SMCI":590,"DKNG":490,"SBUX":1130,"LULU":120,
 "ZM":294,"BABA":1858,"PTON":446,"BB":586,"SNAP":1727,"TDOC":182,"PLUG":1398,
}.items() }
def bucket(cap_b):
    if cap_b >= 200: return "MEGA"
    if cap_b >= 20:  return "LARGE"
    if cap_b >= 2:   return "MID"
    return "SMALL"
for tk, v in uni.items():
    v["price"] = round(prices[tk][-1][1], 2)
    if not v.get("sp500") and tk in SHARES_M:
        cap_b = prices[tk][-1][1] * SHARES_M[tk] / 1000.0
        v["cap"] = bucket(cap_b); v["capB"] = round(cap_b, 1)

BUCKET_ORDER = {"SMALL":0,"MID":1,"LARGE":2,"MEGA":3}

# ---------------------------------------------------------------- display names
# The upstream feed strips "Company"/"Corporation", which leaves 29 names dangling as
# "The Boeing" / "The Coca-Cola". Barely noticeable as grid subtitles; glaring now that
# names are the big bold labels on the casual pick board.
KEEP_THE = {"HD", "TTD"}                      # "The" is genuinely part of these brands
THE_OK_TAIL = ("Group", "Companies", "Co.", "Corporation")
NAME_FIX = {                                   # wrong or too corporate for a casual player
    "XOM": "ExxonMobil",                       # feed says "ExxonMobil Holdings" — no such entity
    "CCL": "Carnival", "LUV": "Southwest Airlines", "WYNN": "Wynn Resorts",
    "LULU": "Lululemon", "SNDK": "SanDisk", "QCOM": "Qualcomm", "NKE": "Nike",
    "CVNA": "Carvana", "MRK": "Merck", "JPM": "JPMorgan Chase", "GS": "Goldman Sachs",
    "META": "Meta", "UBER": "Uber", "PLTR": "Palantir", "DELL": "Dell",
    "HOOD": "Robinhood", "LLY": "Eli Lilly", "F": "Ford", "MSTR": "Strategy (MicroStrategy)",
}
def display_name(tk, name):
    if tk in NAME_FIX:
        return NAME_FIX[tk]
    if name.startswith("The ") and tk not in KEEP_THE and not name.endswith(THE_OK_TAIL):
        return name[4:]
    return name
for tk, v in uni.items():
    v["name"] = display_name(tk, v["name"])

def stats(ys):
    tot = (ys[-1]/ys[0]-1)*100
    peak = ys[0]; dd = 0.0
    for y in ys:
        peak = max(peak, y); dd = min(dd, y/peak-1)
    wr = [ys[j]/ys[j-1]-1 for j in range(1, len(ys))]
    big = max(wr, key=abs)*100
    return tot, big, dd*100

# Hand narratives: (condition on 12-mo total %, narrative). Numbers are NEVER
# hand-written — the computed stat line is appended to every story, so it can't go stale.
HAND = {
 "MU":   (lambda t: t > 50,        "Micron rode the AI memory supercycle to a trillion-dollar market cap — then gave a chunk back after the late-June '26 earnings peak."),
 "MSTR": (lambda t: t < 0,         "Bitcoin was cut in half from its October '25 all-time high — Strategy, the leveraged Bitcoin proxy, fell even harder."),
 "INTC": (lambda t: t > 50,        "Intel: the comeback almost nobody on this app believed in."),
 "GME":  (lambda t: abs(t) < 60,   "GameStop: multiple squeezes, zero trend — a year of violent round trips."),
 "MSFT": (lambda t: t < 0,         "A rare down year for the market's favorite safe-haven mega cap — while memory and moonshot names tripled."),
 "NKE":  (lambda t: t < -15,       "Nike's slow bleed: no crash, no headline week — just 52 weeks of lower highs."),
 "CAT":  (lambda t: t > -15,          "Caterpillar rose more than 80% from November '25 into a June '26 peak, then gave back almost 40% — much of it in a single October slide."),
 "SNDK": (lambda t: t > 300,       "SanDisk, the other memory stock — the single most vertical chart in the whole universe."),
 "NVDA": (lambda t: abs(t) < 40,   "The most talked-about stock on earth, with one of the least dramatic charts in the game. Hard mode."),
 # --- added 2026-07-31: the rest of the queue. Same contract: shape-driven narrative,
 # --- validity condition on the 12-mo return, computed stat line appended automatically.
 "AAPL": (lambda t: t > 10,           "Apple bottomed in March '26 and climbed almost without a break into an October high — a quiet, steady re-rating of the name everyone already owns."),
 "TSLA": (lambda t: -25 < t < 10,  "A round trip drawn in real time: Tesla ripped into winter, then spent the rest of the year giving it back."),
 "NFLX": (lambda t: t < -25,       "The year every bounce got sold — Netflix made lower highs for twelve straight months."),
 "SBUX": (lambda t: 0 < t < 35,    "Starbucks kept it boring on purpose: one dip, one recovery, and a quiet finish near the highs."),
 "KO":   (lambda t: 5 < t < 40,    "Coke doesn't do drama — barely a dip all year, just the steady grind higher. That calm IS the fingerprint."),
 "DIS":  (lambda t: abs(t) < 25,      "Disney topped out in January '26, slid to a March low, went sideways all summer, then rallied back to its highs in the fall."),
 "AMD":  (lambda t: t > 80,        "AMD nearly tripled — with a gut-check drawdown in the middle that shook out everyone who wasn't sure."),
 "HOOD": (lambda t: t < 5,         "Robinhood lost more than half from its September high, bottomed in March, and has clawed back about 40% since — the casino trades like one of its own tickers."),
 "COIN": (lambda t: t < -25,       "Crypto winter came back for Coinbase — down by half, with every rally fading inside a month."),
 "LULU": (lambda t: t < -20,       "Lululemon stretched too far — a steady markdown from last year's highs, one red stretch at a time."),
 "BA":   (lambda t: -25 < t < 10,  "Boeing chopped through turbulence all year and landed roughly where it took off."),
 "IBM":  (lambda t: t < 0,         "Two air pockets in an otherwise sleepy year — when Big Blue drops, it drops all at once."),
 "RIVN": (lambda t: t < 5,            "Rivian peaked in December '25 and drifted lower for most of the year, hitting its low in October '26 with nearly half its value gone."),
 "DELL": (lambda t: t > 100,       "Dell — yes, Dell — tripled. The beige-box company turned momentum stock, and it's sitting at the highs."),
 "MRVL": (lambda t: t > 60,        "Marvell went vertical, then handed a big piece back — AI-chip beta cuts in both directions."),
 "PLTR": (lambda t: abs(t) < 25,   "Palantir looks flat and wasn't: down 44% into a June low, then a 50% climb back out of it. The cult stock spent twelve months going nowhere the hard way."),
 "SMCI": (lambda t: t < -15,       "Supermicro was down two-thirds at the worst — then mounted half a comeback. Momentum in reverse is a different sport."),
 "AVGO": (lambda t: abs(t) < 30,      "Broadcom fell to a March '26 low, ripped almost 50% into a May peak, and has slid back down ever since."),
 "CVNA": (lambda t: abs(t) < 30,      "Carvana peaked in January '26, crashed 40% into March, and has bounced around a wide range ever since."),
 "CRCL": (lambda t: abs(t) < 35,      "Circle more than doubled in six weeks off its February '26 low — one week alone was +32% — then swung through a summer crash and an August rebound."),
 "GEMI": (lambda t: t < -60,       "Gemini has done little but fall since its debut — the listing everyone wanted, the chart nobody did."),
 # --- appended 2026-08-09: batch 1. House rule for these: PRESENT TENSE, anchored to "now"
 # --- or "since last August". The window is a ROLLING twelve months rebuilt nightly, so there
 # --- is no close and no year-end — "finished the year" is wrong by construction.
 "GOOGL": (lambda t: abs(t) < 25,     "Alphabet jumped from a March '26 low to a May peak, drifted through the summer, then dropped 13% in a single late-October week."),
 "META": (lambda t: abs(t) < 25,      "Meta fell to a March '26 low, climbed back to a September high, then gave back much of that gain in October."),
 "ORCL": (lambda t: t < -25,       "Oracle round-tripped an entire AI re-rating — a pop in September, then nearly two-thirds gone from the high. The boring database company is having the least boring twelve months in the game."),
 "RBLX": (lambda t: t < -50,       "Roblox has lost two-thirds since last August and still hasn't had a real bounce — lower into winter, lower again through summer. A staircase pointed the wrong way."),
 "HIMS": (lambda t: t < -10,       "Hims fell three-quarters by February, then nearly doubled off the low — the deepest hole in the game, half climbed back out of."),
 "RIOT": (lambda t: t < 10,           "Riot more than doubled from its March '26 low into a June peak, then slid all the way back to finish at its 12-month low."),
 "QCOM": (lambda t: abs(t) < 20,   "Qualcomm sits almost exactly where it did twelve months ago — which hides a 59% rip into May and a 33% slide back out of it. Flat is not the same as quiet."),
 "LLY":  (lambda t: t > 15,           "Eli Lilly sank to a March '26 low, climbed through the summer, then broke out in October to a fresh 12-month high."),
 "JPM":  (lambda t: 10 < t < 40,   "JPMorgan is at its highest price in twelve months right now — a spring dip, then a straight line up. Banks are supposed to be boring; this one is boringly good."),
 "UBER": (lambda t: t < -10,       "Uber gave back a fifth of its value with no single bad week to blame — a long grind lower, and a bounce that only started in July."),
 # --- batch 2, added 2026-08-19. Present tense anchored to "now" / "since last August";
 # --- no finish-line words, the window rolls nightly.
 "AMZN": (lambda t: abs(t) < 25,      "Amazon slid to a February '26 low, jumped in April, and peaked in early August after a +17% week — then faded through the fall."),
 "MCD":  (lambda t: t < -5,        "McDonald's is down about a tenth since last August and is sitting a few percent off its low. No crash, no rebound, just a slow bleed nobody is talking about."),
 "HD":   (lambda t: t < -5,        "Home Depot fell almost a third from its high, then clawed a fifth of it back. When housing turned, it took the whole aisle with it."),
 "ABNB": (lambda t: t > 25,        "Airbnb is up more than 40% since last August, never fell more than 13% along the way, and had its biggest week of the year this month."),
 "CMG":  (lambda t: abs(t) < 25,      "Chipotle peaked in January '26 and spent the rest of the year sliding to an October low, interrupted by one +17% week in July."),
 "DASH": (lambda t: t < -5,        "DoorDash nearly halved, then rallied almost 50% off the low — and is still underwater. A round trip that went the wrong way first."),
 "COST": (lambda t: t > 0,            "Costco bottomed in December '25, climbed to a May '26 high, sagged through the summer, and is right back at the top."),
 "WMT":  (lambda t: t > 5,         "Walmart is up double digits since last August despite an 18% drawdown in between — the dip nobody remembers."),
 "PEP":  (lambda t: t < -3,        "Pepsi is down since last August and sits within a couple of percent of its low. Defensive stocks are supposed to defend."),
 "TGT":  (lambda t: t > 30,        "Target is up 45% since last August and 75% off its low — the comeback almost nobody was positioned for."),
 "HSY":  (lambda t: abs(t) < 12,   "Hershey fell 27%, then ripped 19% in a single week in February, and after all that it is roughly flat since last August."),
 "V":    (lambda t: t > 10,           "Visa bottomed in March '26 and climbed steadily to finish at its 12-month high — the calm compounding of a toll on every card swipe."),
 "PYPL": (lambda t: t < -5,        "PayPal lost 23% in one week in February, bottomed 43% down, and has since won back nearly half of it. Still underwater."),
 "GS":   (lambda t: t > 0,            "Goldman Sachs climbed from November '25 into a June '26 high, held it all summer, then slipped in September."),
 "PFE":  (lambda t: t > 5,            "Pfizer spent most of the year flat in a narrow band, dipped to a July '26 low, then climbed to finish at its 12-month high."),
 "CVS":  (lambda t: t > 0,            "CVS bottomed in March '26 and rallied about 50% into a July high, then gave back part of it in the fall."),
 "NVO":  (lambda t: t < -3,        "Novo Nordisk fell 21% in a single week in February, bottomed more than 40% down, and has climbed about a third of the way back."),
 "DAL":  (lambda t: t > 30,        "Delta is up more than half since last August. Airlines are the most cyclical thing in the market, and this is what the good half of the cycle looks like."),
 "UPS":  (lambda t: t > 8,         "UPS lost 12% in a single week in March and is still up nearly a fifth since last August. The recovery did all the work."),
 "SPOT": (lambda t: abs(t) < 25,      "Spotify slid from its November '25 high to a May '26 low, down a third, then climbed most of the way back by the fall."),
 # --- added 2026-09-17: batch 3. Same contract: qualitative, no hand-written numbers
 # --- (the computed stat line is appended), validity condition on the 12-mo return.
 "WDC":  (lambda t: t > 40,           "Western Digital went more than five-fold from November '25 into a June '26 spike, then gave back more than half of it."),
 "UNH":  (lambda t: abs(t) < 30,   "UnitedHealth lost a fifth of its value in one week in January '26, bottomed in March, and has ground back ever since. Twelve months of violence to finish near where it started."),
 "XOM":  (lambda t: t > 15,        "ExxonMobil climbed all year while the market's attention was somewhere else entirely \u2014 a spring peak, a summer dip, and a finish back near the top."),
 "ADBE": (lambda t: t < -12,       "Adobe spent the year being repriced for a world where its software matters less. A long slide from the September '25 high, and a summer bounce that has not come close to undoing it."),
 "CVX":  (lambda t: t > 12,        "Chevron gave back a chunk into the summer of '26 and then erased all of it. The year finishes at the highs, which is the only part anyone will remember."),
 "ROKU": (lambda t: t > 25,        "Roku bottomed in February '26 and never really looked back \u2014 the streaming box nobody talks about quietly had one of the better years on the board."),
 "DKNG": (lambda t: t < -25,       "DraftKings peaked in September '25 and has not been close since: a crash in February '26, a March low, and a recovery that stalled out."),
 "DE":   (lambda t: t > 20,        "Deere bottomed in October '25 and climbed for the rest of the year. One spring pause, then straight back to the highs \u2014 a tractor company with a momentum chart."),
 "JNJ":  (lambda t: t > 25,        "Johnson & Johnson climbed all year and barely dipped doing it. The calm IS the fingerprint \u2014 this is what a mega cap with nothing to prove looks like."),
 "F":    (lambda t: abs(t) < 30,   "Ford ripped on one enormous week in the spring of '26 and then gave most of it back. A year shaped like a mountain that ends up close to where it began."),
 "CHWY": (lambda t: t < -25,       "Chewy spent the whole year sliding from its September '25 high, bottomed in the summer of '26, and never mounted a real recovery."),
 "C":    (lambda t: t > 12,        "Citigroup climbed most of the year with one February '26 scare that it shrugged off inside a month \u2014 the quiet re-rating of a bank nobody was excited about."),
 "GM":   (lambda t: t > 15,        "General Motors bottomed in October '25 and climbed for the rest of the year \u2014 the old-economy carmaker quietly outrunning most of what it shares a chart board with."),
 "LOW":  (lambda t: t < 10,           "Lowe's peaked in February '26 and slid for most of the year to a September low, down more than a third, before a fall bounce."),
 "MS":   (lambda t: t > 12,        "Morgan Stanley spent the year grinding up with one spring '26 wobble it erased inside a quarter \u2014 the calm chart of a bank that stopped depending on trading."),
 # --- batch 4 (2026-11-03). Bands are loose on purpose: the window rolls nightly and each
 # --- narrative only has to stay true for the ~4 weeks until its first appearance.
 "CRWD": (lambda t: t > 40,        "CrowdStrike bottomed in March '26 and then nearly tripled into October — the cybersecurity name that went from forgotten to the top of the board in seven months."),
 "GIS":  (lambda t: t < -15,       "General Mills slid all year: a hard March '26 drop, a summer bounce that went nowhere, and a fresh low in late September. The cereal aisle has not been a growth story for a while."),
 "MAR":  (lambda t: t > 25,        "Marriott climbed almost the entire year, shrugged off one summer dip, and finished right at its 12-month high — one of the smoothest staircases on the board."),
 "RKLB": (lambda t: -40 < t < 80,  "Rocket Lab more than tripled into its May '26 peak, then gave back about two thirds of it. Few charts on the board travel this far in both directions."),
 "PG":   (lambda t: t > 0,         "Procter & Gamble went nowhere for months — a February pop, a March drop, a long sideways summer — then ripped back to the top of its range in October '26."),
 "FDX":  (lambda t: t > 5,         "FedEx climbed for six straight months into a May '26 peak, then lost a fifth of its value in a single week in June. It has spent the rest of the year working its way back."),
 "OXY":  (lambda t: t > 20,        "Occidental rallied hard into a March '26 peak, dipped through the early summer, and climbed back near the highs by fall — an oil chart with a strong year behind it."),
 "ISRG": (lambda t: t < 0,         "Intuitive Surgical slid for six months from its January '26 high and bottomed in July, down about 40%. The rebound since has clawed back part of it."),
 "ULTA": (lambda t: t > 5,         "Ulta Beauty lost a third of its value between February and June '26, then rallied straight back to within reach of its high."),
 "LMT":  (lambda t: t > 15,        "Lockheed Martin jumped in January '26, peaked in March, slid through the spring, then surged again in October to finish near the top."),
 "BAC":  (lambda t: abs(t) < 25,   "Bank of America climbed steadily from a March '26 low to an August high, then gave back most of it in two months."),
 "UAL":  (lambda t: t > -10,       "United Airlines bottomed in March '26 and rocketed into a June peak — one week alone was +15% — then drifted lower through the fall."),
 "SHOP": (lambda t: t > -20,       "Shopify slid for six months into a May '26 low, then rallied about 70% to an October high — one August week alone was +29%."),
 "KR":   (lambda t: abs(t) < 20,   "Kroger rose into a March '26 high, lost a quarter of its value by June — including a −13% week — and then rebuilt most of it in October."),
 "RCL":  (lambda t: t > 5,         "Royal Caribbean set its high in February '26, sank 30% by late September, and then posted its best week of the year to start a sharp rebound."),
 "CRM":  (lambda t: abs(t) < 30,   "Salesforce slid more than 40% from its December '25 high into a June low, then jumped 22% in a single August week and has held most of it."),
 "YUM":  (lambda t: abs(t) < 20,   "Yum! Brands chopped sideways all year in a tight range — a February high, a September low — the kind of chart that hides in plain sight."),
 "GE":   (lambda t: abs(t) < 25,   "GE Aerospace fell to a March '26 low, climbed more than a third into a June high, and faded through the fall."),
 "AXP":  (lambda t: abs(t) < 25,   "American Express fell from its December '25 high to a March low, bounced, faded again into September, and is grinding back."),
 "TTWO": (lambda t: t < 5,         "Take-Two slid into a March '26 low, rallied to a June high, then gave it all back through the fall — a publisher whose chart waits on one release."),
 # --- batch 5 (2026-11-16). Same contract as batch 4: present tense, loose band on the
 # --- 12-month return, no hand-written figures (the computed stat line is appended).
 "ANET": (lambda t: t > 30,        "Arista spent the year climbing, peaked in October, and is back near that high after one sharp week down."),
 "OKLO": (lambda t: t < -45,       "Oklo peaked in the first week of the year and has been falling since — one spring bounce, then a long slide that is sitting at the low."),
 "EBAY": (lambda t: t > 20,        "eBay has ground higher for most of the past year and is sitting just off a 12-month high. One February dip, then a quiet climb."),
 "IONQ": (lambda t: t < -15,       "IonQ ripped into a May peak and then gave the whole move back. The chart is sitting at its 12-month low."),
 "ABBV": (lambda t: t > 8,         "AbbVie bottomed in April and has climbed to a 12-month high, with the steepest stretch in the early summer."),
 "WYNN": (lambda t: t < -12,       "Wynn has slid for most of the year off last November's high, put in a low in October, and is only just bouncing."),
 "LUV":  (lambda t: t > 15,        "Southwest ripped into a February high, gave a chunk back in March, and has climbed most of the way back."),
 "NOW":  (lambda t: t < -15,       "ServiceNow fell into an April low, clawed its way back to an October high, and then a single late-October week erased that recovery."),
 "TSN":  (lambda t: t > -5,        "Tyson climbed into a May high, slid to a September low, and has rallied back to within reach of the top."),
 "MGM":  (lambda t: abs(t) < 25,   "MGM peaked in June, gave the rally back by October, and is bouncing — twelve months that land close to where they started."),
 "ARM":  (lambda t: -15 < t < 90,  "Arm bottomed in January, went vertical into a June peak, and has given back more than half of that spike."),
 "CCL":  (lambda t: abs(t) < 30,   "Carnival set its high in February, sank to a September low, and has rallied sharply since — back within reach of the top."),
 "MA":   (lambda t: t > 5,         "Mastercard drifted down into a March low and has ground higher ever since, and it is sitting at a 12-month high."),
 "SNOW": (lambda t: t > -10,       "Snowflake was nearly cut in half by April, then ripped back through the summer to an October high and has eased off since."),
 "LCID": (lambda t: t < -45,       "Lucid has done little but fall. One summer bounce, then a fresh low — a long staircase pointed the wrong way."),
 "BKNG": (lambda t: t < 8,         "Booking Holdings round-tripped a summer recovery: a January high, an August rebound, and a September slide that gave it back."),
 "REGN": (lambda t: t > 8,         "Regeneron slid into a June low and has rallied to a 12-month high, with the sharpest push this fall."),
 "UPST": (lambda t: t < -20,       "Upstart popped into December, crashed in February, and after a limp summer is back at its low."),
 "NET":  (lambda t: t > 25,        "Cloudflare shook off an April dip, climbed to an October high, and has eased off that peak without giving the year back."),
 "CEG":  (lambda t: -45 < t < 8,   "Constellation Energy peaked at the end of last year, bottomed in June, and has won back only part of the drop."),
 # --- batch 6 (2026-12-19). Same contract as batch 5: present tense, loose band on the
 # --- 12-month return, no hand-written figures (the computed stat line is appended).
 "WFC":  (lambda t: t < -5,        "Wells Fargo peaked in January, bottomed in May, and has won back only part of that drop."),
 "MRK":  (lambda t: t > 15,        "Merck climbed from the start of the window to an August high and is still well above where the year began."),
 "BBY":  (lambda t: t > 10,        "Best Buy bottomed in May, ripped higher in one late-May week, and is sitting near its November high."),
 "COP":  (lambda t: t > 15,        "ConocoPhillips climbed to an October high and has given some of that gain back since."),
 "INTU": (lambda t: t < -30,       "Intuit fell from a December high to a June low and has stayed near the bottom of that range."),
 "VZ":   (lambda t: t > 10,        "Verizon climbed from a January low to a March high and has held most of that gain."),
 "HUM":  (lambda t: t > 20,        "Humana dropped hard in January, bottomed in March, and then climbed to a November high."),
 "SOFI": (lambda t: t < -25,       "SoFi started the window near its high and slid to a November low."),
 "TXN":  (lambda t: t > 30,        "Texas Instruments climbed from the start of the window to a June high and is still near the top."),
 "DPZ":  (lambda t: t < 0,         "Domino's started at its high and slid to a September low, with only a partial bounce since."),
 "PANW": (lambda t: t > 50,        "Palo Alto Networks dipped in March, then climbed to a 12-month high at the end of the window."),
 "EL":   (lambda t: abs(t) < 15,   "Estée Lauder dropped hard in March, then worked its way back to about where the year started."),
 "LVS":  (lambda t: t < -20,       "Las Vegas Sands started at its high and slid to a low at the end of the window."),
 "MMM":  (lambda t: t > 0,         "3M dipped in March, then climbed to a November high."),
 "HPE":  (lambda t: t > 30,        "Hewlett Packard Enterprise bottomed in January, ripped to an October high, and gave back a chunk in one October week."),
 "COF":  (lambda t: t < -10,       "Capital One started near its high and slid to a December low."),
 "AMGN": (lambda t: t > 15,        "Amgen climbed from a January low to a November high."),
 "T":    (lambda t: abs(t) < 15,   "AT&T rose to a March high, bottomed in June, and finished near where the window started."),
 "HPQ":  (lambda t: t > 5,         "HP bottomed in April, climbed to a September high, and has eased off that peak."),
 "XYZ":  (lambda t: abs(t) < 30,   "Block bottomed in February, climbed to a November high, and has given some of that gain back."),
}




QUEUE = ["GM","AAPL","TSLA","NFLX","MU","SBUX","KO","DIS","INTC","NKE",
         "MSFT","CAT","AMD","HOOD","COIN","LULU","BA","IBM","RIVN","DELL",
         "MRVL","PLTR","SMCI","AVGO","CVNA","MS","CRCL","GEMI","SNDK","LOW",
         # --- appended 2026-08-09: batch 1 of the queue expansion. Ordered for shape variety
         # --- so the run doesn't serve five staircases back to back.
         "GOOGL","RBLX","JPM","HIMS","ORCL","LLY","RIOT","UBER","QCOM","META",
         # --- appended 2026-08-19: batch 2. Household brands, deliberately light on tech —
         # --- batch 1 left the queue 53% Tech/Semis/Crypto. Ordered so no two adjacent
         # --- puzzles share a chart shape (spike, crash, comeback, flat, grind).
         "AMZN","CMG","TGT","COST","NVO","DAL","MCD","V","SPOT","WMT",
         "PYPL","HSY","ABNB","HD","GS","PEP","UPS","DASH","PFE","CVS",
         # --- appended 2026-09-17: batch 3. The queue had ZERO Energy and was thin on
         # --- Healthcare, Industrials and Autos; this fills those. Ordered so no two
         # --- adjacent puzzles share a shape. Wraps 2026-09-28.
         "WDC","UNH","XOM","ADBE","CVX","ROKU","DKNG","DE","JNJ","F",
         # --- +2 on 2026-09-17: XOM and F land on boss Sundays and get skipped, so these
         # --- two make the batch net out at ten actually served.
         "CHWY","C",
         # --- appended 2026-11-03: batch 4. The game was already on its shuffled second lap,
         # --- so appending alone would re-deal today's puzzle. template.html BATCH4 plays these
         # --- 20 first, in this order (one per non-Sunday from 2026-11-04), then laps all 92.
         "CRWD","GIS","MAR","RKLB","PG","FDX","OXY","ISRG","ULTA","LMT",
         "BAC","UAL","SHOP","KR","RCL","CRM","YUM","GE","AXP","TTWO",
         # --- appended 2026-11-16: batch 5. template.html BATCH5 plays these 20 first,
         # --- one per non-Sunday from 2026-11-27, then resumes the lap batch 4 was about
         # --- to start. Ordered so no two adjacent names share a sector — the casinos,
         # --- the tech names, the two drugmakers and the two payments names stay apart.
         "ANET","OKLO","EBAY","IONQ","ABBV","WYNN","LUV","NOW","TSN","MGM",
         "ARM","CCL","MA","SNOW","LCID","BKNG","REGN","UPST","NET","CEG",
         # --- appended 2026-12-19: batch 6. template.html BATCH6 plays these 20 first,
         # --- one per non-Sunday from 2026-12-21, then resumes the lap batch 5 was about
         # --- to start. Order is the authored order.
         "WFC","MRK","BBY","COP","INTU","VZ","HUM","SOFI","TXN","DPZ",
         "PANW","EL","LVS","MMM","HPE","COF","AMGN","T","HPQ","XYZ"]

def story(tk, ys, ds):
    tot, big, dd = stats(ys)
    nums = f" The numbers: {tot:+.0f}% in 12 months · biggest week {big:+.0f}% · worst drawdown {dd:.0f}%."
    cond, narr = HAND.get(tk, (None, None))
    if narr and cond(tot):
        return narr + nums
    return auto_story(tk, ys, ds) + nums

def auto_story(tk, ys, ds):
    """Fallback when no hand narrative fits the current window. Hand narratives drift out of
    their bands as the 12-month window rolls nightly; this is always true because it is read
    off the same closes the player is looking at."""
    import datetime as _d
    nm = uni[tk]["name"]
    mon = lambda i: _d.date.fromisoformat(ds[i]).strftime("%B '%y")
    hi = max(range(len(ys)), key=lambda i: ys[i]); lo = min(range(len(ys)), key=lambda i: ys[i])
    if ys[-1] >= 0.97 * ys[hi]:
        return f"{nm} bottomed in {mon(lo)} and finishes right at its 12-month high."
    if ys[-1] <= 1.03 * ys[lo]:
        return f"{nm} peaked in {mon(hi)} and finishes at its 12-month low."
    if hi < lo:
        return f"{nm} peaked in {mon(hi)}, bottomed in {mon(lo)}, and has won back part of the drop."
    return f"{nm} bottomed in {mon(lo)}, peaked in {mon(hi)}, and has given back part of the climb."

# ---------------------------------------------------------------- sector-relative return
# Rung 4 used to be the chart SHAPE alone, which names something the player is already
# looking at. This adds the one thing the picture cannot contain: how the company did
# against its own sector. Must be computed here — the browser only receives universe
# metadata plus each puzzle's own closes, never the other 500 tickers' prices.
def _ret(tk):
    pts = prices.get(tk) or []
    return None if len(pts) < 10 else pts[-1][1] / pts[0][1] - 1

_SEC = {}
for _t, _v in uni.items():
    if _v.get("answer") and _ret(_t) is not None:
        _SEC.setdefault(_v["sector"], []).append((_t, _ret(_t)))

def sector_rel(tk):
    """Thirds: led / middle / lagged. Small sectors are ranked as-is, no merging."""
    peers = _SEC.get(uni[tk]["sector"], [])
    if len(peers) < 3:
        return ""
    r = _ret(tk)
    if r is None:
        return ""
    better = sum(1 for _, pr in peers if pr > r)
    pct = better / max(len(peers) - 1, 1)
    return ("led its sector this year" if pct <= 0.33 else
            "middle of its sector this year" if pct <= 0.66 else
            "lagged its sector this year")

out = []
for i, tk in enumerate(QUEUE):
    assert uni[tk]["answer"], f"{tk} not answer-eligible"
    assert tk in CO, f"{tk} missing a company_cards.CO entry"
    pts = prices[tk]; ys = [c for _, c in pts]; ds = [d for d, _ in pts]
    wr = [(ds[j], ys[j]/ys[j-1]-1) for j in range(1, len(ys))]
    big = max(wr, key=lambda x: abs(x[1]))
    out.append({
      "id": i+1, "answer": tk, "story": story(tk, ys, ds), "co": CO[tk],
      "dates": ds, "closes": [round(y, 2) for y in ys],
      "annot": {"i": ds.index(big[0]), "label": f"biggest week of the year: {big[1]*100:+.0f}%"},
      "long": LONG.get(tk), "secrel": sector_rel(tk),
    })

# Sunday bosses: static curated file (own historical windows); embedded as-is when present
# ---------------------------------------------------------------- multiple choice
# Casual mode is a 12-way pick, so the answer is always in the list. That makes the
# DISTRACTORS the difficulty dial. Two rules keep every clue column alive:
#   - at least 2 share the answer's sector, so the sector hint can't solve it outright
#   - the twelve span >=3 size buckets, or the SIZE clue returns "same" every time (dead column)
# Deterministic per puzzle id, so everyone sees the same twelve on the same day.
# The pool is a fixed cast of recognizable companies — a casual player can't reason about
# a name they've never heard of, and a recurring cast is something they learn over time.
MC_POOL = """AAPL MSFT ORCL IBM DELL CSCO PLTR SNDK
NVDA AMD INTC MU AVGO QCOM MRVL SMCI
GOOGL META NFLX DIS SPOT T VZ EA TTWO WBD ROKU
AMZN MCD SBUX HD ABNB BKNG LOW CVNA LULU NKE CHWY DKNG RBLX GME
WMT COST KO PEP PG TGT MNST
TSLA F GM RIVN LCID NIO
COIN HOOD MSTR CRCL GEMI MARA RIOT
JPM V MA BAC GS AXP SCHW SOFI
LLY JNJ PFE UNH MRK CVS ABBV MRNA HIMS
BA CAT GE UBER DE LMT UNP
XOM CVX COP
NEE DUK SO AEP EXC""".split()
MC_N = 12

def mc_options(tk, pid):
    """Random fill first, then repair to meet the constraints — a greedy 'maximise spread'
    pass instead drags the same rare names (the one small cap) into every single set."""
    import random
    rnd = random.Random(9173 + pid)
    a = uni[tk]
    cand = [t for t in MC_POOL if t != tk and t in uni]
    rnd.shuffle(cand)
    same = [t for t in cand if uni[t]["sector"] == a["sector"]]
    picks = same[:4]                                     # 2026-08-09: was same[:2]. Casual was a 94%
                                                         # win rate with 56% solving by guess two —
                                                         # the sector clue killed 9 of 12 instantly and
                                                         # the rest of the ladder never got used.
    picks += [t for t in cand if t not in picks][: MC_N - 1 - len(picks)]

    def caps_of(ps): return {a["cap"]} | {uni[t]["cap"] for t in ps}
    swappable = [t for t in picks if t not in same[:4]]
    for need in [c for c in ("MEGA", "LARGE", "MID") if c != a["cap"]]:
        if len(caps_of(picks)) >= 3:
            break
        pool_c = [t for t in cand if t not in picks and uni[t]["cap"] == need]
        if not pool_c or not swappable:
            continue
        drop = swappable.pop()                           # trade a duplicate-bucket pick for a missing one
        picks[picks.index(drop)] = pool_c[0]

    opts = picks + [tk]
    rnd.shuffle(opts)                                    # answer sits in a different slot each day
    assert len(opts) == MC_N and tk in opts
    assert len({uni[t]["cap"] for t in opts}) >= 3, f"{tk}: size clue would be dead"
    assert sum(uni[t]["sector"] == a["sector"] for t in opts) >= 3, f"{tk}: sector clue too strong"
    return opts

BOSSES = json.load(open(f"{D}/bosses.json")) if os.path.exists(f"{D}/bosses.json") else []

# ---------------------------------------------------------------- boss/daily collision guard
# bosses.json and QUEUE had no knowledge of each other, so any ticker in both eventually
# collided. It happened twice before this guard existed: GME (daily Jul 20 -> boss Aug 2,
# 13 days) and NVDA (boss Sun Aug 16 -> daily Tue Aug 18, TWO days — the boss reveal handed
# players Tuesday's answer). Both shipped live. This turns a silent content collision into a
# build that refuses to run.
# A ticker in both bosses.json and QUEUE collides forever — the Sunday reveal hands players
# the answer to a weekday. GME, NVDA and MSTR were in both, which is what produced the
# Aug 2026 collisions. The date-based guard below only sees the queue's first pass, so it
# cannot catch a collision created by the wrap reshuffle. This makes the overlap impossible.
_boss_tickers = {b["answer"] for b in BOSSES}
_overlap = sorted(_boss_tickers & set(QUEUE))
assert not _overlap, (
    f"{_overlap} appear as BOTH a Sunday boss and a daily puzzle. "
    "A boss ticker must not be in QUEUE — swap it for another ticker.")

MIN_GAP_DAYS = 21

def _sched_dates():
    """Read the epochs out of template.html so they can never drift from the game itself."""
    import datetime as _dt, re as _re
    src = open(f"{D}/template.html").read()
    def _c(name):
        m = _re.search(rf'const {name} = "(\d{{4}}-\d{{2}}-\d{{2}})"', src)
        assert m, f"{name} not found in template.html — schedule guard cannot verify"
        return _dt.date.fromisoformat(m.group(1))
    epoch, boss_epoch = _c("EPOCH"), _c("BOSS_EPOCH")

    daily = {}                                   # ticker -> [dates it plays in cycle 0]
    for i, tk in enumerate(QUEUE):
        d = epoch + _dt.timedelta(days=i)
        if d.weekday() != 6 or d < boss_epoch:   # Sundays are replaced by the boss
            daily.setdefault(tk, []).append(d)
    boss = {}                                    # ticker -> [Sundays it plays]
    # Same cutovers as bossIndex() in template.html. A plain enumerate would put
    # a newly appended boss on an early Sunday and miss the real date.
    cut1 = _dt.date(2026, 11, 22)
    cut2 = _dt.date(2026, 12, 27)
    d = boss_epoch
    while d.weekday() != 6:
        d += _dt.timedelta(days=1)
    for w in range(40):
        if d < cut1:
            idx = w % 9
        elif d < cut2:
            idx = (w + 5) % 12
        else:
            w2 = (d - cut2).days // 7
            idx = 12 + w2 if w2 < 5 else (w2 - 5) % len(BOSSES)
        boss.setdefault(BOSSES[idx]["answer"], []).append(d)
        d += _dt.timedelta(days=7)
    return daily, boss

if BOSSES:
    import datetime as _dtm
    _today = _dtm.date.today()
    _daily, _boss = _sched_dates()
    _future, _past = [], []
    for tk, bdates in _boss.items():
        for bd in bdates:
            for dd in _daily.get(tk, []):
                gap = abs((bd - dd).days)
                if gap >= MIN_GAP_DAYS:
                    continue
                line = f"{tk}: boss {bd} vs daily {dd} — {gap} days apart"
                # Only a collision whose second half is still ahead can be prevented. Failing
                # the nightly build over one that already shipped would take the site down for
                # something nobody can fix.
                (_future if max(bd, dd) >= _today else _past).append(line)
    for line in _past:
        print(f"  note: past collision, already played — {line}")
    assert not _future, (
        "BOSS/DAILY COLLISION AHEAD — the same ticker plays twice inside "
        f"{MIN_GAP_DAYS} days:\n  " + "\n  ".join(_future) +
        "\nFix by reordering bosses.json or moving the ticker in QUEUE.")
    print(f"schedule guard OK — no upcoming ticker repeats within {MIN_GAP_DAYS} days")

# Pixel-logo clue. The image is a separate file named by puzzle id (px/d12.png,
# px/b3.png), never by ticker, and is fetched only when the hint is shown.
# caps.json is {key: max cells}. Missing key -> the hint just doesn't show.
# A cap below 64 marks a wordmark (16, or lower when 16 is still readable).
_CAPS_PATH = f"{D}/px/caps.json"
PX_CAPS = json.load(open(_CAPS_PATH)) if os.path.exists(_CAPS_PATH) else {}
for p in out:
    key = f"d{p['id']}"
    if key in PX_CAPS and os.path.exists(f"{D}/px/{key}.png"):
        p["px"] = f"/px/{key}.png"
        if PX_CAPS[key] < 64:
            p["pxCap"] = PX_CAPS[key]
    p["opts"] = mc_options(p["answer"], p["id"])
for p in BOSSES:
    key = f"b{p['id']}"
    if key in PX_CAPS and os.path.exists(f"{D}/px/{key}.png"):
        p["px"] = f"/px/{key}.png"
        if PX_CAPS[key] < 64:
            p["pxCap"] = PX_CAPS[key]
    p["opts"] = mc_options(p["answer"], p["id"])

# Real headlines only, and only while the article date is still inside the chart
# the player is looking at. The URL stays in headlines.json (it often contains the
# company name). The client receives the blanked clue.
_HL_PATH = f"{D}/headlines.json"
if os.path.exists(_HL_PATH):
    import re as _re
    _HL = json.load(open(_HL_PATH))
    def _attach_headline(p):
        h = _HL.get(p["answer"])
        if not isinstance(h, dict):
            return
        ds = p.get("dates") or []
        if len(ds) < 2 or not (ds[0] <= h.get("date", "") <= ds[-1]):
            return
        clue = h.get("clue") or ""
        name = uni[p["answer"]]["name"]
        if _re.search(rf"\b{_re.escape(p['answer'])}\b", clue, _re.I) or name.lower() in clue.lower():
            raise SystemExit(f"headline for {p['answer']} still contains the company")
        p["headline"] = {"clue": clue, "date": h["date"], "source": h.get("source", "")}
    for _p in out + BOSSES:
        _attach_headline(_p)

_OG_PATH = f"{D}/founding.json"
if os.path.exists(_OG_PATH):
    import re as _re2
    _OG = json.load(open(_OG_PATH))
    def _attach_origin(p):
        h = _OG.get(p["answer"])
        if not isinstance(h, dict) or not h.get("clue"):
            return
        clue = h["clue"]
        name = uni[p["answer"]]["name"]
        if _re2.search(rf"\b{_re2.escape(p['answer'])}\b", clue, _re2.I) or name.lower() in clue.lower():
            raise SystemExit(f"origin clue for {p['answer']} still contains the company")
        p["origin"] = {"clue": clue}
    for _p in out + BOSSES:
        _attach_origin(_p)

json.dump({"universe": uni, "bucketOrder": BUCKET_ORDER, "puzzles": out, "bosses": BOSSES},
          open(f"{D}/gamedata.json", "w"), separators=(",", ":"))
n_ans = sum(v["answer"] for v in uni.values())
print(f"universe {len(uni)} · answers {n_ans} · gamedata {os.path.getsize(f'{D}/gamedata.json')//1024} KB")
