"""B.LEAGUE 公式サイトから、クラブ・選手・試合のデータを取得して CSV（RDB 用の基本情報）に保存するスクリプト。

関係情報（オントロジー）は、ここで作った CSV をもとに別途作ります。

実行: python -m data.bleague.scrape_bleague   （backend/ で実行）
      python -m data.bleague.scrape_bleague --max-games 5   （動作確認用に試合数を絞る）
出力: data/bleague/raw/*.csv（.gitignore 対象）

利用規約（https://www.bleague.jp/site/）により、取得したデータは手元での分析にだけ使い、
リポジトリへのコミットや再配布はしないでください。
サイトに負荷をかけないよう、リクエストごとに REQUEST_INTERVAL 秒あけます（全体で1〜2時間かかります）。
取得したページの内容は data/bleague/raw/cache/ に保存し、再実行時はそこから読むので、途中で止めても続きから取得できます。
"""

import argparse
import csv
import datetime
import html
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import certifi

BASE_URL = "https://www.bleague.jp"
USER_AGENT = "ai-agent-ontology-research/0.1 (personal non-commercial research)"
RAW_DIR = Path(__file__).parent / "raw"
CACHE_DIR = RAW_DIR / "cache"
REQUEST_INTERVAL = 3  # リクエストの間隔（秒）
RETRY_WAIT_SECONDS = 60
RETRIES = 3
JST = datetime.timezone(datetime.timedelta(hours=9))

# 取得するシーズンとリーグ区分（シーズン開始年, サイトのタブ番号）。
# タブ番号の意味はシーズンで変わる（2025-26 までは 1=B1, 2=B2, 3=B3、2026-27 からは 1=B.PREMIER, 2=B.ONE, 3=B.NEXT）
TARGETS = [
    (2025, 1),  # 2025-26 B1
    (2026, 1),  # 2026-27 B.PREMIER
]

# 日程を探す月（シーズンは秋に始まり、翌年の春〜初夏に終わる）
SEASON_MONTHS = [9, 10, 11, 12, 1, 2, 3, 4, 5, 6]

# ---- 通信 ----

SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

def fetch(path: str, params: dict | None = None) -> str:
    """公式サイトのページを取得する。毎回 REQUEST_INTERVAL 秒待ってから送る"""
    url = BASE_URL + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, RETRIES + 1):
        time.sleep(REQUEST_INTERVAL)
        try:
            with urllib.request.urlopen(req, context=SSL_CONTEXT, timeout=60) as res:
                return res.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == RETRIES:
                raise
            print(f"  HTTP {e.code}。{RETRY_WAIT_SECONDS}秒待って再試行します（{attempt}/{RETRIES}）")
            time.sleep(RETRY_WAIT_SECONDS)

def cached(name: str, load, cache: bool = True):
    """cache/{name}.json があればそれを返し、なければ load() の結果を保存して返す"""
    path = CACHE_DIR / f"{name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = load()
    if cache and data is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data

def clean(text: str) -> str:
    """HTML の断片からタグを除き、空白を詰める"""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()

def season_label(year: int) -> str:
    return f"{year}-{(year + 1) % 100:02d}"

# ---- 選手一覧（シーズン・区分ごとのクラブと登録選手） ----

def parse_select(page: str, name: str) -> list[tuple[str, str]]:
    """<select name="{name}"> の選択肢を (value, 表示名) のリストで返す（「すべて」は除く）"""
    found = re.search(rf'<select[^>]*name="{name}"[^>]*>(.*?)</select>', page, re.S)
    options = re.findall(r'<option value="([^"]*)"[^>]*>(.*?)</option>', found.group(1), re.S) if found else []
    return [(value, clean(text)) for value, text in options if value]

def parse_roster_cards(page: str) -> list[dict]:
    """選手一覧ページの選手カードから、選手ID・名前・ポジション・背番号を取り出す"""
    cards = []
    for block in page.split('class="playerInfo-player"')[1:]:
        player_id = re.search(r"PlayerID=(\d+)", block)
        name = re.search(r'class="playerInfo-player-name">(.*?)</div>', block, re.S)
        position = re.search(r'class="playerInfo-player-position">(.*?)</div>', block, re.S)
        if not (player_id and name):
            continue
        # 「ポジション：SF/PF #32」→ ポジション "SF/PF"、背番号 "32"
        pos_text = clean(position.group(1)).removeprefix("ポジション：").strip() if position else ""
        number = re.search(r"#(\S+)", pos_text)
        cards.append({"player_id": player_id.group(1), "name_ja": clean(name.group(1)),
                      "position": pos_text.split("#")[0].strip(), "number": number.group(1) if number else ""})
    return cards

