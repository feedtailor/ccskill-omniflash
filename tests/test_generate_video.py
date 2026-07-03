"""generate_video.py のユニットテスト

API 呼び出しはモックし、引数パース・入力構築・メタデータ・
ギャラリーストア管理・生成フローを検証する。
"""

import base64
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import generate_video as gv


# ---------- parse_args ----------

class TestParseArgs:
    def test_プロンプトのみでデフォルト値が入る(self):
        args = gv.parse_args(["a cat video"])
        assert args.prompt == "a cat video"
        assert args.aspect == "16:9"
        assert args.output == "./generated_videos"
        assert args.reference == []
        assert args.task is None
        assert args.continue_from is None
        assert args.delivery == "inline"
        assert args.timeout == 600

    def test_全オプションを指定できる(self):
        args = gv.parse_args([
            "p", "--aspect", "9:16", "--output", "/tmp/out",
            "--reference", "a.png", "--reference", "b.jpg",
            "--task", "reference_to_video",
            "--continue-from", "v1_abc",
            "--delivery", "uri",
            "--timeout", "300",
        ])
        assert args.aspect == "9:16"
        assert args.output == "/tmp/out"
        assert args.reference == ["a.png", "b.jpg"]
        assert args.task == "reference_to_video"
        assert args.continue_from == "v1_abc"
        assert args.delivery == "uri"
        assert args.timeout == 300

    def test_不正なアスペクト比は拒否される(self):
        with pytest.raises(SystemExit):
            gv.parse_args(["p", "--aspect", "4:3"])

    def test_不正なtaskは拒否される(self):
        with pytest.raises(SystemExit):
            gv.parse_args(["p", "--task", "unknown_task"])


# ---------- guess_image_mime / build_input ----------

class TestBuildInput:
    def test_テキストのみなら文字列を返す(self):
        assert gv.build_input("hello", None) == "hello"
        assert gv.build_input("hello", []) == "hello"

    def test_参照画像があればパーツリストを返す(self, tmp_path):
        img = tmp_path / "ref.png"
        img.write_bytes(b"\x89PNG fake")
        parts = gv.build_input("animate this", [str(img)])
        assert isinstance(parts, list)
        assert parts[0]["type"] == "image"
        assert parts[0]["mime_type"] == "image/png"
        assert base64.b64decode(parts[0]["data"]) == b"\x89PNG fake"
        assert parts[-1] == {"type": "text", "text": "animate this"}

    def test_jpgとwebpのMIME判定(self, tmp_path):
        for name, mime in [("a.jpg", "image/jpeg"), ("b.jpeg", "image/jpeg"),
                           ("c.webp", "image/webp"), ("d.PNG", "image/png")]:
            p = tmp_path / name
            p.write_bytes(b"x")
            assert gv.guess_image_mime(str(p)) == mime

    def test_未対応拡張子はValueError(self):
        with pytest.raises(ValueError):
            gv.guess_image_mime("movie.gif")


# ---------- metadata ----------

class TestMetadata:
    def test_build_metadataが生成条件を記録する(self):
        meta = gv.build_metadata(
            prompt="p", model_id="gemini-omni-flash-preview",
            aspect_ratio="16:9", task="text_to_video",
            reference_images=["r.png"], previous_interaction_id=None,
            interaction_id="v1_xyz", mime_type="video/mp4", delivery="inline",
        )
        assert meta["model"] == "gemini-omni-flash-preview"
        assert meta["prompt"] == "p"
        assert meta["aspect_ratio"] == "16:9"
        assert meta["task"] == "text_to_video"
        assert meta["reference_images"] == ["r.png"]
        assert meta["interaction_id"] == "v1_xyz"
        assert meta["mime_type"] == "video/mp4"
        assert "timestamp" in meta

    def test_save_metadataはサイドカーJSONを書く(self, tmp_path):
        video = tmp_path / "v.mp4"
        video.write_bytes(b"x")
        sidecar = gv.save_metadata(video, {"prompt": "p"})
        assert sidecar == tmp_path / "v.mp4.json"
        assert json.loads(sidecar.read_text())["prompt"] == "p"


