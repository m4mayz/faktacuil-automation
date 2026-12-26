import httpx
import pytest

from faktacuil.emoji import (
    YT_LIKE_LOTTIE,
    emoji_codepoint,
    ensure_emoji,
    prepare_cta_emoji,
    prepare_cta_like,
)
from faktacuil.faktacuil import YT_LIKE_EMOJI

LOTTIE = {"v": "5.7.4", "fr": 30, "ip": 0, "op": 30, "w": 512, "h": 512, "layers": []}


def html_client():
    return httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, text="<html>nope</html>", headers={"content-type": "text/html"})))


def lottie_client(*available):
    hits = []

    def handler(request):
        hits.append(request.url.path)
        if any(request.url.path == f"/s/e/notoemoji/latest/{cp}/lottie.json" for cp in available):
            return httpx.Response(200, json=LOTTIE)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), hits


def prepare(tmp_path, scene, client):
    return prepare_cta_emoji(tmp_path / "run", scene, client=client, emoji_dir=tmp_path / "cache",
                             log=lambda m: None, sleep=lambda s: None)


def test_emoji_codepoint():
    assert emoji_codepoint("📦") == "1f4e6"
    assert emoji_codepoint("❤️") == "2764_fe0f"
    assert emoji_codepoint("🇮🇩") == "1f1ee_1f1e9"


@pytest.mark.parametrize("fmt", ["emoji", "emoji_question"])
def test_prepare_cta_emoji_copies_lottie_into_run(tmp_path, fmt):
    client, hits = lottie_client("1f4e6")
    logs = []
    src = prepare_cta_emoji(tmp_path / "run", {"format": fmt, "emoji": "📦"}, client=client,
                            emoji_dir=tmp_path / "cache", log=logs.append, sleep=lambda s: None)
    assert src == "emoji/1f4e6.json"
    assert (tmp_path / "run" / "emoji" / "1f4e6.json").is_file()
    assert hits == ["/s/e/notoemoji/latest/1f4e6/lottie.json"] and logs == []


def test_prepare_cta_emoji_retries_without_fe0f(tmp_path):
    client, hits = lottie_client("2764")
    src = prepare(tmp_path, {"format": "emoji", "emoji": "❤️"}, client)
    assert src == "emoji/2764.json"
    assert [h.split("/")[-2] for h in hits] == ["2764_fe0f", "2764"]
    assert (tmp_path / "run" / "emoji" / "2764.json").is_file()


def test_prepare_cta_emoji_missing_lottie_warns(tmp_path):
    client, _ = lottie_client()
    logs = []
    src = prepare_cta_emoji(tmp_path / "run", {"format": "emoji", "emoji": "🫠"}, client=client,
                            emoji_dir=tmp_path / "cache", log=logs.append, sleep=lambda s: None)
    assert src is None
    assert any("PERINGATAN" in line and "statis" in line and "U+1FAE0" in line for line in logs)
    assert all("🫠" not in line for line in logs)  # console Windows cp1252 aman


def test_prepare_cta_emoji_ignores_other_formats(tmp_path):
    client, hits = lottie_client("1f4e6")
    for scene in ({"format": "lucky", "theme": "honey"}, None):
        assert prepare(tmp_path, scene, client) is None
    assert hits == []


def test_prepare_cta_emoji_rejects_non_json_lottie(tmp_path):
    logs = []
    src = prepare_cta_emoji(tmp_path / "run", {"format": "emoji", "emoji": "📦"}, client=html_client(),
                            emoji_dir=tmp_path / "cache", log=logs.append, sleep=lambda s: None)
    assert src is None
    assert not (tmp_path / "cache" / "1f4e6.json").exists()
    assert not (tmp_path / "run" / "emoji").exists()
    assert any("statis" in line for line in logs)


def test_ensure_emoji_rejects_non_json_lottie(tmp_path):
    logs = []
    assert ensure_emoji(tmp_path, html_client(), ["1f4e6"], logs.append, sleep=lambda s: None) == {}
    assert not (tmp_path / "1f4e6.json").exists()
    assert any("bukan Lottie valid" in line and "1f4e6" in line for line in logs)


def test_invalid_cached_lottie_is_replaced(tmp_path):
    (tmp_path).mkdir(exist_ok=True)
    (tmp_path / "1f4e6.json").write_text("<html>nope</html>", encoding="utf-8")
    client, _ = lottie_client("1f4e6")
    src = prepare_cta_emoji(tmp_path / "run", {"format": "emoji", "emoji": "📦"}, client=client,
                            emoji_dir=tmp_path, log=lambda m: None, sleep=lambda s: None)
    assert src == "emoji/1f4e6.json"
    assert (tmp_path / "1f4e6.json").read_text(encoding="utf-8").startswith("{")


YT_PATH = "/youtube/img/lottie/custom_animated_like_icon/"


def yt_client(*available, error=None):
    hits = []

    def handler(request):
        hits.append(request.url.path)
        if error:
            raise error
        if any(request.url.path == YT_PATH + name for name in available):
            return httpx.Response(200, json=LOTTIE)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), hits


def prepare_like(tmp_path, scene, client, logs=None):
    return prepare_cta_like(tmp_path / "run", scene, client=client, like_dir=tmp_path / "cache",
                            log=(logs.append if logs is not None else lambda m: None), sleep=lambda s: None)


def test_yt_like_table_matches_like_emoji_allowlist():
    assert set(YT_LIKE_LOTTIE) == set(YT_LIKE_EMOJI)
    assert all(name.startswith("animated_like_") and "_dark_v" in name for name in YT_LIKE_LOTTIE.values())


@pytest.mark.parametrize("fmt", ["emoji", "emoji_question", "emoji_subscribe"])
def test_prepare_cta_like_copies_youtube_lottie(tmp_path, fmt):
    name = "animated_like_basketball_dark_v2.json"
    client, hits = yt_client(name)
    logs = []
    assert prepare_like(tmp_path, {"format": fmt, "emoji": "🏀"}, client, logs) == f"emoji/{name}"
    assert hits == [YT_PATH + name] and logs == []
    assert (tmp_path / "run" / "emoji" / name).is_file()
    assert (tmp_path / "cache" / name).is_file()


def test_prepare_cta_like_handles_variation_selector(tmp_path):
    client, hits = yt_client("animated_like_travel_dark_v2.json")
    assert prepare_like(tmp_path, {"format": "emoji", "emoji": "✈️"}, client) == "emoji/animated_like_travel_dark_v2.json"


def test_prepare_cta_like_skips_without_request(tmp_path):
    client, hits = yt_client()
    for scene in ({"format": "emoji", "emoji": "🏒"}, {"format": "lucky", "theme": "honey"}, None):
        assert prepare_like(tmp_path, scene, client) is None
    assert hits == []


def test_prepare_cta_like_rejects_html_and_survives_offline(tmp_path):
    logs = []
    assert prepare_like(tmp_path, {"format": "emoji", "emoji": "🐱"}, html_client(), logs) is None
    assert not (tmp_path / "cache" / "animated_like_cat_dark_v2.json").exists()
    assert not (tmp_path / "run" / "emoji").exists()
    offline, _ = yt_client(error=httpx.ConnectError("down"))
    assert prepare_like(tmp_path, {"format": "emoji", "emoji": "🐱"}, offline, logs) is None
    assert len(logs) == 2 and all("like YouTube" in line for line in logs)
