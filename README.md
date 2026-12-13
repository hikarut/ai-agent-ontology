# B.LEAGUE データ分析エージェント（RDB版 vs オントロジー版）

B.LEAGUE（日本の男子プロバスケットボールリーグ）のデータをもとに、クラブ・選手・試合についての質問に答える AI エージェントです。
「オントロジーを使うと、AI エージェントの回答がどう良くなるか」を実データで検証するためのプロジェクトです。

同じ LLM・同じ仕組み（ツールを呼びながら答える）で、**渡す知識だけを変えた3種類のエージェント** を比べます。

| エージェント | 渡す知識 | 使えるツール |
| --- | --- | --- |
| **RDB版**（`rdb`） | SQLite のテーブル定義（コメント付き）だけ | `run_sql` |
| **RDB版+定義書**（`rdb_docs`） | RDB版に、オントロジーの定義書（指標・ルール・呼び名）を文章にして足したもの。比較用 | `run_sql` |
| **オントロジー版**（`ontology`） | テーブル定義 + オントロジーの概要（概念・関係・指標とルールの名前）。中身はツールで必要な分だけ引く | `run_sql`・`resolve`・`definition`・`run_cypher` |

オントロジー版のツール:

| ツール | 内容 |
| --- | --- |
| `resolve` | 呼び名（略称・旧名・愛称・表記揺れ・「昨シーズン」など）から、クラブ・選手・出身校・シーズンなどを特定する |
| `definition` | 指標やルール（勝率・出場試合数・ダブルダブル・移籍など）の定義と、SQL / Cypher のひな形を返す |
| `run_cypher` | Neo4j のナレッジグラフに読み取り専用の Cypher を実行する（所属・移籍・出身校・ユースチームなどの関係をたどる） |
| `run_sql` | SQLite に読み取り専用の SQL を実行する（数値の集計） |

## オントロジーで何が良くなるか（検証したいこと）

| 観点 | RDB版で起きがちなこと | オントロジー版の仕組み |
| --- | --- | --- |
| **回答の質** | 「出場試合」に出場しなかった試合（DNP）まで数える、「ブレックス」「サンロッカーズ渋谷」が見つからない、ダブルダブルの条件が毎回変わる | 定義書で言葉の意味を固定し、呼び名の辞書で名前を確実に特定する |
| **再現性** | 同じ質問でも、解釈しだいで答えが変わる | 定義とひな形に従うので、答えがそろいやすい |
| **説明可能性** | どういう条件で集計したかが回答ごとにばらばら | どの定義に従ったかを回答に書ける |
| **時間・トークン** | クラブの ID を探す・大会の種類を確かめる、などの下調べの SQL が増える。SQL を1回実行するごとに Claude を1回呼び、プロンプト全体を送り直す | 下調べが不要になれば、Claude を呼ぶ回数が減る。定義は必要な分だけ引くので、プロンプトも大きくなりすぎない |

「RDB版+定義書」と比べると、**定義の内容そのもの** の効果と、**オントロジーとして構造化して必要な分だけ引く** ことの効果を切り分けられます。
効果は `evaluation/evaluate.py` で、正解率・再現性・Claude の呼び出し回数・トークン数・回答時間を測って確かめます。

## 技術スタック

| 役割 | 技術 |
| --- | --- |
| バックエンド | FastAPI（Python） |
| フロントエンド | Vite + React + TypeScript + Tailwind CSS + Phosphor Icons + react-markdown |
| データベース | SQLite（数値の集計） |
| ナレッジグラフ | Neo4j（呼び名・関係・定義） |
| エージェント | LangChain（`langchain-anthropic`）のツール呼び出し |
| AI モデル | Anthropic Claude（`.env` の `ANTHROPIC_MODEL` で指定） |

## 全体の流れ

バックエンドは、役割ごとに3つのフォルダに分かれています。

| フォルダ | 役割 | いつ使うか |
| --- | --- | --- |
| `data/` | B.LEAGUE のデータを CSV にまとめて SQLite に登録し、オントロジーの定義書から Neo4j にナレッジグラフを作る | 最初に1回（データや定義書を更新する時も） |
| `services/` | SQLite・Neo4j の検索とエージェント本体。API と精度評価の両方から使う | API の起動中ずっと |
| `evaluation/` | 質問セットでエージェントの精度とコストを比べる | 精度を確かめたい時 |

