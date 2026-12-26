"""Versioned production protocol. Models are also exported as JSON Schema."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]


def uid(prefix: str) -> str:
    return prefix + "_" + uuid4().hex[:12]


def now() -> str:
    return datetime.now(UTC).isoformat()


class Protocol(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class StyleSpec(Protocol):
    palette: str = ""
    lighting: str = ""
    lens: str = ""
    texture: str = ""
    camera: str = ""
    negative: str = ""


class WorldSpec(Protocol):
    era: str = ""
    setting: str = ""
    rules: list[str] = Field(default_factory=list)


class CameraSpec(Protocol):
    shot_size: str = "medium"
    focal_length_mm: float = Field(default=50, gt=0, le=2000)
    movement: str = "static"
    angle: str = "eye_level"


class ActionSpec(Protocol):
    subject: str = ""
    description: str = ""
    emotion: str = ""


class LightingSpec(Protocol):
    key: str = ""
    fill: str = ""


class ReferenceSpec(Protocol):
    start_frame: str | None = None
    end_frame: str | None = None
    previous_shot: Identifier | None = None
    depth: str | None = None
    pose: str | None = None
    source_video: str | None = None


class WorkflowSpec(Protocol):
    workflow: Literal["text_to_video", "image_to_video", "3d_guided", "video_to_video", "conventional_cg"] = (
        "text_to_video"
    )
    quality_profile: Literal["draft", "final"] = "draft"
    candidate_count: int = Field(default=1, ge=1, le=8)
    seed: int = Field(default=201, ge=0, le=2**53 - 1)


class ShotSpec(Protocol):
    shot_id: Identifier = Field(default_factory=lambda: uid("SH"))
    scene_id: Identifier
    title: str = Field(default="Untitled shot", min_length=1, max_length=200)
    duration: float = Field(default=4, gt=0, le=120)
    fps: int = Field(default=24, ge=1, le=120)
    aspect_ratio: Literal["16:9", "9:16", "1:1", "2.39:1", "4:3"] = "16:9"
    narrative_intent: str = ""
    characters: list[Identifier] = Field(default_factory=list)
    environment: Identifier | None = None
    style: Identifier | None = None
    style_override: StyleSpec = Field(default_factory=StyleSpec)
    action: ActionSpec = Field(default_factory=ActionSpec)
    camera: CameraSpec = Field(default_factory=CameraSpec)
    lighting: LightingSpec = Field(default_factory=LightingSpec)
    references: ReferenceSpec = Field(default_factory=ReferenceSpec)
    generation: WorkflowSpec = Field(default_factory=WorkflowSpec)
    status: Literal["planned", "storyboard", "approved", "generating", "review", "final"] = "planned"
    approved_take_id: Identifier | None = None


class CharacterSpec(Protocol):
    appearance: str = ""
    costume: str = ""
    personality: str = ""
    voice: str = ""
    identity_locked: bool = False


class EnvironmentSpec(Protocol):
    layout: str = ""
    materials: str = ""
    time_of_day: str = ""


class AssetSpec(Protocol):
    asset_id: Identifier = Field(default_factory=lambda: uid("ASSET"))
    kind: Literal["character", "environment", "style", "prop", "audio", "workflow", "3d"]
    name: str = Field(min_length=1, max_length=200)
    version: int = Field(default=1, ge=1)
    description: str = ""
    character: CharacterSpec | None = None
    environment: EnvironmentSpec | None = None
    style: StyleSpec | None = None
    references: list[str] = Field(default_factory=list)
    reference_roles: dict[str, str] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class SequenceSpec(Protocol):
    sequence_id: Identifier = Field(default_factory=lambda: uid("SEQ"))
    title: str = "Sequence 01"
    style_override: StyleSpec = Field(default_factory=StyleSpec)


class SceneSpec(Protocol):
    scene_id: Identifier = Field(default_factory=lambda: uid("SC"))
    sequence_id: Identifier
    title: str = "Scene 01"
    script: str = ""
    location: str = ""
    emotional_arc: str = ""
    style_override: StyleSpec = Field(default_factory=StyleSpec)


class AudioSpec(Protocol):
    audio_id: Identifier = Field(default_factory=lambda: uid("AUD"))
    kind: Literal["dialogue", "sfx", "music", "ambience"] = "sfx"
    media_id: str
    label: str = Field(default="Audio", max_length=200)
    start_seconds: float = Field(default=0, ge=0, le=600)
    trim_in: float = Field(default=0, ge=0, le=86400)
    duration: float | None = Field(default=None, gt=0, le=600)
    gain_db: float = Field(default=0, ge=-60, le=12)
    fade_in: float = Field(default=0, ge=0, le=30)
    fade_out: float = Field(default=0, ge=0, le=30)


class ReviewSpec(Protocol):
    review_id: Identifier = Field(default_factory=lambda: uid("REV"))
    shot_id: Identifier
    take_id: Identifier
    decision: Literal["approve", "reject", "revise"]
    notes: str = ""
    preserve: list[str] = Field(default_factory=list)
    change: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=now)


class QCCheck(Protocol):
    name: str
    status: Literal["pass", "warning", "fail"]
    detail: str


class TechnicalQC(Protocol):
    checked_at: str = Field(default_factory=now)
    kind: Literal["technical_media_checks"] = "technical_media_checks"
    verdict: Literal["pass", "warning", "fail"]
    measurements: dict[str, str | int | float | None] = Field(default_factory=dict)
    expected: dict[str, str | int | float] = Field(default_factory=dict)
    checks: list[QCCheck] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class TakeSpec(Protocol):
    take_id: Identifier = Field(default_factory=lambda: uid("TAKE"))
    shot_id: Identifier
    run_id: Identifier | None = None
    media_id: str
    mime_type: str | None = None
    label: str = "Take"
    provider: str = "manual"
    prompt: str = ""
    seed: int | None = None
    technical_qc: TechnicalQC | None = None
    created_at: str = Field(default_factory=now)


class GenerationRun(Protocol):
    run_id: Identifier = Field(default_factory=lambda: uid("RUN"))
    shot_id: Identifier
    adapter: Literal["mock", "manual", "comfyui", "blender"] = "mock"
    status: Literal["queued", "running", "awaiting_import", "succeeded", "failed", "cancelled"] = "queued"
    prompt: str = ""
    negative_prompt: str = ""
    seed: int = 201
    provider_job_id: str | None = None
    workflow_snapshot: dict = Field(default_factory=dict)
    error: str | None = None
    cost: float | None = None
    currency: str = "USD"
    created_at: str = Field(default_factory=now)
    updated_at: str = Field(default_factory=now)


class TimelineClip(Protocol):
    shot_id: Identifier
    take_id: Identifier | None = None
    trim_in: float = Field(default=0, ge=0)
    duration: float = Field(default=4, gt=0, le=120)


class TimelineSpec(Protocol):
    fps: int = Field(default=24, ge=1, le=120)
    clips: list[TimelineClip] = Field(default_factory=list)
    audio: list[AudioSpec] = Field(default_factory=list, max_length=32)


class ProjectSpec(Protocol):
    schema_version: Literal["1.1"] = "1.1"
    project_id: Identifier = Field(default_factory=lambda: uid("PRJ"))
    title: str = Field(min_length=1, max_length=200)
    logline: str = ""
    genre: str = ""
    world: WorldSpec = Field(default_factory=WorldSpec)
    style: StyleSpec = Field(default_factory=StyleSpec)
    script: str = ""
    sequences: list[SequenceSpec] = Field(default_factory=list)
    scenes: list[SceneSpec] = Field(default_factory=list)
    shots: list[ShotSpec] = Field(default_factory=list)
    assets: list[AssetSpec] = Field(default_factory=list)
    takes: list[TakeSpec] = Field(default_factory=list)
    runs: list[GenerationRun] = Field(default_factory=list)
    reviews: list[ReviewSpec] = Field(default_factory=list)
    timeline: TimelineSpec = Field(default_factory=TimelineSpec)
    revision: int = Field(default=0, ge=0)
    updated_at: str = Field(default_factory=now)

    @model_validator(mode="before")
    @classmethod
    def upgrade_baseline(cls, value):
        if isinstance(value, dict) and value.get("schema_version") == "1.0":
            return {**value, "schema_version": "1.1"}
        return value

    @model_validator(mode="after")
    def validate_graph(self):
        groups = [
            (self.sequences, "sequence_id"),
            (self.scenes, "scene_id"),
            (self.shots, "shot_id"),
            (self.assets, "asset_id"),
            (self.takes, "take_id"),
            (self.runs, "run_id"),
            (self.reviews, "review_id"),
            (self.timeline.audio, "audio_id"),
        ]
        for items, key in groups:
            values = [getattr(x, key) for x in items]
            if len(values) != len(set(values)):
                raise ValueError(f"Duplicate {key}")
        seqs = {x.sequence_id for x in self.sequences}
        scenes = {x.scene_id for x in self.scenes}
        shots = {x.shot_id for x in self.shots}
        assets = {x.asset_id: x for x in self.assets}
        for asset in self.assets:
            if set(asset.reference_roles) - set(asset.references):
                raise ValueError("Asset reference roles must refer to registered references")
        takes = {x.take_id: x for x in self.takes}
        runs = {x.run_id: x for x in self.runs}
        for scene in self.scenes:
            if scene.sequence_id not in seqs:
                raise ValueError("Scene refers to missing sequence")
        for shot in self.shots:
            if shot.scene_id not in scenes:
                raise ValueError("Shot refers to missing scene")
            for asset_id, kind in [(a, "character") for a in shot.characters] + [
                (shot.environment, "environment"),
                (shot.style, "style"),
            ]:
                if asset_id and (asset_id not in assets or assets[asset_id].kind != kind):
                    raise ValueError(f"Missing or wrong-kind {kind} asset: {asset_id}")
            if shot.references.previous_shot and shot.references.previous_shot not in shots:
                raise ValueError("Missing previous shot")
            if shot.approved_take_id and (
                shot.approved_take_id not in takes or takes[shot.approved_take_id].shot_id != shot.shot_id
            ):
                raise ValueError("Approved take does not belong to shot")
        for take in self.takes:
            if take.shot_id not in shots or (take.run_id and take.run_id not in runs):
                raise ValueError("Take refers to missing shot or run")
        for run in self.runs:
            if run.shot_id not in shots:
                raise ValueError("Run refers to missing shot")
        for review in self.reviews:
            if review.take_id not in takes or takes[review.take_id].shot_id != review.shot_id:
                raise ValueError("Review take does not belong to shot")
        for clip in self.timeline.clips:
            if clip.shot_id not in shots or (
                clip.take_id and (clip.take_id not in takes or takes[clip.take_id].shot_id != clip.shot_id)
            ):
                raise ValueError("Timeline refers to missing or mismatched shot/take")
        return self


SCHEMAS = {
    c.__name__: c
    for c in [
        ProjectSpec,
        WorldSpec,
        CharacterSpec,
        EnvironmentSpec,
        StyleSpec,
        SceneSpec,
        SequenceSpec,
        ShotSpec,
        AssetSpec,
        AudioSpec,
        WorkflowSpec,
        GenerationRun,
        ReviewSpec,
        TimelineSpec,
        TechnicalQC,
    ]
}
