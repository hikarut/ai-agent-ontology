# B.LEAGUE データ分析エージェント（RDB版 → オントロジー版）

B.LEAGUE（日本の男子プロバスケットボールリーグ）の公式サイトのデータをもとに、クラブ・選手・試合についての質問に答える AI エージェントです。
「オントロジーを使うと、AI エージェントの回答がどう良くなるか」を実データで検証するためのプロジェクトで、まずは **RDB版** を実装しています。

| エージェント | データの渡し方 | 状況 |
| --- | --- | --- |
| **RDB版** | SQLite のテーブル定義（コメント付き）をプロンプトに渡し、エージェントが自分で SQL を書いて検索する（Text-to-SQL） | 実装済み |
| **オントロジー版** | クラブ・選手・試合の関係や、指標・用語の定義をオントロジーとして渡す | これから |

## 技術スタック

| 役割 | 技術 |
| --- | --- |
| バックエンド | FastAPI（Python） |
| フロントエンド | Vite + React + TypeScript + Tailwind CSS + Phosphor Icons + react-markdown |
| データベース | SQLite |
| エージェント | LangChain（`langchain-anthropic`）のツール呼び出し |
| AI モデル | Anthropic Claude（`.env` の `ANTHROPIC_MODEL` で指定） |

## 全体の流れ

バックエンドは、役割ごとに3つのフォルダに分かれています。

| フォルダ | 役割 | いつ使うか |
| --- | --- | --- |
| `data/` | B.LEAGUE 公式サイトからデータを取得して CSV にし、SQLite に登録する | 最初に1回（データを更新する時も） |
| `services/` | データの取得とエージェント本体。API と精度評価の両方から使う | API の起動中ずっと |
| `evaluation/` | 質問セットでエージェントの精度を測る | 精度を確かめたい時 |

```
【1. データ準備】 data/
  bleague/scrape_bleague.py ──▶ data/bleague/raw/*.csv（B.LEAGUE 公式サイトから取得。git 管理外）
                                      │
  rdb/create_sqlite.py      ◀─────────┘
        │
        ▼
  SQLite (data/rdb/bleague.db)

【2. エージェント】 services/
  rdb.py（SQLite を読む） ──▶ agent.py（LangChain + Claude。run_sql ツールで SQL を実行しながら答える）

【3. 利用】
  main.py (FastAPI) ──▶ frontend (React)   … 画面からエージェントに質問・順位表・データ確認
  evaluation/evaluate.py                   … 質問セットで精度を測る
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
│   │   ├── bleague/               #   ── B.LEAGUE 公式サイトからの取得
│   │   │   ├── scrape_bleague.py  #      クラブ・選手・試合・ボックススコアを取得して CSV に保存
│   │   │   └── raw/               #      取得した CSV と、取得したページのキャッシュ（git 管理外）
│   │   └── rdb/                   #   ── RDB（SQLite）
│   │       ├── schema.sql         #      テーブル定義（テーブル構成の正式な定義。コメントはエージェントにも渡す）
│   │       ├── create_sqlite.py   #      CSV を SQLite に登録
│   │       └── bleague.db         #      create_sqlite.py で作られる SQLite のファイル（git 管理外）
│   ├── services/              # 2. API と精度評価から使う処理
│   │   ├── rdb.py             #   SQLite からデータを取得する関数（読み取り専用の SQL 実行・順位表など）
│   │   └── agent.py           #   B.LEAGUE の質問に答えるエージェント（LangChain）
│   └── evaluation/            # 3. 精度検証
│       ├── questions.yaml     #   評価用の質問と、正解を求める SQL
│       └── evaluate.py        #   精度評価スクリプト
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
        │   ├── ChatPage.tsx       # 「エージェントに質問」ページ
        │   ├── StandingsPage.tsx  # 「順位表」ページ
        │   └── DataPage.tsx       # 「データ確認」ページ（テーブルの定義と中身・エージェントへの入力）
        └── components/
            ├── Sidebar.tsx        # 左のサイドメニュー（ページの切り替え・収録データの範囲）
            ├── Card.tsx           # 見出し付きのカード
            ├── ResultTable.tsx    # SQL の結果の表
            └── SqlSteps.tsx       # エージェントが実行した SQL と結果（折りたたみ）
```

## データ

### 取得元と注意事項