```
【1. データ準備】 data/
  bleague/make_csv.py ──▶ data/bleague/raw/*.csv（git 管理外）
                                │
  rdb/create_sqlite.py ◀────────┘
        │
        ▼
  SQLite (data/rdb/bleague.db) ──┐
                                 ├─▶ graphdb/build_graphdb.py ──▶ Neo4j（ナレッジグラフ）
  ontology/*.yaml（定義書） ──────┘

【2. エージェント】 services/
  rdb.py（SQLite を読む）      ─┐
  ontology.py（Neo4j と定義書）─┴─▶ agent.py（rdb / rdb_docs / ontology の3種類。LangChain + Claude）

【3. 利用】
  main.py (FastAPI) ──▶ frontend (React)   … RDB版とオントロジー版に同じ質問をして比べる・定義書とデータの確認
  evaluation/evaluate.py                   … 質問セットで3種類を比べる
```

## ディレクトリ構成

```
.
├── README.md
├── backend/
│   ├── main.py                # FastAPI（API サーバー）のエントリーポイント
│   ├── requirements.txt       # Python の依存パッケージ
│   ├── .env.example           # 環境変数のサンプル（.env にコピーして使う）
│   ├── data/                      # 1. データ準備
│   │   ├── bleague/               #   ── B.LEAGUE のデータ（CSV）の作成
│   │   │   ├── make_csv.py        #      クラブ・選手・試合・ボックススコアの CSV を作成
│   │   │   └── raw/               #      CSV と作業用のキャッシュ（git 管理外）
│   │   ├── rdb/                   #   ── RDB（SQLite）
│   │   │   ├── schema.sql         #      テーブル定義（テーブル構成の正式な定義。コメントはエージェントにも渡す）
│   │   │   ├── create_sqlite.py   #      CSV を SQLite に登録
│   │   │   └── bleague.db         #      create_sqlite.py で作られる SQLite のファイル（git 管理外）
│   │   ├── ontology/              #   ── オントロジーの定義書
│   │   │   ├── bleague_ontology.yaml  # 概念（クラス）と関係（リレーション）、SQLite との対応
│   │   │   ├── vocabulary.yaml        # 呼び名の辞書（クラブの愛称・リーグ区分・出身校や国の表記揺れ・ユースチーム）
│   │   │   ├── metrics.yaml           # 指標とルールの定義、SQL / Cypher のひな形、指定がないときの解釈
│   │   │   └── knowledge.py           # 上の3つの YAML を読み込み、書き間違いをチェックする
│   │   └── graphdb/               #   ── ナレッジグラフ（Neo4j）
│   │       └── build_graphdb.py   #      SQLite のデータと定義書から Neo4j にグラフを作る
│   ├── services/              # 2. API と精度評価から使う処理
│   │   ├── rdb.py             #   SQLite からデータを取得する関数（読み取り専用の SQL 実行など）
│   │   ├── ontology.py        #   Neo4j と定義書を参照する関数（resolve・definition・読み取り専用の Cypher 実行）
│   │   └── agent.py           #   3種類のエージェント（LangChain）
│   └── evaluation/            # 3. 精度検証
│       ├── questions.yaml     #   評価用の質問と、正解を求める SQL
│       ├── evaluate.py        #   3種類のエージェントの精度とコストを比べるスクリプト
│       └── results/           #   評価結果の詳細（JSON。git 管理外）
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.ts     # Tailwind の設定と、/api をバックエンドへ転送する設定
    └── src/
        ├── main.tsx
        ├── index.css      # Tailwind の読み込み、フォント、回答（Markdown）の見た目
        ├── api.ts         # バックエンドとの通信・型定義
        ├── App.tsx        # 画面全体のレイアウト（サイドメニュー＋メイン）とページの切り替え
        ├── pages/
        │   ├── ChatPage.tsx       # 「エージェントに質問」ページ（RDB版とオントロジー版を並べて比べる）
        │   ├── RdbPage.tsx        # 「RDB（SQLite）」ページ（テーブルの定義と中身・RDB版エージェントへの入力）
        │   └── OntologyPage.tsx   # 「オントロジー（Neo4j）」ページ（ナレッジグラフ・定義書・オントロジー版エージェントへの入力）
        └── components/
            ├── Sidebar.tsx        # 左のサイドメニュー（ページの切り替え・収録データの範囲）
            ├── Card.tsx           # 見出し付きのカード
            ├── Tabs.tsx           # ページ内のタブ
            ├── ResultTable.tsx    # SQL・ツールの結果の表
            ├── ToolSteps.tsx      # エージェントが呼んだツールと結果（折りたたみ）
            ├── GraphView.tsx      # ナレッジグラフを SVG で描く（ライブラリ不使用）
            └── PromptPanel.tsx    # エージェントに渡しているシステムプロンプトと、その説明
```

