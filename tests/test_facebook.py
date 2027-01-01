from datetime import datetime, timedelta
from urllib.parse import parse_qs

import httpx
import pytest

from faktacuil import facebook
from faktacuil.config import load_settings
from faktacuil.errors import PipelineError
from faktacuil.store import RunPaths, read_json
from faktacuil.youtube import WIB, taken_slots

SCOPES = sorted(facebook.SCOPES)


def fake(pages=1, expires=0, scopes=SCOPES, fail=None):
    calls = []

    def handler(request):
        body = request.read()
        calls.append((request, body))
        path = request.url.path
        if fail and fail in path:
            return httpx.Response(400, json={"error": {"message": "ditolak PAGETOKEN"}})
        if path.endswith("/me/accounts"):
            return httpx.Response(200, json={"data": [{"id": str(i), "name": f"Hal{i}", "access_token": "PAGETOKEN"} for i in range(pages)]})
        if path.endswith("/debug_token"):
            return httpx.Response(200, json={"data": {"scopes": scopes, "expires_at": expires}})
        if path.endswith("/me"):
            return httpx.Response(200, json={"id": "77", "name": "FaktaCuil"})
        if b"upload_phase=start" in body:
            return httpx.Response(200, json={"video_id": "999"})
        return httpx.Response(200, json={"success": True})

    return httpx.Client(transport=httpx.MockTransport(handler)), calls


@pytest.fixture
def paths(tmp_path):
    run = RunPaths(tmp_path / "vid")
    run.root.mkdir()
    run.final_mp4.write_bytes(b"video")
    return run


def test_login_saves_page_token(tmp_path):
    env = tmp_path / ".env"
    assert facebook.login(" USER ", env, fake()[0]) == "Hal0"
    settings = load_settings(env)
    assert settings.facebook_page_token == "PAGETOKEN" and "PAGETOKEN" not in repr(settings)


@pytest.mark.parametrize("bad", [{"pages": 0}, {"pages": 2}, {"expires": 1800000000}, {"scopes": ["pages_show_list"]}])
def test_login_rejects_unusable_token(tmp_path, bad):
    with pytest.raises(PipelineError):
        facebook.login("USER", tmp_path / ".env", fake(**bad)[0])
    assert not (tmp_path / ".env").exists()


def test_upload_schedules_reel_and_blocks_second_upload(paths):
    client, calls = fake()
    when = (datetime.now(WIB) + timedelta(days=1)).replace(microsecond=0)
    facebook.upload_reel(paths, "Kenapa? #fakta", when, "PAGETOKEN", client)
    assert calls[2][1] == b"video" and calls[2][0].headers["file_size"] == "5"
    form = parse_qs(calls[3][1].decode())
    assert form["video_state"] == ["SCHEDULED"] and form["scheduled_publish_time"] == [str(int(when.timestamp()))]
    assert form["description"] == ["Kenapa? #fakta"]
    assert all("PAGETOKEN" not in str(request.url) for request, _ in calls)
    assert taken_slots(paths.root.parent, "facebook.json") == [when] and taken_slots(paths.root.parent) == []
    assert read_json(paths.root / "facebook.json")["video_id"] == "999"
    with pytest.raises(PipelineError, match="udah pernah"):
        facebook.upload_reel(paths, "x", when, "PAGETOKEN", client)
    assert len(calls) == 4


def test_upload_prefers_cut_version(paths):
    (paths.root / "facebook.mp4").write_bytes(b"potongan")
    client, calls = fake()
    facebook.upload_reel(paths, "x", None, "PAGETOKEN", client)
    assert calls[2][1] == b"potongan" and calls[2][0].headers["file_size"] == "8"


def test_upload_failure_hides_token_and_leaves_no_record(paths):
    with pytest.raises(PipelineError) as exc:
        facebook.upload_reel(paths, "x", None, "PAGETOKEN", fake(fail="video-upload")[0])
    assert "PAGETOKEN" not in str(exc.value) and not (paths.root / "facebook.json").exists()


def test_upload_rejects_schedule_past_29_days(paths):
    client, calls = fake()
    with pytest.raises(PipelineError, match="29 hari"):
        facebook.upload_reel(paths, "x", datetime.now(WIB) + timedelta(days=30), "PAGETOKEN", client)
    assert calls == []
