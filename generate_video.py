#!/usr/bin/env python3
"""
ccskill-omniflash 動画生成スクリプト

Google Gemini Omni Flash（Interactions API）を使用して音声付きの動画を生成します。
- モデル: gemini-omni-flash-preview（約10秒・720p・音声付き）
- テキストからの生成、参照画像からの生成、会話型編集（--continue-from）に対応

使用方法:
    python generate_video.py "プロンプト" [--aspect 16:9|9:16] [--output DIR]
    python generate_video.py "この絵を動かして" --reference sketch.png
    python generate_video.py "バイオリンを見えなくして" --continue-from <interaction_id>

環境変数:
    GEMINI_API_KEY: Google AI Studio で取得したAPIキー
    （.env ファイルに記載可能）

注意:
    動画生成は高額（$0.10/秒 ≒ $1/本）。生成前にプロンプトを十分に練ること。
"""

import argparse
import base64
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# このスクリプトと同じディレクトリの .env を読み込む
_script_dir = Path(__file__).parent
load_dotenv(_script_dir / ".env")

# デフォルト値
DEFAULT_MODEL_ID = "gemini-omni-flash-preview"
DEFAULT_ASPECT_RATIO = "16:9"
DEFAULT_OUTPUT_DIR = "./generated_videos"
DEFAULT_DELIVERY = "inline"
DEFAULT_TIMEOUT = 600  # 秒。動画生成はレスポンスまで数分かかることがある

ASPECT_RATIOS = ["16:9", "9:16"]
TASKS = ["text_to_video", "image_to_video", "reference_to_video", "edit"]
DELIVERIES = ["inline", "uri"]

# 出力動画のMIMEタイプから拡張子へのマッピング
MIME_TO_EXT = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/mpeg": ".mpeg",
    "video/mov": ".mov",
}
FALLBACK_EXT = ".mp4"

# 参照画像の拡張子からMIMEタイプへのマッピング
IMAGE_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# ギャラリーストア（全プロジェクト横断の生成動画蓄積先）
GALLERY_DIR_ENV = "CCSKILL_OMNIFLASH_GALLERY_DIR"
DEFAULT_GALLERY_DIR = Path.home() / ".ccskill-omniflash" / "gallery"


def guess_image_mime(path: str) -> str:
    """参照画像のMIMEタイプを拡張子から判定する。未対応拡張子はValueError"""
    ext = Path(path).suffix.lower()
    mime = IMAGE_MIME_BY_EXT.get(ext)
    if mime is None:
        supported = ", ".join(sorted(IMAGE_MIME_BY_EXT))
        raise ValueError(f"未対応の参照画像形式です: {path}（対応: {supported}）")
    return mime


def build_input(prompt: str, reference_images: list[str] | None):
    """Interactions API の input を構築する。参照画像があればパーツリスト、なければ文字列"""
    if not reference_images:
        return prompt
    parts: list[dict] = []
    for image_path in reference_images:
        mime = guess_image_mime(image_path)
        data = base64.b64encode(Path(image_path).read_bytes()).decode()
        parts.append({"type": "image", "data": data, "mime_type": mime})
    parts.append({"type": "text", "text": prompt})
    return parts


def get_gallery_dir() -> Path:
    """ギャラリーストアのパスを解決する（環境変数で変更可能）"""
    env = os.environ.get(GALLERY_DIR_ENV)
    if env:
        return Path(env).expanduser()
    return DEFAULT_GALLERY_DIR


def load_index(gallery_dir: Path) -> dict:
    """index.json を読み込む。不在・破損時はストア内のサイドカーから再構築する"""
    index_path = gallery_dir / "index.json"
    if index_path.exists():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(index, dict) and isinstance(index.get("entries"), list):
                return index
        except (json.JSONDecodeError, OSError):
            print("[Warning] index.json が破損しているため再構築します")

    # サイドカーJSONから再構築
    entries = []
    videos_dir = gallery_dir / "videos"
    if videos_dir.exists():
        for sidecar in sorted(videos_dir.glob("*.json")):
            video_name = sidecar.name[: -len(".json")]
            if not (videos_dir / video_name).exists():
                continue
            try:
                meta = json.loads(sidecar.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            entries.append({**meta, "file": f"videos/{video_name}"})
        entries.sort(key=lambda e: e.get("timestamp", ""))
    return {"entries": entries}


def store_in_gallery(video_path: Path, metadata: dict) -> Path:
    """動画とメタデータをギャラリーストアへコピーし index.json に追記する"""
    gallery_dir = get_gallery_dir()
    videos_dir = gallery_dir / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)

    # 既存 index を先に読む（コピー後に読むと再構築時に自分自身を重複計上するため）
    index = load_index(gallery_dir)

    # 同名衝突時は連番サフィックスで一意化
    dest = videos_dir / video_path.name
    counter = 1
    while dest.exists():
        dest = videos_dir / f"{video_path.stem}_{counter}{video_path.suffix}"
        counter += 1

    shutil.copy2(video_path, dest)
    sidecar_dest = videos_dir / (dest.name + ".json")
    sidecar_dest.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # index.json へ追記
    entry = {
        **metadata,
        "file": f"videos/{dest.name}",
        "project_dir": str(Path.cwd()),
    }
    index["entries"].append(entry)
    index_path = gallery_dir / "index.json"
    index_path.write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return dest