## データ

### 収録範囲

データ（CSV・SQLite）は個人の検証用のため、リポジトリには含めていません。

| シーズン | リーグ区分 | 内容 |
| --- | --- | --- |
| 2025-26 | B1 | リーグ戦（全780試合）+ チャンピオンシップ |
| 2026-27 | B.PREMIER | リーグ戦（CSV を作成した日までの試合） |

> 2026-27 シーズンからリーグ構造が変わり、B1 は B.PREMIER になりました。

### SQLite（RDB）

テーブルの正式な定義は [`backend/data/rdb/schema.sql`](backend/data/rdb/schema.sql) です（各カラムの意味もコメントで書いています）。
このコメント付きの定義は、そのままエージェントのプロンプトにも渡しています。

| テーブル | 内容 | 主キー |
| --- | --- | --- |
| clubs | クラブ（名称・アリーナ・クラブの公式サイト）。名称は最新シーズンのもの | team_id |
| club_seasons | シーズンごとのクラブのリーグ区分と名称（例: サンロッカーズ渋谷 → 東京サンロッカーズ） | season, team_id |
| players | 選手（生年月日・身長・体重・登録国籍・出身地・出身校） | player_id |
| rosters | シーズンごとの選手の所属（背番号・ポジション・在籍中／退団済） | season, team_id, player_id |
| games | 試合（日時・大会・ホーム／アウェー・クォーターごとの得点・延長・入場者数・会場・審判） | schedule_key |
| box_scores | 選手ごとの1試合の成績（出場時間・得点・シュート・リバウンド・アシストなど） | schedule_key, player_id |

```
clubs ─┬─< club_seasons
       ├─< rosters >── players
       ├─< games (home_team_id / away_team_id)
       └─< box_scores >── players
                 └──── games
```

### オントロジー（定義書）

[`backend/data/ontology/`](backend/data/ontology/) の3つの YAML が、オントロジーの正式な定義です。

| 定義書 | 内容 | 例 |
| --- | --- | --- |
| `bleague_ontology.yaml` | 概念（クラブ・シーズン・リーグ区分・選手・出身校など）と関係、SQLite のどこに当たるか | クラブは team_id で特定し、名称はシーズンごとに club_seasons にある |
| `vocabulary.yaml` | データだけではわからない呼び名（手で書く） | 「ブレックス」= 宇都宮ブレックス、「アリゾナ大」= アリゾナ大学（アリゾナ州立大学とは別）、B1 → B.PREMIER |
| `metrics.yaml` | 指標とルールの定義と SQL / Cypher のひな形、指定がないときの解釈 | 出場試合 = `play_seconds > 0`、ダブルダブル = 5項目のうち2つが10以上、成績はリーグ戦だけが標準 |

### Neo4j（ナレッジグラフ）

数値の集計は SQLite に任せ、Neo4j には **呼び名・つながり・定義** を登録します。

```
(Club) -[:KNOWN_AS {season, kind}]->  (Name)          … 正式名称・略称・英語名・旧名・愛称
(Player|School|Season|Division|Country|Prefecture|Metric|Rule) -[:KNOWN_AS]-> (Name)
(Club) -[:COMPETED_IN {season}]->     (Division) -[:SUCCEEDED_BY]-> (Division)     … B1 → B.PREMIER
(Club) -[:BASED_IN]->                 (Prefecture)
(Player) -[:PLAYED_FOR {season, number, position, status}]-> (Club)
(Player) -[:TRANSFERRED_TO {season, from_team_id}]->         (Club)   … ルール「移籍」を当てはめた結果
(Player) -[:GRADUATED_FROM]->         (School) -[:YOUTH_TEAM_OF]-> (Club)
(Player) -[:HAS_NATIONALITY]->        (Country)
(Player) -[:BORN_IN]->                (Prefecture|Country)
(Division|Competition) -[:HELD_IN]->  (Season)
```

呼び名は、全角・半角、空白、「・」「-」の違いを無視して比べます（例: 「佐賀バル―ナーズU18」の「―」も「ー」として扱う）。

## セットアップと起動手順

### 0. 必要なもの

- Python 3.11 以上
- Node.js 20 以上
- Docker（Neo4j の起動に使用）
- Anthropic の API キー

### 1. Neo4j を起動する（Docker）