# ---------- output path ----------

class TestOutputPath:
    def test_タイムスタンプ名とMIME別拡張子(self, tmp_path):
        out = gv.get_output_path(str(tmp_path / "sub"), "video/mp4")
        assert out.parent.is_dir()
        assert out.suffix == ".mp4"

    def test_未知のMIMEはmp4にフォールバック(self, tmp_path):
        out = gv.get_output_path(str(tmp_path), "video/unknown")
        assert out.suffix == ".mp4"


# ---------- gallery store ----------

@pytest.fixture
def gallery(tmp_path, monkeypatch):
    gdir = tmp_path / "gallery"
    monkeypatch.setenv(gv.GALLERY_DIR_ENV, str(gdir))
    return gdir


class TestGallery:
    def test_get_gallery_dirは環境変数を優先する(self, gallery):
        assert gv.get_gallery_dir() == gallery

    def test_store_in_galleryが動画とサイドカーとindexを書く(self, gallery, tmp_path):
        video = tmp_path / "20260703_120000.mp4"
        video.write_bytes(b"video-bytes")
        meta = {"prompt": "p", "timestamp": "2026-07-03T12:00:00"}
        dest = gv.store_in_gallery(video, meta)

        assert dest == gallery / "videos" / "20260703_120000.mp4"
        assert dest.read_bytes() == b"video-bytes"
        assert json.loads((gallery / "videos" / "20260703_120000.mp4.json").read_text())["prompt"] == "p"
        index = json.loads((gallery / "index.json").read_text())
        assert index["entries"][0]["file"] == "videos/20260703_120000.mp4"
        assert index["entries"][0]["project_dir"] == str(Path.cwd())

    def test_同名衝突は連番で回避する(self, gallery, tmp_path):
        video = tmp_path / "v.mp4"
        video.write_bytes(b"1")
        gv.store_in_gallery(video, {"timestamp": "t1"})
        video.write_bytes(b"2")
        dest2 = gv.store_in_gallery(video, {"timestamp": "t2"})
        assert dest2.name == "v_1.mp4"
        index = json.loads((gallery / "index.json").read_text())
        assert len(index["entries"]) == 2

    def test_破損したindexはサイドカーから再構築される(self, gallery, tmp_path):
        video = tmp_path / "v.mp4"
        video.write_bytes(b"1")
        gv.store_in_gallery(video, {"timestamp": "t1", "prompt": "p1"})
        (gallery / "index.json").write_text("{{broken json")

        index = gv.load_index(gallery)
        assert len(index["entries"]) == 1
        assert index["entries"][0]["file"] == "videos/v.mp4"


# ---------- uri delivery ----------

class TestUriDelivery:
    def test_実URIからファイル名を抽出できる(self):
        # 実際の API が返す URI 形式（:download 動詞とクエリ付き）
        uri = "https://generativelanguage.googleapis.com/v1beta/files/yaq9zy2seir9:download?alt=media"
        assert gv.file_name_from_uri(uri) == "files/yaq9zy2seir9"

    def test_素朴なURI形式too(self):
        uri = "https://generativelanguage.googleapis.com/v1beta/files/abc123"
        assert gv.file_name_from_uri(uri) == "files/abc123"

    def test_download_uri_videoがACTIVE後にダウンロードする(self):
        uri = "https://generativelanguage.googleapis.com/v1beta/files/xyz:download?alt=media"
        states = ["PROCESSING", "ACTIVE"]
        calls = {"get": [], "download": []}

        class Files:
            def get(self, *, name):
                calls["get"].append(name)
                return SimpleNamespace(state=SimpleNamespace(name=states.pop(0)))

            def download(self, *, file):
                calls["download"].append(file)
                return b"uri-video-bytes"

        client = SimpleNamespace(files=Files())
        data = gv.download_uri_video(client, uri, timeout=30, poll_interval=0)
        assert data == b"uri-video-bytes"
        assert calls["get"] == ["files/xyz", "files/xyz"]
        assert len(calls["download"]) == 1