def build_metadata(
    prompt: str,
    model_id: str,
    aspect_ratio: str,
    task: str | None,
    reference_images: list[str] | None,
    previous_interaction_id: str | None,
    interaction_id: str | None,
    mime_type: str,
    delivery: str,
) -> dict:
    """生成条件を記録するメタデータを構築する"""
    return {
        "model": model_id,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "task": task,
        "reference_images": list(reference_images) if reference_images else [],
        "previous_interaction_id": previous_interaction_id,
        "interaction_id": interaction_id,
        "mime_type": mime_type,
        "delivery": delivery,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


def save_metadata(video_path: Path, metadata: dict) -> Path:
    """動画と同じフォルダに {動画名}.json としてメタデータを保存する"""
    sidecar_path = Path(str(video_path) + ".json")
    sidecar_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return sidecar_path


def get_output_path(output_dir: str, mime_type: str = "video/mp4") -> Path:
    """出力ファイルパスを生成する"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # タイムスタンプ形式のファイル名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = MIME_TO_EXT.get(mime_type, FALLBACK_EXT)
    return output_path / f"{timestamp}{ext}"


def file_name_from_uri(uri: str) -> str:
    """Files API の URI からファイル名 (files/xxx) を抽出する。

    実際の API は https://.../v1beta/files/<id>:download?alt=media の形式で
    返すため、クエリと :download 動詞を取り除く必要がある。
    """
    path = uri.split("?", 1)[0]
    last = path.rstrip("/").split("/")[-1]
    file_id = last.split(":", 1)[0]
    return f"files/{file_id}"


def download_uri_video(client, uri: str, timeout: int, poll_interval: float = 5) -> bytes:
    """delivery=uri のとき、Files API 経由で動画バイナリを取得する"""
    file_name = file_name_from_uri(uri)
    deadline = time.monotonic() + timeout
    while True:
        f_info = client.files.get(name=file_name)
        state = getattr(getattr(f_info, "state", None), "name", None) or str(
            getattr(f_info, "state", "")
        )
        if state == "ACTIVE":
            break
        if time.monotonic() > deadline:
            raise TimeoutError(f"動画ファイルが ACTIVE になりません: {file_name}")
        time.sleep(poll_interval)
    return client.files.download(file=f_info)


def parse_args(args: list[str] | None = None) -> argparse.Namespace:
    """コマンドライン引数をパースする"""
    parser = argparse.ArgumentParser(
        description="Gemini Omni Flash（Interactions API）で音声付き動画を生成します"
    )
    parser.add_argument(
        "prompt",
        type=str,
        help="動画生成のプロンプト"
    )
    parser.add_argument(
        "--aspect",
        type=str,
        default=DEFAULT_ASPECT_RATIO,
        choices=ASPECT_RATIOS,
        help=f"アスペクト比 (デフォルト: {DEFAULT_ASPECT_RATIO})"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=DEFAULT_OUTPUT_DIR,
        help=f"出力ディレクトリ (デフォルト: {DEFAULT_OUTPUT_DIR})"
    )
    parser.add_argument(
        "--reference",
        type=str,
        action="append",
        default=[],
        help="参照画像のパス（複数指定可能）。最初のフレームや被写体参照として使用"
    )
    parser.add_argument(
        "--task",
        type=str,
        default=None,
        choices=TASKS,
        help="生成タスク種別（省略時はAPIがプロンプトから自動判定）"
    )
    parser.add_argument(
        "--continue-from",
        type=str,
        default=None,
        metavar="INTERACTION_ID",
        help="会話型編集: 前回生成の interaction_id を指定して続きから編集する"
    )
    parser.add_argument(
        "--delivery",
        type=str,
        default=DEFAULT_DELIVERY,
        choices=DELIVERIES,
        help=f"動画の受け取り方式 (デフォルト: {DEFAULT_DELIVERY})"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"APIタイムアウト秒 (デフォルト: {DEFAULT_TIMEOUT})"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL_ID,
        help=f"モデルID (デフォルト: {DEFAULT_MODEL_ID})"
    )
    return parser.parse_args(args)


def generate_video(
    prompt: str,
    aspect_ratio: str = DEFAULT_ASPECT_RATIO,
    output_dir: str = DEFAULT_OUTPUT_DIR,
    reference_images: list[str] | None = None,
    task: str | None = None,
    previous_interaction_id: str | None = None,
    delivery: str = DEFAULT_DELIVERY,
    timeout: int = DEFAULT_TIMEOUT,
    model: str = DEFAULT_MODEL_ID,
) -> str | None:
    """
    Gemini Omni Flash（Interactions API）で動画を生成する

    Args:
        prompt: 動画生成のプロンプト
        aspect_ratio: アスペクト比 (16:9, 9:16)
        output_dir: 出力ディレクトリ
        reference_images: 参照画像のパスリスト
        task: 生成タスク種別（text_to_video 等。None ならAPI自動判定）
        previous_interaction_id: 会話型編集の元 interaction_id
        delivery: 動画受け取り方式 (inline / uri)
        timeout: APIタイムアウト秒
        model: モデルID

    Returns:
        生成された動画のファイルパス、失敗時はNone
    """
    # 参照画像の存在確認
    if reference_images:
        for image_path in reference_images:
            if not Path(image_path).exists():
                print(f"[Error] 参照画像が見つかりません: {image_path}")
                return None

    try:
        contents = build_input(prompt, reference_images)
    except ValueError as e:
        print(f"[Error] {e}")
        return None

    response_format: dict = {"type": "video", "aspect_ratio": aspect_ratio}
    if delivery != DEFAULT_DELIVERY:
        response_format["delivery"] = delivery

    kwargs: dict = {}
    if task:
        kwargs["generation_config"] = {"video_config": {"task": task}}
    if previous_interaction_id:
        kwargs["previous_interaction_id"] = previous_interaction_id

    client = genai.Client()

    print(f"[Info] 動画を生成しています（数分かかることがあります）: {model}")
    interaction = client.interactions.create(
        model=model,
        input=contents,
        response_format=response_format,
        timeout=timeout,
        **kwargs,
    )

    status = getattr(interaction, "status", None)
    if status != "completed":
        print(f"[Error] 生成が完了しませんでした（status: {status}）")
        if getattr(interaction, "output_text", None):
            print(f"[Info] モデルからのメッセージ: {interaction.output_text}")
        return None

    video = getattr(interaction, "output_video", None)
    if video is None:
        print("[Warning] レスポンスに動画が含まれていませんでした")
        if getattr(interaction, "output_text", None):
            print(f"[Info] モデルからのメッセージ: {interaction.output_text}")
        return None

    # 動画バイナリの取得（inline: base64 / uri: Files API 経由）
    if video.data:
        video_bytes = base64.b64decode(video.data)
    elif video.uri:
        print(f"[Info] URI から動画を取得しています: {video.uri}")
        video_bytes = download_uri_video(client, video.uri, timeout)
    else:
        print("[Warning] 動画データも URI も含まれていませんでした")
        return None

    mime_type = video.mime_type or "video/mp4"
    output_path = get_output_path(output_dir, mime_type)
    output_path.write_bytes(video_bytes)

    # 生成条件をJSONサイドカーとして保存
    metadata = build_metadata(
        prompt=prompt,
        model_id=model,
        aspect_ratio=aspect_ratio,
        task=task,
        reference_images=reference_images,
        previous_interaction_id=previous_interaction_id,
        interaction_id=getattr(interaction, "id", None),
        mime_type=mime_type,
        delivery=delivery,
    )
    sidecar_path = save_metadata(output_path, metadata)

    # ギャラリーストアへ蓄積（失敗しても生成自体は成功扱い）
    try:
        stored_path = store_in_gallery(output_path, metadata)
        print(f"[Info] ギャラリーへ蓄積しました: {stored_path}")
    except Exception as e:
        print(f"[Warning] ギャラリーへの蓄積に失敗しました: {e}")

    print(f"[Success] 動画を保存しました: {output_path}")
    print(f"[Info] メタデータを保存しました: {sidecar_path}")
    if metadata["interaction_id"]:
        print(
            f"[Info] この動画を会話型編集で続けるには: "
            f"--continue-from {metadata['interaction_id']}"
        )
    return str(output_path)


def main():
    """メイン関数"""
    args = parse_args()

    try:
        result = generate_video(
            prompt=args.prompt,
            aspect_ratio=args.aspect,
            output_dir=args.output,
            reference_images=args.reference if args.reference else None,
            task=args.task,
            previous_interaction_id=args.continue_from,
            delivery=args.delivery,
            timeout=args.timeout,
            model=args.model,
        )
        if result is None:
            sys.exit(1)
    except Exception as e:
        print(f"[Error] 動画生成に失敗しました: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
