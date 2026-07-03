# ccskill-omniflash

[English README](README.md)

Google Gemini Omni Flash（Interactions API）を使った Claude Code 用の
動画生成スキル。**ccskill** シリーズの一つ
（静止画の姉妹スキル: [ccskill-nanobanana](https://github.com/feedtailor/ccskill-nanobanana) /
[ccskill-gptimage](https://github.com/feedtailor/ccskill-gptimage)）。

## 特徴

- `gemini-omni-flash-preview` による **約10秒・720p・音声付き動画**
- **会話型編集**: `--continue-from <interaction_id>` で生成済み動画を
  マルチターンで手直し（「アニメ調にして」「帽子をかぶせて」…）
- **image-to-video / reference-to-video**: スケッチや写真を動かす、
  参照被写体を新しいシーンに合成する
- **ワンコマンドインストール**: clone → `./install.sh` で完了
- **どこからでも使える**: ユーザレベルの Claude Code スキルと
  `ccskill-omniflash` CLI を登録
- **生成記録**: 全動画に JSON メタデータサイドカー
  （プロンプト・オプション・interaction ID）
- **内蔵ギャラリー**: 全プロジェクトの生成動画をユーザ横断で蓄積。
  `ccskill-omniflash browse` でいつでも閲覧（MidJourney 風ローカルギャラリー。
  静的 HTML/CSS/JS のみ — DB なし・サーバサイドコードなし）

## コスト注意

Gemini Omni Flash は有料 API: **$0.10/秒 ≒ $1/本（10秒動画）**。
プロンプトは慎重に設計し、試行錯誤の連打は避けること。

## 動作要件

- **Python 3.10+**（Apple Silicon ではネイティブ arm64 ビルド推奨 —
  インストーラが自動判別する）
- **Gemini API キー** — [Google AI Studio](https://aistudio.google.com/apikey) で取得
  > 注: 動画生成には課金設定が必要。

## セットアップ

```bash
# 1. Clone
git clone https://github.com/feedtailor/ccskill-omniflash.git
cd ccskill-omniflash

# 2. APIキー設定
echo 'GEMINI_API_KEY=your-api-key-here' > .env

# 3. インストール
./install.sh
```

`install.sh` は冪等で、以下を全て行う:

1. Python 3.10+ を探索（Apple Silicon ではネイティブアーキテクチャ優先）し、
   venv と依存パッケージ（google-genai >= 2.3.0）を構築
2. `ccskill-omniflash` コマンドを `~/.local/bin` に配備
3. ユーザレベル Claude Code スキルを登録（`~/.claude/skills/ccskill-omniflash`）
4. APIキー設定を確認（存在確認のみ。秘密の中身は読まない）

## 使い方

任意の Claude Code プロジェクトで、こう頼むだけ:

> 「机の上で折り鶴が開いていく短い動画を作って」

Claude が（内蔵プロンプティングガイドに従って）プロンプトを設計・実行し、
ファイルパスと後続編集用の interaction ID を報告する。

### CLI

```bash
ccskill-omniflash generate "a red paper crane unfolding on a wooden desk, single continuous shot, no dialogue"
ccskill-omniflash generate "..." --aspect 9:16
ccskill-omniflash generate "animate this sketch into realistic footage" --reference ./sketch.png
ccskill-omniflash generate "make the lighting golden hour, keep everything else the same" --continue-from <interaction_id>
ccskill-omniflash browse     # 生成した動画を全て閲覧
ccskill-omniflash doctor     # 環境診断
```

### オプション

| オプション | 説明 | デフォルト | 選択肢 |
|---|---|---|---|
| `--aspect` | アスペクト比 | `16:9` | `16:9`, `9:16` |
| `--output` | 出力ディレクトリ | `./generated_videos` | 任意パス |
| `--reference` | 参照画像（複数可） | なし | png / jpg / webp |
| `--task` | タスク種別ヒント | API自動判定 | `text_to_video`, `image_to_video`, `reference_to_video`, `edit` |
| `--continue-from` | 会話型編集の元 interaction ID | なし | 前回実行が表示した ID |
| `--delivery` | 動画受け取り方式 | `inline` | `inline`, `uri` |
| `--timeout` | APIタイムアウト秒 | `600` | 任意整数 |

長さ（約10秒）・解像度（720p）・fps はモデル固定で指定不可。
ネガティブプロンプトはプロンプト文中に書く（「No dialogue」等）。

## ギャラリー

全プロジェクトの生成動画は `~/.ccskill-omniflash/gallery/` に蓄積される
（`CCSKILL_OMNIFLASH_GALLERY_DIR` で変更可）。

```bash
ccskill-omniflash browse
```

`http://127.0.0.1:8766/` で MidJourney 風ローカルギャラリーを配信:
ホバー再生付き動画グリッド、アスペクト比フィルタ、プレーヤー付き詳細ビュー、
キーボードナビゲーション（←/→）、動画ダウンロード、プロンプト /
再実行コマンド / 会話型編集コマンドのコピーボタン。静的 HTML/CSS/JS のみ。

サーバはデフォルトで `127.0.0.1` にバインドする。リモート開発時は
`--bind`（例: `ccskill-omniflash browse --bind 0.0.0.0`）で
別マシンから閲覧できる。

## 出力ファイル

```
generated_videos/
├── 20260703_214701.mp4        # 動画（約10秒・720p・音声付き）
└── 20260703_214701.mp4.json   # メタデータサイドカー
```

```json
{
  "model": "gemini-omni-flash-preview",
  "prompt": "a shiba inu puppy chasing autumn leaves ...",
  "aspect_ratio": "16:9",
  "task": null,
  "reference_images": [],
  "previous_interaction_id": null,
  "interaction_id": "v1_Ch...",
  "mime_type": "video/mp4",
  "delivery": "inline",
  "timestamp": "2026-07-03T21:47:01"
}
```

`interaction_id` を `--continue-from` に渡すと、同じ動画を会話的に
編集し続けられる。

## アップデート

```bash
cd /path/to/ccskill-omniflash && git pull
```

symlink 経由なので即座に反映される。再インストール不要。

## アンインストール

```bash
ccskill-omniflash uninstall
```

コマンドとスキルの symlink を削除する。リポジトリ・venv・ギャラリーは残る。

## テスト

```bash
venv/bin/python -m pytest tests/ -v
```

全テストはオフラインで動く（API はモック。課金なし）。

## 仕様

- **モデル**: `gemini-omni-flash-preview`（パブリックプレビュー。
  Gemini Interactions API `client.interactions.create` 経由）
- **出力**: 約10秒の MP4（H.264 + AAC 音声）、1280x720 または 720x1280
- **ファイル名**: タイムスタンプ形式（例: `20260703_153045.mp4`）
- **ウォーターマーク**: 生成動画には SynthID が入る

## トラブルシューティング

まず `ccskill-omniflash doctor` を実行。

| 症状 | 対処 |
|---|---|
| `command not found` | `./install.sh` を再実行。`~/.local/bin` が PATH にあるか確認 |
| APIキーエラー | `GEMINI_API_KEY` を設定（環境変数またはリポジトリ直下の `.env`） |
| `interactions` 属性がない | google-genai が古い — `./install.sh` を再実行 |
| ネイティブ wheel ビルド失敗（Apple Silicon） | `CCSKILL_OMNIFLASH_PYTHON=/path/to/arm64/python3 ./install.sh` |
| 生成タイムアウト | リトライ、または `--timeout` を増やす |

## ライセンス

MIT
