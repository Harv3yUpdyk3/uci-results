"""
Applet: UCI Leaderboard
Summary: Pro cycling results
Description: Shows the top three from the latest men's and women's UCI WorldTour races, and counts down to the next ones.
Author: Harv3yUpdyk3
"""

load("cache.star", "cache")
load("encoding/json.star", "json")
load("http.star", "http")
load("render.star", "render")
load("schema.star", "schema")
load("time.star", "time")

# Web address of uci.json. If it has never been reachable, the app shows the
# results saved below; every result page carries its date.
DATA_URL = "https://raw.githubusercontent.com/Harv3yUpdyk3/uci-results/main/uci.json"

SAVED = """{"men":{"latest":{"name":"Tour of Guangxi","country":"CHN","start":"2026-10-13","end":"2026-10-18","stage_race":true,"overall":[{"rank":1,"name":"WIDAR","nat":"BEL","time":"22:22:45","gap":"22:22:45"},{"rank":2,"name":"PIDCOCK","nat":"GBR","time":"+09","gap":"+0:09"},{"rank":3,"name":"BARRE","nat":"FRA","time":"+16","gap":"+0:16"}],"stage":"Stage 6","stage_top":[{"rank":1,"name":"WIDAR","nat":"BEL","time":"3:39:05","gap":"3:39:05"},{"rank":2,"name":"PIDCOCK","nat":"GBR","time":"+06","gap":"+0:06"},{"rank":3,"name":"BARRE","nat":"FRA","time":"+10","gap":"+0:10"}],"final":true},"next":[{"name":"Tour Down Under","country":"AUS","start":"2027-01-19","end":"2027-01-24","stage_race":true},{"name":"Cadel Evans Race","country":"AUS","start":"2027-01-31","end":"2027-01-31","stage_race":false},{"name":"UAE Tour","country":"UAE","start":"2027-02-15","end":"2027-02-21","stage_race":true},{"name":"Omloop Nieuwsblad","country":"BEL","start":"2027-02-27","end":"2027-02-27","stage_race":false},{"name":"Strade Bianche","country":"ITA","start":"2027-03-06","end":"2027-03-06","stage_race":false}]},"women":{"latest":{"name":"Chongming Island","country":"CHN","start":"2026-10-09","end":"2026-10-11","stage_race":true,"overall":[{"rank":1,"name":"WIEBES","nat":"NED","time":"8:17:17","gap":"8:17:17"},{"rank":2,"name":"GILLESPIE","nat":"IRL","time":"8:17:32","gap":"+0:15"},{"rank":3,"name":"COPPONI","nat":"FRA","time":"8:17:43","gap":"+0:26"}],"stage":"Stage 3","stage_top":[{"rank":1,"name":"WIEBES","nat":"NED","time":"2:32:34","gap":"2:32:34"},{"rank":2,"name":"GILLESPIE","nat":"IRL","time":"2:32:34","gap":"s.t."},{"rank":3,"name":"TANG","nat":"CHN","time":"2:32:34","gap":"s.t."}],"final":true},"next":[{"name":"Tour Down Under","country":"AUS","start":"2027-01-22","end":"2027-01-24","stage_race":true},{"name":"Cadel Evans Race","country":"AUS","start":"2027-01-30","end":"2027-01-30","stage_race":false},{"name":"UAE Tour","country":"UAE","start":"2027-02-03","end":"2027-02-06","stage_race":true},{"name":"Omloop Nieuwsblad","country":"BEL","start":"2027-02-27","end":"2027-02-27","stage_race":false},{"name":"Strade Bianche","country":"ITA","start":"2027-03-06","end":"2027-03-06","stage_race":false}]},"month":"2026-12","updated":"2026-12-30T01:45Z"}"""

FONT = "tom-thumb"  # 4 pixels per letter, 6 tall
CHAR = 4
WHITE = "#ffffff"
GREY = "#9a9a9a"
GOLD = "#ffd23f"
ACCENT = {"men": "#4db8ff", "women": "#ff7ac6"}
LABEL = {"men": "MEN", "women": "WOMEN"}
RAINBOW = ["#0085c7", "#e4002b", "#444444", "#ffd100", "#009f3d"]
MEDALS = ["#ffd23f", "#c8c8c8", "#d08a4a"]
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
PARTICLES = ["DE", "DEL", "DER", "DI", "DU", "EL", "LA", "LE", "VAN", "VON", "DEN", "TEN", "-"]

def load_data(url):
    res = http.get(url, ttl_seconds = 900)
    if res.status_code == 200:
        data = json.decode(res.body(), None)
        if type(data) == "dict" and "men" in data and "women" in data:
            cache.set("last:" + url, res.body(), ttl_seconds = 172800)
            return data
    last = cache.get("last:" + url)
    return json.decode(last if last else SAVED)

def date_label(iso):
    return "%s %d" % (MONTHS[int(iso[5:7]) - 1], int(iso[8:10]))

def day_number(iso):
    # Noon avoids any daylight saving edge.
    return int(time.parse_time(iso + "T12:00:00Z").unix) // 86400

def fit(name, width):
    """Shorten a surname on a word break: VINGEGAARD HANSEN -> VINGEGAARD."""
    limit = width // CHAR
    if len(name) <= limit:
        return name
    words = name.replace("-", " ").split(" ")
    for n in range(len(words) - 1, 0, -1):
        keep = words[:n]
        if keep[-1] in PARTICLES:
            continue
        s = " ".join(keep)
        if len(s) <= limit:
            return s
    return name[:limit]

