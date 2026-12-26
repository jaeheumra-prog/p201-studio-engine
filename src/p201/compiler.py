"""Deterministic baseline planner and transparent prompt composition."""

import re

from .models import ActionSpec, CameraSpec, ProjectSpec, SceneSpec, SequenceSpec, ShotSpec, StyleSpec, uid

STUDIO_STYLE = StyleSpec(camera="restrained camera movement", texture="natural material detail")


def effective_style(project: ProjectSpec, shot: ShotSpec) -> dict:
    scene = next(s for s in project.scenes if s.scene_id == shot.scene_id)
    sequence = next(s for s in project.sequences if s.sequence_id == scene.sequence_id)
    asset = next((a for a in project.assets if a.asset_id == shot.style), None)
    result = STUDIO_STYLE.model_dump()
    for layer in [
        project.style,
        sequence.style_override,
        scene.style_override,
        asset.style if asset and asset.style else StyleSpec(),
        shot.style_override,
    ]:
        result.update({k: v for k, v in layer.model_dump().items() if v})
    return result


def compile_prompt(project: ProjectSpec, shot: ShotSpec, adapter="mock") -> dict:
    style = effective_style(project, shot)
    assets = {a.asset_id: a for a in project.assets}
    parts = []
    if project.world.setting or project.world.era:
        parts.append(f"World: {project.world.era}; {project.world.setting}")
    if project.world.rules:
        parts.append("World rules: " + "; ".join(project.world.rules))
    parts.append(f"Intent: {shot.narrative_intent or shot.title}")
    for asset_id in shot.characters:
        a = assets[asset_id]
        desc = [a.description]
        if a.character:
            desc += [a.character.appearance, a.character.costume]
        parts.append(f"Character [{a.asset_id} v{a.version}] {a.name}: " + "; ".join(filter(None, desc)))
    if shot.environment:
        a = assets[shot.environment]
        desc = [a.description]
        if a.environment:
            desc += list(a.environment.model_dump().values())
        parts.append(f"Environment [{a.asset_id} v{a.version}]: " + "; ".join(filter(None, desc)))
    if shot.action.description:
        parts.append(
            f"Action: {shot.action.subject} {shot.action.description}; emotion: {shot.action.emotion}"
        )
    c = shot.camera
    parts.append(f"Camera intent: {c.shot_size}, {c.focal_length_mm:g}mm, {c.movement}, {c.angle}")
    parts.append(f"Lighting: {shot.lighting.key or style['lighting']}; fill: {shot.lighting.fill}")
    parts += [f"{key.title()}: {value}" for key, value in style.items() if value and key != "negative"]
    parts.append(f"Output intent: {shot.duration:g}s, {shot.fps}fps, {shot.aspect_ratio}")
    warnings = ["Camera and duration fields express intent; exact model adherence is not guaranteed."]
    if adapter == "mock":
        warnings.append("Mock produces labelled storyboard placeholders, not AI-generated footage.")
    refs = {k: v for k, v in shot.references.model_dump().items() if v}
    for asset_id in shot.characters + ([shot.environment] if shot.environment else []):
        if assets[asset_id].references:
            refs[asset_id] = assets[asset_id].references
    return {
        "prompt": "\n".join(parts),
        "negative_prompt": style["negative"],
        "style": style,
        "references": refs,
        "adapter": adapter,
        "warnings": warnings,
    }


def route(shot: ShotSpec):
    workflow = shot.generation.workflow
    reason = "Explicit shot workflow"
    if shot.references.depth or shot.references.pose:
        workflow, reason = "3d_guided", "Depth or pose conditions supplied"
    elif shot.references.source_video:
        workflow, reason = "video_to_video", "Source video supplied"
    elif shot.references.start_frame:
        workflow, reason = "image_to_video", "Approved start frame supplied"
    return {
        "workflow": workflow,
        "reason": reason,
        "recommended_adapter": "manual" if workflow == "conventional_cg" else "comfyui",
        "warnings": [
            "Use a ComfyUI workflow with matching conditioning nodes; routing alone does not connect them."
        ],
    }


