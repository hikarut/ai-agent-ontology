-- SQLite のテーブル定義（このファイルがテーブル構成の正式な定義です）
-- data/rdb/create_sqlite.py の実行時に読み込まれ、テーブルを作り直します。
-- 各行の「--」以降のコメントは、エージェントにもスキーマの説明として渡します。

DROP TABLE IF EXISTS box_scores;
DROP TABLE IF EXISTS games;
DROP TABLE IF EXISTS rosters;
DROP TABLE IF EXISTS players;
DROP TABLE IF EXISTS club_seasons;
DROP TABLE IF EXISTS clubs;

-- クラブ（名称は最新シーズンのもの）
CREATE TABLE clubs (
    team_id       INTEGER PRIMARY KEY, -- クラブID（クラブ名が変わっても同じID）
    name_ja       TEXT,                -- 正式名称（例: 宇都宮ブレックス）
    name_en       TEXT,                -- 英語名称（例: UTSUNOMIYA BREX）
    short_name_ja TEXT,                -- 略称（例: 宇都宮）
    short_name_en TEXT,                -- 英語略称（例: UTSUNOMIYA）
    official_site TEXT,                -- 公式サイトの URL
    arena         TEXT,                -- ホームアリーナ名
    address       TEXT                 -- ホームアリーナの住所
);

-- シーズンごとのクラブの所属リーグ区分と名称（シーズンによって名称が変わることがある）
CREATE TABLE club_seasons (
    season        TEXT,                                 -- シーズン（例: 2025-26）
    team_id       INTEGER REFERENCES clubs(team_id),    -- クラブID
    division      TEXT,                                 -- リーグ区分（2025-26: B1、2026-27: B.PREMIER）
    name_ja       TEXT,                                 -- そのシーズンの正式名称
    name_en       TEXT,                                 -- そのシーズンの英語名称
    short_name_ja TEXT,                                 -- そのシーズンの略称
    short_name_en TEXT,                                 -- そのシーズンの英語略称
    PRIMARY KEY (season, team_id)
);

-- 選手
CREATE TABLE players (
    player_id              INTEGER PRIMARY KEY, -- 選手ID
    name_ja                TEXT,                -- 氏名（例: 比江島 慎）
    name_en                TEXT,                -- 英語表記の氏名
    birth_date             TEXT,                -- 生年月日（YYYY-MM-DD）
    height_cm              INTEGER,             -- 身長（cm）
    weight_kg              INTEGER,             -- 体重（kg）
    registered_nationality TEXT,                -- リーグ登録国籍（例: 日本、アメリカ合衆国）
    birthplace             TEXT,                -- 出身地（都道府県や国）
    school                 TEXT                 -- 出身校
);

-- シーズンごとの選手の所属（ロスター）
CREATE TABLE rosters (
    season    TEXT,                                 -- シーズン（例: 2025-26）
    team_id   INTEGER REFERENCES clubs(team_id),    -- クラブID
    player_id INTEGER REFERENCES players(player_id),-- 選手ID
    number    TEXT,                                 -- 背番号
    position  TEXT,                                 -- ポジション（PG / SG / SF / PF / C。複数は「PG/SG」のように区切る）
    status    TEXT,                                 -- 在籍状況（在籍中 / 退団済）
    PRIMARY KEY (season, team_id, player_id)
);