データは [B.LEAGUE 公式サイト](https://www.bleague.jp/) から取得しています。
サイトの利用規約で無断の複製・転載が禁止されているため、**取得したデータ（CSV・SQLite）はリポジトリに含めず、個人の検証にだけ使います**。
取得時はサイトに負担をかけないよう、リクエストの間隔を3秒以上あけています。

| シーズン | リーグ区分 | 内容 |
| --- | --- | --- |
| 2025-26 | B1 | リーグ戦（全780試合）+ チャンピオンシップ |
| 2026-27 | B.PREMIER | リーグ戦（取得した日までの試合） |

> 2026-27 シーズンからリーグ構造が変わり、B1 は B.PREMIER になりました。

### SQLite（RDB）

テーブルの正式な定義は [`backend/data/rdb/schema.sql`](backend/data/rdb/schema.sql) です（各カラムの意味もコメントで書いています）。
このコメント付きの定義は、そのままエージェントのプロンプトにも渡しています。

| テーブル | 内容 | 主キー |
| --- | --- | --- |
| clubs | クラブ（名称・アリーナ・公式サイト）。名称は最新シーズンのもの | team_id |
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

## セットアップと起動手順

### 0. 必要なもの

- Python 3.11 以上
- Node.js 20 以上
- Anthropic の API キー

### 1. バックエンドの準備

```bash
cd backend

# 仮想環境を作って依存パッケージをインストール
python -m venv .venv
source .venv/bin/activate        # Windows の場合: .venv\Scripts\activate
pip install -r requirements.txt

# 環境変数を設定（.env を開いて ANTHROPIC_API_KEY を書き換える。ANTHROPIC_MODEL も必須）
cp .env.example .env

# B.LEAGUE 公式サイトからデータを取得 → data/bleague/raw/*.csv ができる（初回は1〜2時間かかる）
python -m data.bleague.scrape_bleague

# CSV を SQLite に登録 → data/rdb/bleague.db ができる
python -m data.rdb.create_sqlite

# API サーバーを起動
uvicorn main:app --reload

# 必要なパッケージがインストール済みの場合は以下コマンドだけで起動
source .venv/bin/activate && uvicorn main:app --reload
```

> Python のコマンドは、すべて `backend/` ディレクトリで実行します。
> `python -m data.rdb.create_sqlite` は「`data/rdb/create_sqlite.py` を実行する」という意味です（フォルダの区切り `/` を `.` で書きます）。
> `-m` を付けて実行すると、`data/` や `services/` のファイルどうしを `from services import rdb` のように読み込めます。

**データを最新にするとき**: 取得したページは `data/bleague/raw/cache/` に保存しているので、もう一度 `scrape_bleague` を実行すると新しい試合だけを取得します。
選手の登録はシーズン単位で保存しているため、登録の変更も反映したいときは `data/bleague/raw/cache/roster/` を消してから実行してください。
その後 `create_sqlite` を実行すると、SQLite が作り直されます。

http://localhost:8000/docs を開くと API を試せます。

| API | 内容 |
| --- | --- |
| `GET /api/seasons` | 収録しているシーズンと試合数 |
| `GET /api/standings/{season}` | リーグ戦の順位表（例: `/api/standings/2025-26`） |
| `GET /api/tables` | テーブルの一覧（説明・カラム・行数） |
| `GET /api/tables/{table}` | テーブルの中身（`limit` / `offset` で範囲を指定） |
| `GET /api/agent-prompt` | エージェントに渡しているシステムプロンプト |
| `POST /api/chat` | エージェントに質問する（会話履歴を渡す。返答と、実行した SQL の記録が返る。Claude API を呼ぶ） |

### 2. フロントエンドの起動

別のターミナルで実行します。

```bash
cd frontend
npm install
npm run dev
```

http://localhost:5173 を開きます。左のサイドメニューでページを切り替えます。

- **エージェントに質問**: 質問を送ると、エージェントが SQL を実行しながら答えます。回答の下の「実行した SQL」を開くと、どんな SQL でどんな結果を得たかを確認できます
- **順位表**: シーズンごとのリーグ戦の順位。エージェントの回答の答え合わせに使えます
- **データ確認**: SQLite のテーブルの定義と中身、エージェントに渡しているシステムプロンプト

### 3. 精度を測る

```bash
cd backend
python -m evaluation.evaluate              # 全問を評価
python -m evaluation.evaluate --ids A1 D2  # 指定した質問だけ評価
python -m evaluation.evaluate --show       # エージェントの回答文も表示
```

[`evaluation/questions.yaml`](backend/evaluation/questions.yaml) の質問をエージェントに答えさせ、`answer_sql` で求めた正解の値が回答に含まれているかで判定します。
正解は値ではなく SQL で書いているので、データを取り直しても正解が自動で変わります。
質問は、オントロジーが効きそうな観点で4種類に分けています。

| 種類 | 内容 | 例 |
| --- | --- | --- |
| A: 指標の定義 | 勝率・出場試合数など、言葉の定義が必要 | 平均得点が最も高い選手は？（30試合以上出場） |
| B: 名前の揺れ・変化 | 略称、シーズンでのクラブ名の変更 | 東京サンロッカーズは前のシーズンに何という名前だった？ |
| C: 複数の関係をたどる | 選手 → 所属 → クラブ → 試合 など | 前のシーズンに別のクラブにいた選手が最も多いクラブは？ |
| D: ルールの推論 | 延長戦・ダブルダブル・逆転勝ちなど、データにない概念を条件から判定 | ダブルダブルを最も多く記録した選手は？ |

> 1問あたり Claude API を数回呼び出します（SQL を実行するたびに1回）。料金に注意してください。

## カスタマイズのヒント

- **モデルの変更**: `.env` の `ANTHROPIC_MODEL` を変更（例: `claude-sonnet-5-5` にすると安く速くなる）
- **エージェントへの指示を変える**: `services/agent.py` の `SYSTEM_PROMPT` を編集
- **カラムの説明を変える**: `data/rdb/schema.sql` のコメントを編集し、`python -m data.rdb.create_sqlite` を再実行（エージェントにもそのまま渡る）
- **評価の質問を増やす**: `evaluation/questions.yaml` に質問と `answer_sql` を追加
