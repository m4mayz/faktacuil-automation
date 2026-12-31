"""Entry point: `uv run faktacuil run <video> [--from STEP]`, `check-script`, `brief`, `upload`, dll."""

from __future__ import annotations

import argparse
import getpass
import re
import sys
from datetime import datetime

from faktacuil import tunnel as tunnel_mod
from faktacuil.config import (
    CACHE_DIR,
    DEFAULT_CHANNEL,
    PROJECT_ROOT,
    RUNS_DIR,
    Settings,
    load_settings,
    missing_env,
    settings_for_mode,
)
from faktacuil.errors import AwaitingInput, PipelineError
from faktacuil.faktacuil import VOICE_SAMPLE_TEXT_ID
from faktacuil.ffmpeg import audio_duration
from faktacuil.net import make_client
from faktacuil.pipeline import ALL_STEPS, run_pipeline
from faktacuil.providers.elevenlabs import ElevenLabsTTS, list_voices
from faktacuil.store import write_bytes_atomic
from faktacuil.text import words

VOICE_SAMPLE_DIR = CACHE_DIR / "voice-samples"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="faktacuil", description="Pipeline shorts: naskah ulang + TTS + klip manual")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Bikin video dari 1 YouTube Shorts source")
    run.add_argument("video", help="Video ID atau URL YouTube")
    run.add_argument("--from", dest="from_step", choices=ALL_STEPS, help="Ulang dari step ini (source/tts dikunci kalau voice.mp3 udah ada)")
    run.add_argument("--no-render", action="store_true", help="Berhenti setelah timeline.json, buat review di Remotion Studio")
    run.add_argument("--mode", choices=[DEFAULT_CHANNEL], help="Cuma FaktaCuil (opsional)")
    run.add_argument("--fps", type=int, choices=[30, 60], default=None,
                     help="Default: FaktaCuil 60 (klip diinterpolasi RIFE) kalau step fetch jalan, selain itu 30")
    check = sub.add_parser("check-script", help="Cek runs/<id>/script.json yang ditulis agent")
    check.add_argument("video", help="Video ID atau URL YouTube source")
    sub.add_parser("voices", help="List voice ElevenLabs di akun lu")
    sample = sub.add_parser("voice-sample", help="Bikin sampel suara FaktaCuil buat milih voice (pakai kredit ElevenLabs)")
    sample.add_argument("voice_id")
    sample.add_argument("--name", required=True, help="Nama file sampel, huruf kecil/angka/strip")
    login = sub.add_parser("login", help="Login YouTube atau Facebook buat upload (token disimpan di .env)")
    login.add_argument("platform", choices=["youtube", "facebook"])
    login.add_argument("--channel", choices=[DEFAULT_CHANNEL], default=DEFAULT_CHANNEL,
                       help="Cuma FaktaCuil (opsional)")
    next_slot = sub.add_parser("next-slot", help="Slot jadwal kosong berikutnya (FaktaCuil: 09.00/12.00/19.00 WIB, 1 video per hari)")
    next_slot.add_argument("--channel", choices=[DEFAULT_CHANNEL], default=DEFAULT_CHANNEL,
                           help="Cuma FaktaCuil (opsional)")
    next_slot.add_argument("--to", choices=["youtube", "facebook"], default="youtube", help="Jadwal tiap platform dihitung sendiri")
    upload = sub.add_parser("upload", help="Upload final.mp4 ke YouTube atau Reels Facebook sebagai video terjadwal")
    upload.add_argument("--to", choices=["youtube", "facebook"], default="youtube")
    upload.add_argument("video", help="Video ID atau URL YouTube source")
    when = upload.add_mutually_exclusive_group(required=True)
    when.add_argument("--at", help='Jam tayang WIB, format "YYYY-MM-DD HH:MM"')
    when.add_argument("--now", action="store_true", help="Langsung public sekarang, tanpa jadwal")
    brief = sub.add_parser("brief", help="Buka halaman brief buat ngisi link klip (mode manual)")
    brief.add_argument("video", help="Video ID atau URL YouTube")
    brief.add_argument("--port", type=int, default=None, help="Port lokal (default BRIEF_PORT)")
    brief.add_argument("--lan", action="store_true", help=argparse.SUPPRESS)
    brief.add_argument("--no-ngrok", action="store_true", help="Jangan buka tunnel ngrok (cuma lokal/LAN)")
    tunnel = sub.add_parser("tunnel", help="Buka tunnel ngrok ber-password ke port lokal, misal 3000 buat Studio")
    tunnel.add_argument("port", type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings()
        if args.command == "voices":
            return _print_voices(settings)
        if args.command == "voice-sample":
            return _voice_sample(args, settings)
        if args.command == "check-script":
            return _check_script(args, settings)
        if args.command == "login":
            return _login(args, settings)
        if args.command == "brief":
            return _brief(args, settings)
        if args.command == "tunnel":
            return _tunnel(args, settings)
        if args.command == "next-slot":
            return _next_slot(args, settings)
        if args.command == "upload":
            return _upload(args, settings)
        paths = run_pipeline(
            args.video, settings=settings, from_step=args.from_step, no_render=args.no_render,
            mode=args.mode, fps=args.fps,
        )
        if args.no_render:
            print(
                f"Timeline siap: {paths.timeline_json}\nReview: cd remotion && npx remotion studio src/index.ts "
                f"--public-dir=../runs/{paths.root.name} --props=../runs/{paths.root.name}/timeline.json"
            )
        else:
            print(f"Selesai: {paths.final_mp4}")
        return 0
    except AwaitingInput as exc:
        print(f"Nunggu input: {exc.message}")
        return 3
    except PipelineError as exc:
        print(f"Error {exc}", file=sys.stderr)
        return 1


def _check_script(args: argparse.Namespace, settings: Settings) -> int:
    from faktacuil.steps.script import (
        check_script_file,
        load_script,
        narration_word_range,
    )
    from faktacuil.steps.source import parse_video_id
    from faktacuil.store import RunPaths, read_json
    from faktacuil.text import words

    paths = RunPaths(RUNS_DIR / parse_video_id(args.video))
    if not paths.source_json.exists():
        raise PipelineError("check-script", f"{paths.source_json} belum ada. Jalanin dulu: faktacuil run {paths.root.name}")
    settings = settings_for_mode(settings, load_script(paths).narration_mode)  # rentang kata sama kayak pipeline
    source = read_json(paths.source_json)
    problems = check_script_file(paths, source, video_speed=settings.video_speed)
    if problems:
        print("\n".join(f"- {p}" for p in problems))
        return 1
    script = read_json(paths.script_json)
    count = len(words(" ".join(b["text"] for b in script["beats"])))
    target, _, _ = narration_word_range(load_script(paths), settings.video_speed)
    print(f"OK: naskah lolos cek ({count} kata, target {target})")
    return 0


def _print_voices(settings: Settings) -> int:
    missing = missing_env(settings, ["ELEVENLABS_API_KEYS"])
    if missing:
        raise PipelineError("voices", "Isi dulu di .env: " + ", ".join(missing))
    for voice in list_voices(settings.elevenlabs_api_keys, make_client()):
        labels = ", ".join(f"{key}={value}" for key, value in voice["labels"].items())
        print(f"{voice['voice_id']}  {voice['name']}  {labels}")
    return 0


def _voice_sample(args: argparse.Namespace, settings: Settings) -> int:
    if not re.fullmatch(r"[a-z0-9-]{1,40}", args.name):
        raise PipelineError("voice-sample", "--name cuma boleh huruf kecil, angka, dan strip (maks 40 karakter)")
    target = VOICE_SAMPLE_DIR / f"{args.name}.mp3"
    if target.exists():
        raise PipelineError("voice-sample", f"{target} udah ada, sampel nggak di-generate ulang")
    missing = missing_env(settings, ["ELEVENLABS_API_KEYS"])
    if missing:
        raise PipelineError("voice-sample", "Isi dulu di .env: " + ", ".join(missing))
    tts = ElevenLabsTTS(settings.elevenlabs_api_keys, args.voice_id, "eleven_v3", make_client(), stability=0.5, delivery_tag="")
    audio, _ = tts.synthesize(VOICE_SAMPLE_TEXT_ID)
    write_bytes_atomic(target, audio)
    duration = audio_duration(target)
    print(f"Sampel: {target}")
    print(f"Teks: {len(VOICE_SAMPLE_TEXT_ID)} karakter, durasi {duration:.2f} detik")
    print(f"kata/detik mentah: {len(words(VOICE_SAMPLE_TEXT_ID)) / duration:.2f}")
    return 0


def _login(args: argparse.Namespace, settings: Settings) -> int:
    from faktacuil import facebook, youtube

    if args.platform == "facebook":
        with facebook.make_client() as client:
            page = facebook.login(getpass.getpass("Paste token user (nggak bakal kelihatan), terus Enter: "),
                                  PROJECT_ROOT / ".env", client)
        print(f"Facebook: login berhasil, Halaman: {page}")
        return 0
    token = youtube.login(settings.youtube_client_secret_json, PROJECT_ROOT / ".env")
    channel_id, title = youtube.channel_info(youtube.service(token))
    print("YouTube: login berhasil, token FaktaCuil disimpan di .env (YOUTUBE_TOKEN_JSON_FAKTACUIL)")
    print(f"Channel: {title} ({channel_id})")
    print("Cek ini channel FaktaCuil, terus isi Settings.faktacuil_youtube_channel_id.")
    return 0


def _lan_ip() -> str:
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _next_slot(args: argparse.Namespace, settings: Settings) -> int:
    from faktacuil import youtube

    slot = youtube.next_slot(youtube.taken_slots(RUNS_DIR, f"{args.to}.json"), datetime.now(youtube.WIB), settings.faktacuil_slot_hours)
    print(slot.strftime("%Y-%m-%d %H:%M"))
    return 0


def _upload(args: argparse.Namespace, settings: Settings) -> int:
    from faktacuil import facebook, youtube
    from faktacuil.steps.source import parse_video_id
    from faktacuil.store import RunPaths

    paths = RunPaths(RUNS_DIR / parse_video_id(args.video))
    publish_at = None if args.now else youtube.parse_publish_at(args.at, datetime.now(youtube.WIB))
    mode = youtube.run_mode(paths)
    if mode != "faktacuil":
        raise PipelineError("upload", f"narration_mode {mode!r} bukan FaktaCuil; repo ini cuma upload ke channel FaktaCuil.")

    when = "langsung public" if args.now else f"tayang {args.at} WIB"
    if args.to == "facebook":
        with facebook.make_client() as client:
            data = facebook.upload_reel(paths, facebook.load_caption(paths), publish_at, settings.facebook_page_token, client)
        print(f"Ke-upload ke Halaman {data['page']}, {when}\n  Reels: {data['url']}")
        return 0
    meta = youtube.load_meta(paths)

    def make_service():
        if not settings.youtube_token_json_faktacuil.strip():
            raise PipelineError("youtube", f"Belum login channel FaktaCuil. {youtube.FAKTACUIL_LOGIN_HINT}")
        return youtube.service(settings.youtube_token_json_faktacuil)

    data = youtube.upload_video(paths, meta, publish_at, make_service, print,
                                expected_channel_id=settings.faktacuil_youtube_channel_id)
    print(f"Ke-upload, {when}\n  Video : {data['url']}\n  Studio: {data['studio_url']}")
    return 0


def _brief(args: argparse.Namespace, settings: Settings) -> int:
    import httpx

    from faktacuil.audio import SFX_DIR
    from faktacuil.brief.prefetch import Prefetcher
    from faktacuil.brief.server import link_urls, make_server
    from faktacuil.config import CACHE_DIR
    from faktacuil.manual.links import load_links
    from faktacuil.manual.obtain import Obtainer
    from faktacuil.manual.og import DESKTOP_UA
    from faktacuil.providers.manual import REQUEST_FILE
    from faktacuil.steps.source import parse_video_id
    from faktacuil.store import RunPaths

    paths = RunPaths(RUNS_DIR / parse_video_id(args.video))
    # Mode suara: provider manual lagi nunggu upload, plan belum bisa dibikin.
    voice_mode = (not paths.shots_plan_json.exists() and (paths.root / REQUEST_FILE).exists()
                  and not paths.voice_mp3.exists())
    if not paths.shots_plan_json.exists() and not voice_mode:
        raise PipelineError("brief", f"Plan belum ada. Jalanin dulu: faktacuil run {paths.root.name} --no-render")
    client = prefetcher = None
    if voice_mode:
        server = make_server(paths, args.port or settings.brief_port, host="0.0.0.0")
    else:
        # Link yang disimpan langsung di-download di background (cache sama kayak fetch), biar fetch tinggal motong.
        client = httpx.Client(headers={"User-Agent": DESKTOP_UA}, timeout=httpx.Timeout(120.0, connect=15.0),
                              follow_redirects=True)
        prefetcher = Prefetcher(paths, Obtainer(CACHE_DIR / "manual", client, log=print).obtain, log=print)
        server = make_server(paths, args.port or settings.brief_port, host="0.0.0.0", prefetcher=prefetcher,
                             sfx_dir=SFX_DIR, media_dir=CACHE_DIR / "manual")  # port bentrok = berhenti di sini
        prefetcher.start()
        prefetcher.enqueue(link_urls(load_links(paths.links_json)), retry_failed=True)
    port = server.server_address[1]
    lan_ip = _lan_ip()
    link = None
    if not args.no_ngrok:
        try:
            link = tunnel_mod.start_tunnel(port, settings.ngrok_basic_auth)
        except PipelineError as exc:  # brief tetap jalan lokal/LAN, tapi kasih tau kenapa ngrok nggak kebuka
            print(f"  ngrok gagal: {exc.message}")
    print(f"Brief {paths.root.name} (akses LAN/HP aktif):")
    if link:
        print(f"  Internet : {link.url} (login pakai NGROK_BASIC_AUTH)")
    print(f"  HP / LAN : http://{lan_ip}:{port}")
    print(f"  Lokal PC : http://127.0.0.1:{port}")
    print("  (Ctrl+C buat stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if link:
            link.stop()
        if prefetcher:
            prefetcher.stop()
        if client:
            client.close()
    return 0


def _tunnel(args: argparse.Namespace, settings: Settings) -> int:
    link = tunnel_mod.start_tunnel(args.port, settings.ngrok_basic_auth)
    print(f"Port {args.port} kebuka di: {link.url} (login pakai NGROK_BASIC_AUTH)")
    print("  (Ctrl+C buat stop)")
    try:
        link.proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        link.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
