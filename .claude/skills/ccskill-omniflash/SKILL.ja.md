# ccskill-omniflash — Gemini Omni Flash 動画生成スキル（日本語版）

※ Claude Code が読み込むのは `SKILL.md`（英語版）。本ファイルは人間向けの対訳。

## 概要

Google Gemini Omni Flash（Interactions API）で **音声付き・約10秒・720p** の
動画を生成するスキル。ユーザは意図を伝えるだけでよく（「〜の短い動画が欲しい」）、
プロンプトの設計・パラメータ選択・コマンド実行は Claude が行う。

姉妹スキル: `ccskill-nanobanana` / `ccskill-gptimage`（静止画）。
静止画が欲しい場合はそちらを使う。

## コスト — 最初に読むこと

**動画生成は高額: $0.10/秒 ≒ $1/本**（Nano Banana Lite 画像の約30倍）。

- 要求が曖昧なときは生成前にプロンプトをユーザに確認する。推測で生成しない
- 試行錯誤の反復より、1回で決まる練られたプロンプトを優先する。
  生成前に必ずプロンプトガイドを読む
- 手直しは会話型編集（`--continue-from`）+ 短い指示が有効。
  ただし編集も1回ごとに全額課金される

## 使い方

```bash
ccskill-omniflash generate "プロンプト" [オプション...]
```

コマンドは動画完成までブロックする（通常1〜3分）。

### オプション

| オプション | 説明 | デフォルト | 選択肢 |
|---|---|---|---|
| `--aspect` | アスペクト比 | `16:9` | `16:9`, `9:16` |
| `--output` | 出力ディレクトリ | `./generated_videos` | 任意パス |
| `--reference` | 参照画像（複数可） | なし | png / jpg / webp |
| `--task` | タスク種別ヒント | API自動判定 | `text_to_video`, `image_to_video`, `reference_to_video`, `edit` |
| `--continue-from` | 会話型編集の元 interaction ID | なし | 前回実行が表示した ID |
| `--delivery` | 動画受け取り方式 | `inline` | `inline`, `uri`（大容量向け） |
| `--timeout` | APIタイムアウト秒 | `600` | 任意整数 |

モデル固定（指定不可）: 長さ約10秒・720p・音声付き。
ネガティブプロンプト / fps / 解像度パラメータは API 非対応 —
すべてプロンプトの言葉で制御する。

## 出力

- 動画は出力ディレクトリ（デフォルト `./generated_videos`）にタイムスタンプ名で保存
- `{動画名}.json` サイドカーにプロンプト・アスペクト比・タスク・参照画像・
  `interaction_id`（後の会話型編集に必要）を記録
- 全動画はユーザ横断ギャラリー（`~/.ccskill-omniflash/gallery/`、
  `CCSKILL_OMNIFLASH_GALLERY_DIR` で変更可）にも蓄積される
- 生成後はファイルパスと `--continue-from <id>` のヒントをユーザに伝えること

## ギャラリー閲覧

```bash
ccskill-omniflash browse            # http://127.0.0.1:8766/ で閲覧
ccskill-omniflash browse --bind 0.0.0.0   # リモート開発時に別マシンから見る
```

## 注意

- パブリックプレビューのモデル（`gemini-omni-flash-preview`）。挙動・制限は変わりうる
- プロンプトは英語が最も確実（他言語は未完全対応）。ユーザの意図を英語に
  翻訳して生成し、結果はユーザの言語で報告する
- シーン切り替えを跨ぐキャラクター一貫性には既知の限界がある
- 生成動画には SynthID ウォーターマークが入る

## トラブルシューティング

まず `ccskill-omniflash doctor`。詳細は SKILL.md の表を参照。
