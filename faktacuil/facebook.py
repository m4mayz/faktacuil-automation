"""Upload terjadwal ke Reels Halaman Facebook lewat Reels Publishing API resmi (D-096)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

import httpx

from faktacuil.errors import PipelineError
from faktacuil.store import RunPaths, read_json, write_json_atomic
from faktacuil.youtube import WIB, set_env_value

GRAPH = "https://graph.facebook.com/v27.0"
TOKEN_ENV = "FACEBOOK_PAGE_TOKEN"
SCOPES = {"pages_show_list", "pages_read_engagement", "pages_manage_posts"}
MAX_AHEAD = timedelta(days=29)
LOGIN_HINT = "Jalanin: uv run faktacuil login facebook"


def make_client() -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(300, connect=30))


def _call(client: httpx.Client, method: str, url: str, token: str, **kwargs: Any) -> dict:
    """Token cuma lewat header, dan pesan error nggak pernah nyebut URL atau header-nya."""
    headers = {"Authorization": f"OAuth {token}", **kwargs.pop("headers", {})}
    try:
        response = client.request(method, url, headers=headers, **kwargs)
    except httpx.HTTPError as exc:
        raise PipelineError("facebook", f"Koneksi ke Facebook putus ({type(exc).__name__}). Kalau lagi upload, cek "
                            "Meta Business Suite dulu sebelum ngulang.") from None
    try:
        data = response.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if response.is_error or "error" in data:
        error = data.get("error")
        detail = error.get("message", "") if isinstance(error, dict) else ""
        raise PipelineError("facebook", f"Facebook nolak ({response.status_code}): {detail}".replace(token, "***"))
    return data


def login(user_token: str, env_file: Path, client: httpx.Client) -> str:
    """Tukar token user jangka panjang jadi token Halaman, simpan ke .env. Balikin nama Halaman."""
    user_token = user_token.strip()
    if not user_token:
        raise PipelineError("facebook", "Token-nya kosong.")
    pages = _call(client, "GET", f"{GRAPH}/me/accounts", user_token,
                  params={"fields": "id,name,access_token", "limit": 100}).get("data") or []
    if len(pages) != 1:
        names = ", ".join(page["name"] for page in pages) or "nggak ada"
        raise PipelineError("facebook", f"Token harus punya akses ke tepat 1 Halaman (sekarang: {names}). "
                            "Generate ulang dan centang Halaman FaktaCuil aja.")
    token = pages[0]["access_token"]
    info = _call(client, "GET", f"{GRAPH}/debug_token", token, params={"input_token": token}).get("data") or {}
    missing = SCOPES - set(info.get("scopes") or [])
    if missing:
        raise PipelineError("facebook", f"Izin token kurang: {', '.join(sorted(missing))}")
    if info.get("expires_at") != 0:
        raise PipelineError("facebook", "Token Halaman masih jangka pendek. Klik Extend Access Token di Access Token "
                            "Debugger, terus pakai token hasilnya.")
    set_env_value(env_file, TOKEN_ENV, token)
    return pages[0]["name"]


def load_caption(paths: RunPaths) -> str:
    path = paths.root / "facebook-caption.txt"
    text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    if not text:
        raise PipelineError("facebook", f"{path} belum ada atau kosong. Agent harus nulis caption-nya dulu.")
    return text


def upload_reel(paths: RunPaths, caption: str, publish_at: datetime | None, token: str, client: httpx.Client) -> dict:
    """Upload facebook.mp4 (versi tanpa CTA like) kalau ada, selain itu final.mp4. publish_at None = langsung public."""
    out = paths.root / "facebook.json"
    if out.exists():
        raise PipelineError("facebook", f"Video ini udah pernah di-upload: {read_json(out).get('url', '?')}. "
                            f"Mau upload ulang? Hapus {out} dulu.")
    cut = paths.root / "facebook.mp4"
    video = cut if cut.exists() else paths.final_mp4
    if not video.exists():
        raise PipelineError("facebook", f"{video} belum ada. Render dulu.")
    if not token.strip():
        raise PipelineError("facebook", f"Belum login Facebook. {LOGIN_HINT}")
    if publish_at and publish_at > datetime.now(WIB) + MAX_AHEAD:
        raise PipelineError("facebook", "Facebook cuma nerima jadwal maksimal 29 hari ke depan.")
    page = _call(client, "GET", f"{GRAPH}/me", token, params={"fields": "id,name"})
    video_id = _call(client, "POST", f"{GRAPH}/{page['id']}/video_reels", token, data={"upload_phase": "start"})["video_id"]
    with video.open("rb") as fh:
        sent = _call(client, "POST", f"https://rupload.facebook.com/video-upload/v27.0/{video_id}", token, content=fh,
                     headers={"offset": "0", "file_size": str(video.stat().st_size),
                              "Content-Type": "application/octet-stream"})
    if not sent.get("success"):
        raise PipelineError("facebook", "File-nya nggak keterima utuh. Belum ada yang dijadwalin, aman diulang.")
    finish = {"upload_phase": "finish", "video_id": video_id, "description": caption, "video_state": "PUBLISHED"}
    if publish_at:
        finish |= {"video_state": "SCHEDULED", "scheduled_publish_time": str(int(publish_at.timestamp()))}
    if not _call(client, "POST", f"{GRAPH}/{page['id']}/video_reels", token, data=finish).get("success"):
        raise PipelineError("facebook", "Facebook nggak konfirmasi jadwalnya. Cek Meta Business Suite sebelum ngulang.")
    uploaded = datetime.now(WIB)
    data = {
        "video_id": video_id,
        "url": f"https://www.facebook.com/reel/{video_id}",
        "page": page["name"],
        "publish_at": (publish_at or uploaded).astimezone(WIB).isoformat(timespec="seconds"),
        "uploaded_at": uploaded.isoformat(timespec="seconds"),
        "channel": "faktacuil",
    }
    write_json_atomic(out, data)
    return data