def plan_script(project: ProjectSpec, script: str, shot_seconds: float = 4):
    """Heading/paragraph heuristic, intentionally labelled as baseline (no LLM claim)."""
    blocks = re.split(
        r"\n\s*\n|(?=^(?:INT\.|EXT\.|INT/EXT\.|장면\s*\d|씬\s*\d))", script.strip(), flags=re.MULTILINE
    )
    blocks = [b.strip() for b in blocks if b.strip()]
    if not blocks:
        raise ValueError("Enter a script before planning")
    if len(blocks) > 100:
        raise ValueError("At most 100 scene blocks per plan")
    seq = SequenceSpec(title="Script breakdown")
    scenes, shots = [], []
    for block in blocks:
        lines = block.splitlines()
        scene = SceneSpec(
            sequence_id=seq.sequence_id, title=lines[0][:120], script=block, location=lines[0][:120]
        )
        scenes.append(scene)
        sentences = [
            s.strip() for s in re.split(r"(?<=[.!?。])\s+|\n", "\n".join(lines[1:]) or block) if s.strip()
        ]
        for index, sentence in enumerate(sentences[:12]):
            shots.append(
                ShotSpec(
                    scene_id=scene.scene_id,
                    title=sentence[:100],
                    duration=shot_seconds,
                    narrative_intent=sentence,
                    action=ActionSpec(description=sentence),
                    camera=CameraSpec(shot_size="wide" if index == 0 else "medium"),
                )
            )
    return {
        "planner": "deterministic_baseline",
        "sequences": [seq.model_dump()],
        "scenes": [s.model_dump() for s in scenes],
        "shots": [s.model_dump() for s in shots],
        "warnings": ["Heuristic breakdown. Director review required; no LLM or image model was called."],
    }


def demo_project():
    from .models import AssetSpec, CharacterSpec, EnvironmentSpec, TimelineClip, WorldSpec

    project = ProjectSpec(
        project_id=uid("OBL"),
        title="OBLIVIATE",
        genre="Mystery / Dark fantasy",
        logline="A detective follows a forgotten trace through a fogbound city.",
        world=WorldSpec(era="1895", setting="London, foggy cobblestone alley"),
        style=StyleSpec(
            palette="muted charcoal, cold blue, warm amber",
            lighting="gaslight and moonlight",
            lens="anamorphic",
            texture="subtle film grain",
            negative="text overlays, inconsistent costume",
        ),
    )
    seq = SequenceSpec(sequence_id="SEQ_01", title="The forgotten trace")
    scene = SceneSpec(
        scene_id="SC_01",
        sequence_id=seq.sequence_id,
        title="London alley / Night",
        script="EXT. LONDON ALLEY — NIGHT\nFog drifts over the stones.\nEdmund turns toward a sound.\nA wooden wand lies in the rain.",
    )
    project.sequences.append(seq)
    project.scenes.append(scene)
    project.script = scene.script
    project.assets.extend(
        [
            AssetSpec(
                asset_id="CHAR_EDMUND",
                kind="character",
                name="Edmund",
                description="Victorian detective",
                character=CharacterSpec(
                    appearance="Dark hair, clean-shaven, watchful eyes",
                    costume="Charcoal wool coat",
                    identity_locked=True,
                ),
            ),
            AssetSpec(
                asset_id="ENV_LONDON_ALLEY",
                kind="environment",
                name="London alley",
                description="Narrow wet cobblestone alley",
                environment=EnvironmentSpec(
                    layout="Brick walls and a distant arch",
                    materials="Wet stone, iron, brick",
                    time_of_day="night",
                ),
            ),
            AssetSpec(
                asset_id="STYLE_OBLIVIATE", kind="style", name="Obliviate visual bible", style=project.style
            ),
        ]
    )
    for i, (title, duration, size, action) in enumerate(
        [
            ("Establishing", 4, "wide", "Fog drifts across the alley"),
            ("Tracking", 3, "medium", "Walks slowly into the fog"),
            ("Reaction", 3, "close_up", "Turns toward a distant sound"),
            ("Insert", 2, "extreme_close_up", "Reaches for the wooden wand"),
        ],
        1,
    ):
        shot = ShotSpec(
            shot_id=f"OBL_SC01_SH{i:03}",
            scene_id=scene.scene_id,
            title=title,
            duration=duration,
            characters=["CHAR_EDMUND"] if i > 1 else [],
            environment="ENV_LONDON_ALLEY",
            style="STYLE_OBLIVIATE",
            narrative_intent=action,
            action=ActionSpec(subject="Edmund" if i > 1 else "Fog", description=action),
            camera=CameraSpec(shot_size=size, movement="slow_dolly_in" if i == 3 else "static"),
        )
        project.shots.append(shot)
        project.timeline.clips.append(TimelineClip(shot_id=shot.shot_id, duration=duration))
    return project