def roster_page(year: int, tab: int, club: str, status: str, page_id: int) -> str:
    return fetch("/roster/", {"year": year, "club": club, "p": "", "c": "", "o": "sort", "e": status,
                              "tab": tab, "pageID": page_id})

def fetch_season_roster(year: int, tab: int) -> dict:
    """シーズン・区分のリーグ区分名、クラブの一覧、クラブごとの登録選手を取得する"""
    first = roster_page(year, tab, "", "在籍中", 1)
    division = clean(re.search(rf'data-tab="{tab}">(.*?)<', first).group(1))
    clubs = [{"team_id": value, "short_name_ja": text} for value, text in parse_select(first, "club")]
    rosters = []
    for club in clubs:
        for status in ("在籍中", "退団済"):
            page_id = 1
            while True:
                page = roster_page(year, tab, club["team_id"], status, page_id)
                cards = parse_roster_cards(page)
                rosters += [{**card, "team_id": club["team_id"], "status": status} for card in cards]
                last_page = max([int(p) for p in re.findall(r"pageID=(\d+)", page)] or [1])
                if not cards or page_id >= last_page:
                    break
                page_id += 1
        print(f"  {club['short_name_ja']}: 累計 {len(rosters)} 人")
    return {"division": division, "clubs": clubs, "rosters": rosters}

# ---- 日程（試合ID の一覧） ----

def schedule_params(year: int, tab: int, month: int, day: int | None = None) -> dict:
    params = {"year": year, "mon": f"{month:02d}", "event": "", "club": "", "tab": tab, "ha": "", "fb": ""}
    if day:
        params["day"] = f"{day:02d}"
    return params

def game_days(year: int, tab: int, month: int) -> list[int]:
    """その月の、試合がある日の一覧を返す（日程ページの日付スライダーから）"""
    page = fetch("/schedule/", schedule_params(year, tab, month))
    pairs = re.findall(r'class="month font-blg">(\d+)/</span><span class="day font-blg">(\d+)<', page)
    return sorted({int(d) for m, d in pairs if int(m) == month})

def schedule_keys(year: int, tab: int, month: int, day: int) -> list[str]:
    page = fetch("/schedule/", schedule_params(year, tab, month, day))
    return sorted(set(re.findall(r"game_detail/\?ScheduleKey=(\d+)", page)), key=int)

def fetch_season_schedule(year: int, tab: int) -> list[str]:
    """シーズン・区分の全試合の試合ID（ScheduleKey）を返す。過去の日の結果はキャッシュする"""
    today = datetime.datetime.now(JST).date()
    keys = []
    for month in SEASON_MONTHS:
        calendar_year = year if month >= 7 else year + 1
        if datetime.date(calendar_year, month, 1) > today:
            continue
        days = game_days(year, tab, month)
        for day in days:
            date = datetime.date(calendar_year, month, day)
            if date > today:
                continue
            keys += cached(f"schedule/{year}-{tab}/{date}", lambda: schedule_keys(year, tab, month, day),
                           cache=date < today)
        print(f"  {calendar_year}年{month}月: {len(days)} 日、累計 {len(keys)} 試合")
    return sorted(set(keys), key=int)

# ---- 試合（試合情報とボックススコア） ----

def embedded_game_json(page: str) -> dict | None:
    """試合詳細ページに埋め込まれた JSON（試合情報・ボックススコアなど）を取り出す。開始前の試合などで無ければ None"""
    marker = page.find('"PlayByPlays"')
    if marker < 0:
        return None
    start = page.rfind("= {", 0, marker)
    data, _ = json.JSONDecoder().raw_decode(page[start + 2:])
    return data

def fetch_game(key: str) -> dict | None:
    """試合情報と、選手ごとの試合合計のボックススコアを返す。記録が確定していない試合は None"""
    data = embedded_game_json(fetch("/game_detail/", {"ScheduleKey": key, "tab": 2}))
    game = data["Game"] if data else {}
    if not (game.get("GameEndedFlg") and game.get("RecordFixedFlg")):
        return None
    # Category 1 = 選手の行（2・3 はチーム・合計の行）、PeriodCategory 18 = 試合合計（1〜4 はクォーター、15・16 は前後半）
    box = [row for row in data.get("HomeBoxscores", []) + data.get("AwayBoxscores", [])
           if row.get("Category") == 1 and row.get("PeriodCategory") == 18]
    return {"game": game, "box": box}

# ---- 選手詳細・クラブ詳細 ----

