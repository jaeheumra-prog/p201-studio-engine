"""Portable archives, OTIO interchange and picture/audio editorial previews."""

from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path

import imageio_ffmpeg
import opentimelineio as otio

from .adapters import MockAdapter
from .audio import mix_audio, resolve_duration
from .models import ProjectSpec, uid
from .store import Store


def media_ids(project):
    ids = {take.media_id for take in project.takes}
    ids.update(a.media_id for a in project.timeline.audio)
    for asset in project.assets:
        ids.update(asset.references)
    for shot in project.shots:
        ids.update(v for k, v in shot.references.model_dump().items() if v and k != "previous_shot")
    for run in project.runs:
        for key, value in run.workflow_snapshot.get("references", {}).items():
            if key == "previous_shot":
                continue
            if isinstance(value, list):
                ids.update(value)
            elif isinstance(value, str):
                ids.add(value)
    return ids


def archive_project(store: Store, project: ProjectSpec):
    output = store.exports_dir / f"{project.project_id}_r{project.revision}_{uid('BACKUP')}.zip"
    manifest = []
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("project.json", project.model_dump_json(indent=2))
        for media_id in sorted(media_ids(project)):
            meta = store.media(media_id)
            archive.write(store.media_path(media_id), f"media/{meta['stored_name']}")
            manifest.append(meta)
        archive.writestr(
            "manifest.json", json.dumps({"format": "p201-backup-1", "media": manifest}, indent=2)
        )
    return output


def export_otio(store: Store, project: ProjectSpec):
    timeline = otio.schema.Timeline(name=project.title)
    track = otio.schema.Track(name="Picture", kind=otio.schema.TrackKind.Video)
    takes = {t.take_id: t for t in project.takes}
    shots = {s.shot_id: s for s in project.shots}
    rate = project.timeline.fps
    for clip in project.timeline.clips:
        shot = shots[clip.shot_id]
        take = takes.get(clip.take_id or shot.approved_take_id)
        source = otio.opentime.TimeRange(
            otio.opentime.RationalTime(round(clip.trim_in * rate), rate),
            otio.opentime.RationalTime(round(clip.duration * rate), rate),
        )
        ref = (
            otio.schema.ExternalReference(target_url=f"media/{store.media(take.media_id)['stored_name']}")
            if take
            else otio.schema.MissingReference()
        )
        track.append(
            otio.schema.Clip(
                name=shot.title,
                media_reference=ref,
                source_range=source,
                metadata={"p201": {"shot_id": shot.shot_id, "take_id": take.take_id if take else None}},
            )
        )
    timeline.tracks.append(track)
    timeline_duration = sum(clip.duration for clip in project.timeline.clips)
    audio_rate = 48000
    for audio in project.timeline.audio:
        audio_duration = resolve_duration(store, audio, timeline_duration)
        a_track = otio.schema.Track(name=audio.kind, kind=otio.schema.TrackKind.Audio)
        if audio.start_seconds:
            a_track.append(
                otio.schema.Gap(
                    source_range=otio.opentime.TimeRange(
                        duration=otio.opentime.RationalTime(
                            round(audio.start_seconds * audio_rate), audio_rate
                        )
                    )
                )
            )
        a_track.append(
            otio.schema.Clip(
                name=audio.label,
                media_reference=otio.schema.ExternalReference(
                    target_url=f"media/{store.media(audio.media_id)['stored_name']}"
                ),
                source_range=otio.opentime.TimeRange(
                    otio.opentime.RationalTime(round(audio.trim_in * audio_rate), audio_rate),
                    otio.opentime.RationalTime(round(audio_duration * audio_rate), audio_rate),
                ),
                metadata={
                    "p201": {
                        "audio_id": audio.audio_id,
                        "gain_db": audio.gain_db,
                        "fade_in": audio.fade_in,
                        "fade_out": audio.fade_out,
                    }
                },
            )
        )
        timeline.tracks.append(a_track)
    return otio.adapters.write_to_string(timeline, "otio_json")


