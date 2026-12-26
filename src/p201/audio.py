"""Inspect and mix user-provided audio. No audio/music is generated here."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

from .models import AudioSpec
from .store import Store


def probe_audio(store: Store, media_id: str) -> dict:
    meta = store.media(media_id)
    if not meta["mime"].startswith(("audio/", "video/")):
        raise ValueError("Choose an audio file or a video containing an audio stream")
    cached = store.setting("audio_info_" + media_id)
    if cached:
        return cached
    result = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-v",
            "info",
            "-i",
            str(store.media_path(media_id)),
            "-t",
            "0.01",
            "-map",
            "0:a:0",
            "-f",
            "null",
            "-",
        ],
        check=False,
        capture_output=True,
        timeout=20,
    )
    detail = result.stderr.decode(errors="replace")
    if result.returncode or "Audio:" not in detail:
        raise ValueError("No readable audio stream: " + detail[-1000:])
    duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", detail)
    rate_match = re.search(r"(\d+) Hz", detail)
    codec_match = re.search(r"Audio:\s*([A-Za-z0-9_]+)", detail)
    duration = None
    if duration_match:
        h, m, s = map(float, duration_match.groups())
        duration = h * 3600 + m * 60 + s
    info = {
        "media_id": media_id,
        "filename": meta["filename"],
        "duration": duration,
        "sample_rate": int(rate_match[1]) if rate_match else None,
        "codec": codec_match[1] if codec_match else None,
        "verified_audio_stream": True,
    }
    store.set_setting("audio_info_" + media_id, info)
    return info


def resolve_duration(store: Store, audio: AudioSpec, timeline_duration: float) -> float:
    info = probe_audio(store, audio.media_id)
    remaining = timeline_duration - audio.start_seconds
    if remaining <= 0:
        raise ValueError(f"{audio.label}: audio starts at or after the picture timeline ends")
    available = info["duration"] - audio.trim_in if info["duration"] is not None else remaining
    if available <= 0:
        raise ValueError(f"{audio.label}: trim-in is beyond the audio source duration")
    if audio.duration is not None and audio.duration > available + 0.05:
        raise ValueError(f"{audio.label}: selected duration exceeds source after trim-in")
    duration = min(audio.duration or available, available, remaining)
    if audio.fade_in > duration or audio.fade_out > duration:
        raise ValueError(f"{audio.label}: a fade is longer than the audible clip")
    return duration


def mix_audio(store: Store, picture: Path, tracks: list[AudioSpec], duration: float) -> Path:
    if not tracks:
        return picture
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-i", str(picture)]
    filters, labels = [], []
    for index, audio in enumerate(tracks, 1):
        clip_duration = resolve_duration(store, audio, duration)
        command += ["-i", str(store.media_path(audio.media_id))]
        chain = [
            f"atrim=start={audio.trim_in}:duration={clip_duration}",
            "asetpts=PTS-STARTPTS",
            "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo",
            f"volume={audio.gain_db}dB",
        ]
        if audio.fade_in:
            chain.append(f"afade=t=in:st=0:d={audio.fade_in}")
        if audio.fade_out:
            chain.append(f"afade=t=out:st={clip_duration - audio.fade_out}:d={audio.fade_out}")
        chain.append(f"adelay=delays={round(audio.start_seconds * 1000)}:all=1")
        filters.append(f"[{index}:a:0]" + ",".join(chain) + f"[a{index}]")
        labels.append(f"[a{index}]")
    filters.append(
        "".join(labels) + f"amix=inputs={len(tracks)}:duration=longest:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.95:level=0:latency=1,apad=whole_dur={duration},atrim=duration={duration}[mix]"
    )
    output = picture.with_name("preview_with_audio.mp4")
    command += [
        "-filter_complex",
        ";".join(filters),
        "-map",
        "0:v:0",
        "-map",
        "[mix]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-t",
        str(duration),
        "-movflags",
        "+faststart",
        str(output),
    ]
    try:
        subprocess.run(command, capture_output=True, check=True, timeout=240)
    except subprocess.CalledProcessError as exc:
        raise ValueError("Audio mix failed: " + exc.stderr.decode(errors="replace")[-1600:]) from exc
    return output