def fetch_player(player_id: str) -> dict:
    """選手詳細ページから基本情報を取り出す。ページが無い選手（404）は選手ID だけを返す"""
    try:
        page = fetch("/roster_detail/", {"PlayerID": player_id})
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        print(f"  選手 {player_id} の詳細ページがありません（404）")
        return {"player_id": player_id}
    profile = {}
    for item in re.findall(r'class="rosterDetail-kv-playerProfile-list-item">(.*?)</li>', page, re.S):
        spans = re.findall(r"<span[^>]*>(.*?)</span>", item, re.S)
        if len(spans) >= 2:
            profile[clean(spans[0])] = clean(spans[1])
    name_ja = re.search(r'js-name-ruby-pc">(.*?)</p>', page, re.S)
    first = re.search(r'js-player-first-name">(.*?)</span>', page, re.S)
    last = re.search(r'js-player-last-name">(.*?)</span>', page, re.S)
    birth = re.match(r"(\d+)年(\d+)月(\d+)日", profile.get("生年月日", ""))
    height = re.search(r"([\d.]+)cm", profile.get("身長／体重", ""))
    weight = re.search(r"([\d.]+)kg", profile.get("身長／体重", ""))
    return {
        "player_id": player_id,
        "name_ja": clean(name_ja.group(1)) if name_ja else "",
        "name_en": " ".join(clean(m.group(1)) for m in (first, last) if m),
        "birth_date": "{}-{:02d}-{:02d}".format(*map(int, birth.groups())) if birth else "",
        "height_cm": height.group(1) if height else "",
        "weight_kg": weight.group(1) if weight else "",
        "registered_nationality": profile.get("リーグ登録国籍", ""),
        "birthplace": profile.get("出身地", ""),
        "school": profile.get("出身校", ""),
    }

def fetch_club(team_id: str) -> dict:
    page = fetch("/club_detail/", {"TeamID": team_id})
    info = page[page.rfind("基本情報"):]
    lines = [clean(line) for line in re.split(r"<[^>]+>", info)]
    lines = [line for line in lines if line]

    def after(label: str) -> str:
        return lines[lines.index(label) + 1] if label in lines[:-1] else ""

    return {"team_id": team_id, "official_site": after("公式サイト"), "arena": after("アリーナ名称"),
            "address": after("住所")}

# ---- CSV ----

GAME_COLUMNS = {
    "schedule_key": "ScheduleKey", "convention_key": "ConventionKey", "convention_name": "ConventionNameJ",
    "setu": "Setu", "home_team_id": "HomeTeamID", "away_team_id": "AwayTeamID",
    "home_q1": "HomeTeamScore01", "home_q2": "HomeTeamScore02", "home_q3": "HomeTeamScore03",
    "home_q4": "HomeTeamScore04", "home_score": "HomeTeamScore",
    "away_q1": "AwayTeamScore01", "away_q2": "AwayTeamScore02", "away_q3": "AwayTeamScore03",
    "away_q4": "AwayTeamScore04", "away_score": "AwayTeamScore",
    "periods": "GameCurrentPeriod", "attendance": "Attendance", "stadium_cd": "StadiumCD", "stadium_name": "StadiumNameJ",
    "referee_id": "RefereeID", "sub_referee_id1": "SubRefereeID1", "sub_referee_id2": "SubRefereeID2",
}

BOX_COLUMNS = {
    "schedule_key": "ScheduleKey", "team_id": "TeamID", "player_id": "PlayerID", "number": "PlayerNo",
    "starting": "StartingFlg", "play_time": "PlayTime", "pts": "Point",
    "fgm2": "PT2M", "fga2": "PT2A", "fgm3": "PT3M", "fga3": "PT3A", "ftm": "FTM", "fta": "FTA",
    "oreb": "RB_OFF", "dreb": "RB_DEF", "reb": "RB_TOT", "ast": "AS", "tov": "TO", "stl": "ST", "blk": "BS",
    "blk_received": "BSON", "pf": "FOUL", "fouls_drawn": "FOULON", "fast_break_pts": "PTFB",
    "paint_pts": "PT2IN", "second_chance_pts": "PT2ND", "eff": "EFF", "plus_minus": "PLUSMINUS",
    "efg": "EFG", "ts": "TS", "usg": "USG",
}

def overtime_points(game: dict, side: str) -> int:
    """延長の得点の合計（第5ピリオド以降。延長が無ければ 0）"""
    return sum(game.get(f"{side}TeamScore{period:02d}") or 0 for period in range(5, int(game["GameCurrentPeriod"]) + 1))