-- 試合（終了して記録が確定した試合のみ）
CREATE TABLE games (
    schedule_key    INTEGER PRIMARY KEY,                -- 試合ID
    season          TEXT,                               -- シーズン（例: 2025-26）
    division        TEXT,                               -- リーグ区分（B1 / B.PREMIER）
    game_date       TEXT,                               -- 試合日（YYYY-MM-DD）
    game_time       TEXT,                               -- 試合開始時刻（HH:MM、日本時間）
    convention_key  INTEGER,                            -- 大会ID
    convention_name TEXT,                               -- 大会名（例: りそなグループ B.LEAGUE 2025-26 B1リーグ戦、りそなグループ B.LEAGUE CHAMPIONSHIP 2025-26）
    setu            INTEGER,                            -- 節
    home_team_id    INTEGER REFERENCES clubs(team_id),  -- ホームのクラブID
    away_team_id    INTEGER REFERENCES clubs(team_id),  -- アウェーのクラブID
    home_q1         INTEGER,                            -- ホームの第1クォーターの得点
    home_q2         INTEGER,                            -- ホームの第2クォーターの得点
    home_q3         INTEGER,                            -- ホームの第3クォーターの得点
    home_q4         INTEGER,                            -- ホームの第4クォーターの得点
    home_ot         INTEGER,                            -- ホームの延長の得点（延長がなければ 0）
    home_score      INTEGER,                            -- ホームの最終得点
    away_q1         INTEGER,                            -- アウェーの第1クォーターの得点
    away_q2         INTEGER,                            -- アウェーの第2クォーターの得点
    away_q3         INTEGER,                            -- アウェーの第3クォーターの得点
    away_q4         INTEGER,                            -- アウェーの第4クォーターの得点
    away_ot         INTEGER,                            -- アウェーの延長の得点（延長がなければ 0）
    away_score      INTEGER,                            -- アウェーの最終得点
    periods         INTEGER,                            -- 実施したピリオド数（4 = 延長なし、5 以上 = 延長あり）
    attendance      INTEGER,                            -- 入場者数
    stadium_cd      INTEGER,                            -- 会場ID
    stadium_name    TEXT,                               -- 会場名
    referee_id      INTEGER,                            -- 主審の審判ID
    sub_referee_id1 INTEGER,                            -- 副審1の審判ID
    sub_referee_id2 INTEGER                             -- 副審2の審判ID
);

-- 選手ごとの試合成績（ボックススコア。ベンチ入りした選手の1試合分の合計）
CREATE TABLE box_scores (
    schedule_key      INTEGER REFERENCES games(schedule_key),  -- 試合ID
    team_id           INTEGER REFERENCES clubs(team_id),       -- この試合で所属していたクラブID
    player_id         INTEGER REFERENCES players(player_id),   -- 選手ID
    number            TEXT,                                    -- 背番号
    starting          INTEGER,                                 -- 先発出場（1 = 先発、0 = 控え）
    play_time         TEXT,                                    -- 出場時間（MM:SS。ベンチ入りしたが出場しなかった場合は DNP）
    play_seconds      INTEGER,                                 -- 出場時間（秒）
    pts               INTEGER,                                 -- 得点
    fgm2              INTEGER,                                 -- 2ポイントシュート成功数
    fga2              INTEGER,                                 -- 2ポイントシュート試投数
    fgm3              INTEGER,                                 -- 3ポイントシュート成功数
    fga3              INTEGER,                                 -- 3ポイントシュート試投数
    ftm               INTEGER,                                 -- フリースロー成功数
    fta               INTEGER,                                 -- フリースロー試投数
    oreb              INTEGER,                                 -- オフェンスリバウンド
    dreb              INTEGER,                                 -- ディフェンスリバウンド
    reb               INTEGER,                                 -- リバウンド合計
    ast               INTEGER,                                 -- アシスト
    tov               INTEGER,                                 -- ターンオーバー
    stl               INTEGER,                                 -- スティール
    blk               INTEGER,                                 -- ブロック
    blk_received      INTEGER,                                 -- ブロックされた回数
    pf                INTEGER,                                 -- ファウル
    fouls_drawn       INTEGER,                                 -- 受けたファウル
    fast_break_pts    INTEGER,                                 -- 速攻での得点
    paint_pts         INTEGER,                                 -- ペイントエリア内での得点
    second_chance_pts INTEGER,                                 -- セカンドチャンスでの得点
    eff               INTEGER,                                 -- 貢献度（EFF）
    plus_minus        INTEGER,                                 -- 出場中の得失点差（+/-）
    efg               REAL,                                    -- eFG%（0〜1）
    ts                REAL,                                    -- TS%（0〜1）
    usg               REAL,                                    -- USG%（% 表記。出場時間が短いと極端な値になる）
    PRIMARY KEY (schedule_key, player_id)
);