# ---------- generate_video (mocked API) ----------

FAKE_VIDEO = b"fake-mp4-bytes"


def make_fake_client(interaction):
    client = SimpleNamespace()
    calls = {}

    class Interactions:
        def create(self, **kwargs):
            calls["create"] = kwargs
            return interaction

    client.interactions = Interactions()
    client.calls = calls
    return client


def completed_interaction(**overrides):
    base = dict(
        status="completed",
        id="v1_test_id",
        output_video=SimpleNamespace(
            data=base64.b64encode(FAKE_VIDEO).decode(),
            uri=None,
            mime_type="video/mp4",
            resolution=None,
        ),
        output_text=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.fixture
def fake_api(monkeypatch, gallery):
    interaction = completed_interaction()
    client = make_fake_client(interaction)
    monkeypatch.setattr(gv.genai, "Client", lambda: client)
    return client


class TestGenerateVideo:
    def test_基本生成でファイルとサイドカーとギャラリーができる(self, fake_api, tmp_path, capsys):
        out = gv.generate_video("a cat", output_dir=str(tmp_path / "out"))
        assert out is not None
        video = Path(out)
        assert video.read_bytes() == FAKE_VIDEO
        assert video.suffix == ".mp4"

        meta = json.loads(Path(str(video) + ".json").read_text())
        assert meta["prompt"] == "a cat"
        assert meta["interaction_id"] == "v1_test_id"

        gdir = gv.get_gallery_dir()
        index = json.loads((gdir / "index.json").read_text())
        assert len(index["entries"]) == 1

        kwargs = fake_api.calls["create"]
        assert kwargs["model"] == gv.DEFAULT_MODEL_ID
        assert kwargs["input"] == "a cat"
        assert kwargs["response_format"] == {"type": "video", "aspect_ratio": "16:9"}
        assert "generation_config" not in kwargs
        assert "previous_interaction_id" not in kwargs

    def test_taskと継続IDがAPIに渡る(self, fake_api, tmp_path):
        gv.generate_video(
            "edit it", output_dir=str(tmp_path / "out"),
            task="edit", previous_interaction_id="v1_prev",
        )
        kwargs = fake_api.calls["create"]
        assert kwargs["generation_config"] == {"video_config": {"task": "edit"}}
        assert kwargs["previous_interaction_id"] == "v1_prev"

    def test_参照画像がパーツとして渡る(self, fake_api, tmp_path):
        ref = tmp_path / "ref.png"
        ref.write_bytes(b"png")
        gv.generate_video("animate", output_dir=str(tmp_path / "out"),
                          reference_images=[str(ref)])
        parts = fake_api.calls["create"]["input"]
        assert parts[0]["type"] == "image"
        assert parts[1]["type"] == "text"

    def test_参照画像が存在しなければNone(self, fake_api, tmp_path):
        out = gv.generate_video("p", output_dir=str(tmp_path),
                                reference_images=["/no/such.png"])
        assert out is None

    def test_失敗ステータスはNone(self, monkeypatch, gallery, tmp_path):
        interaction = completed_interaction(status="failed", output_video=None)
        client = make_fake_client(interaction)
        monkeypatch.setattr(gv.genai, "Client", lambda: client)
        assert gv.generate_video("p", output_dir=str(tmp_path)) is None

    def test_動画なしレスポンスはNone(self, monkeypatch, gallery, tmp_path):
        interaction = completed_interaction(output_video=None)
        client = make_fake_client(interaction)
        monkeypatch.setattr(gv.genai, "Client", lambda: client)
        assert gv.generate_video("p", output_dir=str(tmp_path)) is None