```bash
docker run -d --name neo4j-twin \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/password \
  neo4j:5
```

起動後、ブラウザで http://localhost:7474 を開くと Neo4j Browser が使えます（ユーザー `neo4j` / パスワード `password`）。
2回目以降は `docker start neo4j-twin` で起動できます。

### 2. バックエンドの準備

```bash
cd backend

# 仮想環境を作って依存パッケージをインストール
python -m venv .venv
source .venv/bin/activate        # Windows の場合: .venv\Scripts\activate
pip install -r requirements.txt

# 環境変数を設定（.env を開いて ANTHROPIC_API_KEY を書き換える。ANTHROPIC_MODEL も必須）
cp .env.example .env

# B.LEAGUE のデータの CSV を作成 → data/bleague/raw/*.csv ができる（初回は1〜2時間かかる）
python -m data.bleague.make_csv

# CSV を SQLite に登録 → data/rdb/bleague.db ができる
python -m data.rdb.create_sqlite

# SQLite のデータと定義書から Neo4j にナレッジグラフを作る
python -m data.graphdb.build_graphdb

# API サーバーを起動
uvicorn main:app --reload

# 必要なパッケージがインストール済みの場合は以下コマンドだけで起動
source .venv/bin/activate && uvicorn main:app --reload
```

> Python のコマンドは、すべて `backend/` ディレクトリで実行します。
> `python -m data.rdb.create_sqlite` は「`data/rdb/create_sqlite.py` を実行する」という意味です（フォルダの区切り `/` を `.` で書きます）。
> `-m` を付けて実行すると、`data/` や `services/` のファイルどうしを `from services import rdb` のように読み込めます。

**データを最新にするとき**: 途中の結果は `data/bleague/raw/cache/` に保存しているので、もう一度 `make_csv` を実行すると新しい試合の分だけを追加します。
選手の登録はシーズン単位で保存しているため、登録の変更も反映したいときは `data/bleague/raw/cache/roster/` を消してから実行してください。
その後 `create_sqlite` → `build_graphdb` の順に実行すると、SQLite と Neo4j が作り直されます。

http://localhost:8000/docs を開くと API を試せます。

| API | 内容 |
| --- | --- |
| `GET /api/seasons` | 収録しているシーズンと試合数 |
| `GET /api/tables` | テーブルの一覧（説明・カラム・行数） |
| `GET /api/tables/{table}` | テーブルの中身（`limit` / `offset` で範囲を指定） |
| `GET /api/ontology` | オントロジーの定義書の中身と、ナレッジグラフの件数 |
| `GET /api/ontology/search?name=...` | 呼び名で探し、候補・`resolve` ツールの結果・最初の候補を中心にしたグラフを返す |
| `GET /api/ontology/neighborhood?element_id=...` | ノードと、そのノードに直接つながるノード・関係（グラフ表示用） |
| `GET /api/agent-prompt/{agent_type}` | エージェントに渡しているシステムプロンプト（`rdb` / `rdb_docs` / `ontology`） |
| `POST /api/chat` | エージェントに質問する（`agent_type` と会話履歴を渡す。返答・呼んだツールの記録・かかった回数とトークンと時間が返る。Claude API を呼ぶ） |

### 3. フロントエンドの起動

別のターミナルで実行します。

```bash
cd frontend
npm install
npm run dev
```

http://localhost:5173 を開きます。左のサイドメニューでページを切り替えます。

- **エージェントに質問**: 同じ質問を RDB版とオントロジー版に送り、回答を左右に並べて表示します。回答の下に、かかった時間・Claude を呼んだ回数・トークン数が出ます。「呼んだツール」を開くと、どのツールをどんな入力で呼び、どんな結果を得たかを確認できます
- **RDB（SQLite）**: RDB版エージェントが使うデータ。タブで切り替えます
  - **テーブル**: テーブルの一覧・カラムの定義・中身
  - **RDB版エージェントへの入力**: システムプロンプト。全テーブルの定義をまとめて埋め込むので、テーブルの選択や質問によらず共通です
- **オントロジー（Neo4j）**: オントロジー版エージェントが使う知識。RDB ページと対になる構成で、タブで切り替えます
  - **ナレッジグラフ**: ノードとリレーションの件数、スキーマ図（概念どうしのつながり）、探索（呼び名で探したノードのまわりをグラフで表示。ノードをクリックするとそのノードを中心に描き直す。`resolve` ツールが返す結果も確認できる）
  - **定義書**: 概念・関係・指標とルール・指定がないときの解釈
  - **オントロジー版エージェントへの入力**: システムプロンプト。質問によらず共通で、指標とルールの中身はツールで必要な分だけ引きます