def text(s, color = WHITE):
    return render.Text(s, font = FONT, color = color)

def scroll(s, color, width = 64):
    if len(s) * CHAR <= width:
        return text(s, color)
    return render.Marquee(width = width, child = text(s, color), offset_start = 0, offset_end = 0, delay = 10)

def rainbow():
    return render.Row(children = [render.Box(width = 13 if i < 4 else 12, height = 1, color = c) for i, c in enumerate(RAINBOW)])

def split_row(left, right):
    return render.Row(expanded = True, main_align = "space_between", children = [left, right])

def rider(row, i):
    # Leaving off the "+" makes room for names like VINGEGAARD.
    gap = row["gap"].lstrip("+") if i > 0 else ""
    room = 64 - 6 - (len(gap) * CHAR + 2 if gap else 0)
    return split_row(
        render.Row(children = [
            render.Box(width = 6, height = 6, child = render.Padding(pad = (0, 0, 2, 0), child = text(str(int(row["rank"])), MEDALS[min(i, 2)]))),
            text(fit(row["name"], room)),
        ]),
        text(gap, GREY),
    )

def result_page(race, who, title, rows):
    return render.Column(children = [
        scroll(race["name"].upper(), ACCENT[who]),
        rainbow(),
        render.Box(width = 64, height = 1),
        split_row(text(title, GOLD), text(date_label(race["end"]) if race["final"] else "", GREY)),
    ] + [rider(r, i) for i, r in enumerate(rows[:3])])

def result_pages(race, who):
    pages = []
    if race["final"]:
        return [result_page(race, who, "FINAL", race["overall"])]
    if race.get("stage_top"):
        pages.append(result_page(race, who, race["stage"].upper(), race["stage_top"]))
    if race.get("overall"):
        pages.append(result_page(race, who, "OVERALL", race["overall"]))
    return pages

def countdown(days):
    if days == 0:
        return "TODAY"
    return "1 DAY" if days == 1 else "%d DAYS" % days

def upcoming(data, who, today):
    for race in data[who]["next"]:
        days = day_number(race["start"]) - today
        latest = data[who]["latest"]
        if latest and latest["start"] == race["start"] and latest["name"] == race["name"]:
            continue  # already on its results page
        if days >= 0:
            return race, days
    return None, None

def next_page(data, groups, today):
    blocks = []
    for who in groups:
        race, days = upcoming(data, who, today)
        if not race:
            continue
        if len(groups) == 1:
            blocks = [
                split_row(text("NEXT", GOLD), text(date_label(race["start"]), GREY)),
                rainbow(),
                render.Box(width = 64, height = 3),
                scroll(race["name"].upper(), ACCENT[who]),
                render.Box(width = 64, height = 3),
                render.Row(expanded = True, main_align = "center", children = [render.Text(countdown(days), font = "6x13", color = WHITE)]),
            ]
        else:
            if blocks:
                blocks += [render.Box(width = 64, height = 2), rainbow(), render.Box(width = 64, height = 2)]
            blocks += [
                split_row(text(LABEL[who], ACCENT[who]), text(countdown(days), GOLD)),
                render.Box(width = 64, height = 1),
                scroll(race["name"].upper(), WHITE),
            ]
    return render.Column(children = blocks) if blocks else None

def message(s):
    return render.Root(child = render.Box(child = render.WrappedText(s, font = FONT, align = "center", color = GREY)))

def main(config):
    data = load_data(config.str("data_url", "").strip() or DATA_URL)
    show = config.str("show", "both")
    groups = ["men", "women"] if show == "both" else [show]
    now = time.now().in_location(config.get("$tz", "America/New_York"))
    today = day_number(now.format("2006-01-02"))

    pages = []
    for who in groups:
        if data[who]["latest"]:
            pages += result_pages(data[who]["latest"], who)
    ahead = next_page(data, groups, today)
    if ahead:
        pages.append(ahead)
    if not pages:
        return message("No races to show")

    seconds = int(config.str("speed", "4"))
    return render.Root(
        delay = 100,
        show_full_animation = True,
        child = render.Sequence(children = [
            hold(p, seconds * 10)
            for p in pages
        ]),
    )

def hold(page, frames):
    # Every page gets the same time; long names scroll inside it.
    return render.Animation(children = [page] * frames)

def get_schema():
    return schema.Schema(
        version = "1",
        fields = [
            schema.Dropdown(
                id = "show",
                name = "Races",
                desc = "Which WorldTour races to show",
                icon = "personBiking",
                default = "both",
                options = [
                    schema.Option(display = "Men and women", value = "both"),
                    schema.Option(display = "Men", value = "men"),
                    schema.Option(display = "Women", value = "women"),
                ],
            ),
            schema.Dropdown(
                id = "speed",
                name = "Seconds per page",
                desc = "How long each page stays up",
                icon = "clock",
                default = "4",
                options = [schema.Option(display = s, value = s) for s in ["3", "4", "5", "6"]],
            ),
            schema.Text(
                id = "data_url",
                name = "Results link",
                desc = "Web address of the results file. Leave blank to use the usual one.",
                icon = "link",
                default = "",
            ),
        ],
    )