def save_csv(name: str, rows: list[dict], columns: list[str]) -> None:
    path = RAW_DIR / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({c: "" if row.get(c) is None else row.get(c) for c in columns} for row in rows)
    print(f"  {len(rows)} 行 → {path.relative_to(Path.cwd())}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-games", type=int, help="シーズンごとに取得する試合数の上限（動作確認用）")
    args = parser.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    club_seasons, rosters, games, box_scores = [], [], [], []
    team_names = {}  # (シーズン, team_id) → 試合データにあるクラブ名
    for year, tab in TARGETS:
        season = season_label(year)
        print(f"== {season}（タブ {tab}）の選手一覧を取得中...")
        roster = cached(f"roster/{year}-{tab}", lambda: fetch_season_roster(year, tab))
        print(f"  リーグ区分: {roster['division']}、クラブ {len(roster['clubs'])}、登録 {len(roster['rosters'])} 件")
        rosters += [{**row, "season": season} for row in roster["rosters"]]

        club_ids = {club["team_id"] for club in roster["clubs"]}

        print(f"== {season} の日程を取得中...")
        keys = fetch_season_schedule(year, tab)[: args.max_games]
        print(f"== {season} の試合 {len(keys)} 件を取得中...")
        for i, key in enumerate(keys, 1):
            result = cached(f"games/{key}", lambda: fetch_game(key))
            if result is None:
                continue
            game = result["game"]
            # オールスター戦・交流大会など、このシーズン・区分のクラブどうしではない試合は除く
            if not {game["HomeTeamID"], game["AwayTeamID"]} <= club_ids:
                continue
            played_at = datetime.datetime.fromtimestamp(int(game["GameDateTime"]), JST)
            games.append({"season": season, "division": roster["division"],
                          "game_date": played_at.date().isoformat(), "game_time": played_at.strftime("%H:%M"),
                          **{col: game.get(src) for col, src in GAME_COLUMNS.items()},
                          "home_ot": overtime_points(game, "Home"), "away_ot": overtime_points(game, "Away")})
            # 先発の印（StartingFlg）は先発でない選手が空なので、0/1 にそろえる
            box_scores += [{col: row.get(src) for col, src in BOX_COLUMNS.items()}
                           | {"starting": int(bool(row.get("StartingFlg")))} for row in result["box"]]
            for side in ("Home", "Away"):
                team_names[(season, game[f"{side}TeamID"])] = {
                    "name_ja": game[f"{side}TeamNameJ"], "name_en": game[f"{side}TeamNameE"],
                    "short_name_en": game[f"{side}TeamShortNameE"]}
            if i % 50 == 0:
                print(f"  {i}/{len(keys)} 試合")

        club_seasons += [{"season": season, "division": roster["division"], **club,
                          **team_names.get((season, club["team_id"]), {})} for club in roster["clubs"]]

    # 選手: 登録選手とボックススコアに出てくる選手
    player_ids = sorted({r["player_id"] for r in rosters} | {b["player_id"] for b in box_scores if b["player_id"]},
                        key=int)
    print(f"== 選手 {len(player_ids)} 人の詳細を取得中...")
    players = []
    for i, player_id in enumerate(player_ids, 1):
        players.append(cached(f"players/{player_id}", lambda: fetch_player(player_id)))
        if i % 50 == 0:
            print(f"  {i}/{len(player_ids)} 人")

    # クラブ: 最新シーズンの名前と、クラブ詳細ページの基本情報
    team_ids = sorted({c["team_id"] for c in club_seasons}, key=int)
    print(f"== クラブ {len(team_ids)} 件の詳細を取得中...")
    clubs = []
    for team_id in team_ids:
        latest = [c for c in club_seasons if c["team_id"] == team_id][-1]
        detail = cached(f"clubs/{team_id}", lambda: fetch_club(team_id))
        clubs.append({**{k: latest.get(k, "") for k in ("name_ja", "name_en", "short_name_ja", "short_name_en")},
                      **detail})

    print("== CSV を保存中...")
    save_csv("clubs", clubs, ["team_id", "name_ja", "name_en", "short_name_ja", "short_name_en",
                              "official_site", "arena", "address"])
    save_csv("club_seasons", club_seasons, ["season", "team_id", "division", "name_ja", "name_en",
                                            "short_name_ja", "short_name_en"])
    save_csv("players", players, ["player_id", "name_ja", "name_en", "birth_date", "height_cm", "weight_kg",
                                  "registered_nationality", "birthplace", "school"])
    save_csv("rosters", rosters, ["season", "team_id", "player_id", "number", "position", "status"])
    columns = list(GAME_COLUMNS)
    columns[columns.index("home_score"):columns.index("home_score")] = ["home_ot"]
    columns[columns.index("away_score"):columns.index("away_score")] = ["away_ot"]
    save_csv("games", games, ["season", "division", "game_date", "game_time", *columns])
    save_csv("box_scores", box_scores, list(BOX_COLUMNS))

if __name__ == "__main__":
    main()