### 4. 精度とコストを比べる

```bash
cd backend
python -m evaluation.evaluate                          # 全問 × 3種類のエージェント
python -m evaluation.evaluate --agents rdb ontology    # エージェントを指定
python -m evaluation.evaluate --ids A1 B4              # 質問を指定
python -m evaluation.evaluate --runs 3                 # 同じ質問を3回ずつ聞き、再現性も見る
python -m evaluation.evaluate --show                   # エージェントの回答文も表示
```

[`evaluation/questions.yaml`](backend/evaluation/questions.yaml) の質問（17問）を各エージェントに答えさせ、`answer_sql` で求めた正解の値が回答に含まれているかで判定します。
正解は値ではなく SQL で書いているので、データを取り直しても正解が自動で変わります。
質問は、オントロジーが効きそうな観点で4種類に分けています。

| 種類 | 内容 | 例 |
| --- | --- | --- |
| A: 指標の定義 | 勝率・出場試合数など、言葉の定義が必要 | 1試合平均の出場時間が最も長い選手は？（10試合以上出場） |
| B: 名前の揺れ・変化 | 略称・愛称・シーズンでのクラブ名の変更・表記揺れ | ブレックスの今シーズンの勝敗は？／アリゾナ大学出身の選手は何人？ |
| C: 複数の関係をたどる | 選手 → 所属 → クラブ、出身校 → ユースチーム など | 所属クラブ自身のユースチーム出身の選手は何人？ |
| D: ルールの推論 | 延長戦・ダブルダブル・逆転勝ち・地元出身など、データにない概念を条件から判定 | 本拠地と同じ都道府県出身の選手が最も多いクラブは？ |

エージェントごとに、次の指標を出します。詳細（各回答の文章・呼んだツール）は `evaluation/results/` に JSON で保存します。

| 指標 | 意味 |
| --- | --- |
| 種類別の正解数・正解率 | 回答の質 |
| 再現性（`--runs 2` 以上） | 同じ質問を繰り返したとき、正解・不正解が毎回同じだった質問の割合 |
| Claude 呼び出し | 1回答あたりに Claude を呼んだ回数（ツールの往復の回数 + 1） |
| 入力・出力トークン | 1回答あたりのトークン数（コスト） |
| 回答時間 | 1回答あたりの時間（レスポンスタイム） |

> 1回答あたり Claude API を数回呼び出します。全問 × 3種類 × 1回で約50回答です。料金に注意してください。

## オントロジーを Neo4j Browser で見る

http://localhost:7474 で次の Cypher を実行すると、グラフを確認できます。

```cypher
// 東京サンロッカーズの呼び名（旧名・略称・愛称）
MATCH (c:Club {team_id: 726})-[k:KNOWN_AS]->(n:Name)
RETURN c, k, n
```

```cypher
// 2026-27シーズンに移籍してきた選手が多いクラブ
MATCH (p:Player)-[:TRANSFERRED_TO {season: '2026-27'}]->(c:Club)
RETURN c.name AS club, count(p) AS players ORDER BY players DESC
```

```cypher
// クラブのユースチーム出身の選手と、いま所属しているクラブ
MATCH (p:Player)-[:GRADUATED_FROM]->(s:School)-[:YOUTH_TEAM_OF]->(youth:Club)
MATCH (p)-[:PLAYED_FOR {season: '2026-27', status: '在籍中'}]->(c:Club)
RETURN p, s, youth, c
```

## カスタマイズのヒント

- **モデルの変更**: `.env` の `ANTHROPIC_MODEL` を変更（例: `claude-sonnet-5-5` にすると安く速くなる）
- **エージェントへの指示を変える**: `services/agent.py` の `COMMON_PROMPT` / `RDB_STEPS` / `ONTOLOGY_STEPS` を編集
- **カラムの説明を変える**: `data/rdb/schema.sql` のコメントを編集し、`python -m data.rdb.create_sqlite` を再実行（エージェントにもそのまま渡る）
- **呼び名・指標・ルールを増やす**: `data/ontology/vocabulary.yaml`・`metrics.yaml` を編集し、`python -m data.graphdb.build_graphdb` を再実行（存在しない概念の参照や呼び名の重複があるとエラーで教えてくれます）
- **評価の質問を増やす**: `evaluation/questions.yaml` に質問と `answer_sql` を追加
