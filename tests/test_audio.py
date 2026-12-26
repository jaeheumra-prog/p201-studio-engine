import array
import io
import subprocess
import wave

import imageio_ffmpeg
import opentimelineio as otio
import pytest
from fastapi.testclient import TestClient

from p201.app import create_app
from p201.audio import probe_audio, resolve_duration
from p201.compiler import demo_project
from p201.exporter import archive_project, export_otio, import_archive, render_preview
from p201.models import AudioSpec, TimelineClip
from p201.store import Store


def click_fixture():
    # Two isolated nonmusical transients test sample timing and trim without any music.
    samples = array.array("h", [0] * 48000)
    samples[4800] = 24000
    samples[24000] = 12000
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes(samples.tobytes())
    return stream.getvalue()


def test_measured_audio_mix_and_timing(tmp_path):
    store = Store(tmp_path)
    media = store.add_media("clicks.wav", click_fixture())
    info = probe_audio(store, media["id"])
    assert info["duration"] == 1
    assert info["sample_rate"] == 48000
    p = demo_project()
    p.timeline.clips = [TimelineClip(shot_id=p.shots[0].shot_id, duration=1.25)]
    p.timeline.audio = [
        AudioSpec(
            media_id=media["id"],
            label="Timing test",
            kind="sfx",
            start_seconds=0.5,
            trim_in=0.25,
            duration=0.5,
            gain_db=-6,
        )
    ]
    video = render_preview(store, p)
    assert video.name == "preview_with_audio.mp4"
    decoded = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-i",
            str(video),
            "-map",
            "0:a:0",
            "-f",
            "s16le",
            "-ac",
            "1",
            "-ar",
            "8000",
            "-",
        ],
        capture_output=True,
        check=True,
        timeout=20,
    )
    samples = array.array("h")
    samples.frombytes(decoded.stdout)
    assert len(samples) >= 10000
    peak = max(range(len(samples)), key=lambda i: abs(samples[i]))
    assert abs(peak / 8000 - 0.75) < 0.03
    assert max(abs(value) for value in samples[: int(0.45 * 8000)]) < 20
    timeline = otio.adapters.read_from_string(export_otio(store, p), "otio_json")
    assert len(timeline.tracks) == 2
    assert timeline.tracks[1][0].duration().to_seconds() == 0.5
    clip = timeline.tracks[1][1]
    assert clip.source_range.start_time.to_seconds() == 0.25
    assert clip.source_range.duration.to_seconds() == 0.5
    assert clip.metadata["p201"]["gain_db"] == -6
    p = store.save(p, create=True)
    imported = import_archive(store, archive_project(store, p).read_bytes())
    assert imported.timeline.audio[0].media_id != media["id"]
    assert imported.timeline.audio[0].trim_in == 0.25


def test_audio_validation_and_api(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        p = client.post("/api/demo").json()
        upload = client.post("/api/media", files={"file": ("effect.wav", click_fixture(), "audio/wav")})
        assert upload.status_code == 201
        media_id = upload.json()["id"]
        info = client.get(f"/api/media/{media_id}/audio-info")
        assert info.status_code == 200 and info.json()["verified_audio_stream"]
        audio = {
            "media_id": media_id,
            "label": "Imported SFX",
            "start_seconds": 0.1,
            "duration": 0.5,
            "fade_in": 0.01,
            "fade_out": 0.01,
        }
        added = client.post(
            f"/api/projects/{p['project_id']}/audio", json={"audio": audio, "revision": p["revision"]}
        )
        assert added.status_code == 201, added.text
        assert added.json()["timeline"]["audio"][0]["label"] == "Imported SFX"
        p = added.json()
        exported = client.get(f"/api/projects/{p['project_id']}/export/otio")
        timeline = otio.adapters.read_from_string(exported.text, "otio_json")
        assert timeline.tracks[1][0].duration().to_seconds() == 0.1
        invalid = client.post(
            f"/api/projects/{p['project_id']}/audio",
            json={"audio": {**audio, "trim_in": 2}, "revision": p["revision"]},
        )
        assert invalid.status_code == 422
        invalid = client.post(
            f"/api/projects/{p['project_id']}/audio",
            json={"audio": {**audio, "gain_db": 80}, "revision": p["revision"]},
        )
        assert invalid.status_code == 422


def test_audio_fades_and_out_of_range(tmp_path):
    store = Store(tmp_path)
    media = store.add_media("effect.wav", click_fixture())
    with pytest.raises(ValueError, match="fade"):
        resolve_duration(store, AudioSpec(media_id=media["id"], duration=0.2, fade_out=0.3), 1)
    with pytest.raises(ValueError, match="ends"):
        resolve_duration(store, AudioSpec(media_id=media["id"], start_seconds=2), 1)
    with pytest.raises(ValueError, match="source"):
        resolve_duration(store, AudioSpec(media_id=media["id"], duration=2), 3)