def render_preview(store: Store, project: ProjectSpec):
    if not project.timeline.clips:
        raise ValueError("Timeline is empty")
    if sum(c.duration for c in project.timeline.clips) > 600:
        raise ValueError("Preview is limited to 10 minutes")
    job_dir = store.exports_dir / uid("PREVIEW")
    job_dir.mkdir()
    executable = imageio_ffmpeg.get_ffmpeg_exe()
    shots = {s.shot_id: s for s in project.shots}
    takes = {t.take_id: t for t in project.takes}
    clips = []
    for index, clip in enumerate(project.timeline.clips):
        shot = shots[clip.shot_id]
        take = takes.get(clip.take_id or shot.approved_take_id)
        if take:
            source = store.media_path(take.media_id)
            mime = store.media(take.media_id)["mime"]
            if not mime.startswith(("image/", "video/")):
                raise ValueError("Timeline take must be an image or video")
            still = mime.startswith("image/")
        else:
            source = job_dir / f"placeholder_{index}.png"
            source.write_bytes(MockAdapter.storyboard(project, shot, shot.generation.seed))
            still = True
        target = job_dir / f"clip_{index:04}.mp4"
        command = [executable, "-y", "-v", "error"]
        if still:
            command += ["-loop", "1"]
        else:
            command += ["-ss", str(clip.trim_in)]
        command += [
            "-i",
            str(source),
            "-t",
            str(clip.duration),
            "-an",
            "-vf",
            f"scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={project.timeline.fps},tpad=stop_mode=clone:stop_duration={clip.duration}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            str(target),
        ]
        try:
            subprocess.run(command, capture_output=True, check=True, timeout=180)
        except subprocess.CalledProcessError as exc:
            raise ValueError(
                "FFmpeg could not read a timeline source: " + exc.stderr.decode(errors="replace")[-1200:]
            ) from exc
        clips.append(target)
    listing = job_dir / "clips.txt"
    # Filenames are generated locally and cannot contain quotes or user input.
    listing.write_text("\n".join(f"file '{p.name}'" for p in clips), encoding="utf-8")
    output = job_dir / "preview.mp4"
    subprocess.run(
        [
            executable,
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(listing),
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(output),
        ],
        check=True,
        capture_output=True,
        timeout=180,
    )
    return mix_audio(
        store, output, project.timeline.audio, sum(clip.duration for clip in project.timeline.clips)
    )


def import_archive(store: Store, content: bytes):
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > 10000 or sum(i.file_size for i in entries) > 1024**3:
            raise ValueError("Archive too large")
        if len({i.filename for i in entries}) != len(entries):
            raise ValueError("Duplicate archive entries")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("format") != "p201-backup-1":
            raise ValueError("Unsupported backup format")
        project_data = json.loads(archive.read("project.json"))
        original_project = ProjectSpec.model_validate(project_data)
        replacements = {}
        # Never extract paths from the ZIP. Only read validated manifest members.
        staged = []
        if not isinstance(manifest.get("media"), list):
            raise ValueError("Invalid media manifest")  # noqa: TRY004 -- malformed backup data maps to HTTP 422
        seen = set()
        for meta in manifest["media"]:
            if not isinstance(meta, dict) or not {"id", "filename", "stored_name", "size"}.issubset(meta):
                raise ValueError("Incomplete media manifest")
            if meta["id"] in seen:
                raise ValueError("Duplicate media IDs in manifest")
            seen.add(meta["id"])
            stored_name = meta["stored_name"]
            if Path(stored_name).name != stored_name or "/" in stored_name or "\\" in stored_name:
                raise ValueError("Invalid media path in archive")
            data = archive.read("media/" + stored_name)
            if len(data) != meta["size"]:
                raise ValueError("Media size mismatch")
            staged.append((meta, data))
        if media_ids(original_project) - seen:
            raise ValueError("Backup is missing referenced media")
        for meta, data in staged:
            new = store.add_media(meta["filename"], data)
            replacements[meta["id"]] = new["id"]

        def remap(obj):
            if isinstance(obj, dict):
                return {
                    key: (
                        {replacements.get(media_id, media_id): role for media_id, role in value.items()}
                        if key == "reference_roles" and isinstance(value, dict)
                        else remap(value)
                    )
                    for key, value in obj.items()
                }
            if isinstance(obj, list):
                return [remap(value) for value in obj]
            return replacements.get(obj, obj) if isinstance(obj, str) else obj

        project = ProjectSpec.model_validate(remap(project_data))
        project.project_id = uid("IMPORT")
        project.title = project.title[:189] + " (imported)"
        project.revision = 0
        return store.save(project, create=True)
