"""Run with Blender --background --factory-startup --disable-autoexec --python this_file -- ..."""

import argparse
import json
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Roughness"].default_value = 0.8
    return mat


def cube(name, location, scale, mat, index):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    obj.pass_index = index
    return obj


def run(request, output):
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output directory must be empty; choose a new folder")
    output.mkdir(parents=True, exist_ok=True)
    shot = request["shot"]
    options = request.get("options", {})
    width = max(256, min(int(options.get("width", 640)), 1280))
    numerator, denominator = map(float, shot.get("aspect_ratio", "16:9").split(":"))
    height = max(64, round(width * denominator / numerator / 2) * 2)
    samples = max(1, min(int(options.get("samples", 8)), 32))
    sample_count = max(1, min(int(options.get("frames", 1)), 8))
    scene = bpy.context.scene
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = int(shot.get("fps", 24))
    scene.render.film_transparent = False
    scene.render.use_stamp_filename = False
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.frame_start = 1
    scene.frame_end = max(1, round(float(shot["duration"]) * scene.render.fps))
    scene.world = bpy.data.worlds.new("P201 World")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.16, 0.18, 0.22, 1)
    background.inputs["Strength"].default_value = 0.35
    layer = scene.view_layers[0]
    layer.use_pass_z = True
    layer.use_pass_normal = True
    layer.use_pass_object_index = True
    ground_mat = material("Ground", (0.19, 0.22, 0.24))
    wall_mat = material("Environment blocks", (0.3, 0.33, 0.36))
    actor_mat = material("Actor placeholders", (0.6, 0.43, 0.23))
    cube("Ground", (0, 7, -0.15), (16, 36, 0.3), ground_mat, 100)
    ids = {"100": {"kind": "environment", "name": "Ground"}}
    rng = random.Random(shot.get("environment") or "P201_GENERIC_ENVIRONMENT")
    for side in [-1, 1]:
        for i in range(5):
            object_id = 200 + i + (10 if side > 0 else 0)
            block_height = rng.uniform(4, 7)
            name = f"Building_{side}_{i}"
            cube(
                name, (side * 4.4, i * 4 + 1, block_height / 2), (3.2, 3.6, block_height), wall_mat, object_id
            )
            ids[str(object_id)] = {"kind": "environment", "name": name, "asset_id": shot.get("environment")}
    characters = shot.get("characters") or []
    for i, asset_id in enumerate(characters):
        x = (i - (len(characters) - 1) / 2) * 1.2
        object_id = i + 1
        cube(f"{asset_id}_Body", (x, 3, 0.9), (0.55, 0.35, 1.4), actor_mat, object_id)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.23, location=(x, 3, 1.82))
        head = bpy.context.object
        head.name = f"{asset_id}_Head"
        head.pass_index = object_id
        head.data.materials.append(actor_mat)
        ids[str(object_id)] = {"kind": "character_placeholder", "asset_id": asset_id}
    light = bpy.data.lights.new("Key", "AREA")
    light.energy = 1200
    light.shape = "DISK"
    light.size = 7
    obj = bpy.data.objects.new("Key", light)
    scene.collection.objects.link(obj)
    obj.location = (1, -1, 7)
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = "P201_Camera"
    camera.data.lens = float(shot["camera"].get("focal_length_mm", 50))
    camera.data.sensor_width = 36
    camera.data.sensor_fit = "HORIZONTAL"
    camera.data.clip_start = 0.05
    camera.data.clip_end = 200
    target = Vector((0, 3, 1.5 if characters else 2))
    sizes = {"wide": 15, "medium": 8, "medium_close_up": 5, "close_up": 3, "extreme_close_up": 1.8}
    distance = sizes.get(shot["camera"].get("shot_size", "medium"), 8)
    angle = shot["camera"].get("angle", "eye_level")
    camera_z = 0.65 if "low" in angle else 4 if "high" in angle else 1.65
    camera.location = (0, 3 - distance, camera_z)
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.keyframe_insert(data_path="location", frame=1)
    camera.keyframe_insert(data_path="rotation_euler", frame=1)
    movement = shot["camera"].get("movement", "static")
    if "dolly_in" in movement:
        camera.location = target + (camera.location - target) * 0.85
    elif "dolly_out" in movement:
        camera.location = target + (camera.location - target) * 1.15
    elif "track" in movement:
        camera.location.x += 1
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.keyframe_insert(data_path="location", frame=scene.frame_end)
    camera.keyframe_insert(data_path="rotation_euler", frame=scene.frame_end)
    scene.camera = camera
    scene["p201_shot_id"] = shot["shot_id"]
    scene["p201_note"] = "Generic previs geometry; no character likeness or pose rig"
    frames = (
        [1]
        if sample_count == 1
        else sorted({round(1 + i * (scene.frame_end - 1) / (sample_count - 1)) for i in range(sample_count)})
    )
    outputs, cameras = [], []
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
    scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.exr_codec = "ZIP"
    scene.render.filepath = "//render/frame_"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "previs.blend"))
    for frame in frames:
        scene.frame_set(frame)
        exr_name = f"frame_{frame:04}.exr"
        rgb_name = f"frame_{frame:04}.png"
        if hasattr(scene.render.image_settings, "media_type"):
            scene.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
        scene.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
        scene.render.image_settings.color_depth = "32"
        scene.render.filepath = str(output / exr_name)
        bpy.ops.render.render(write_still=True)
        if hasattr(scene.render.image_settings, "media_type"):
            scene.render.image_settings.media_type = "IMAGE"
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_depth = "8"
        bpy.data.images["Render Result"].save_render(str(output / rgb_name), scene=scene)
        outputs.extend(
            [
                {"filename": rgb_name, "role": "rgb", "frame": frame},
                {"filename": exr_name, "role": "multilayer_conditions", "frame": frame},
            ]
        )
        focal_pixels = camera.data.lens / camera.data.sensor_width * width
        cameras.append(
            {
                "frame": frame,
                "matrix_world": [list(row) for row in camera.matrix_world],
                "lens_mm": camera.data.lens,
                "sensor_width_mm": camera.data.sensor_width,
                "K": [[focal_pixels, 0, width / 2], [0, focal_pixels, height / 2], [0, 0, 1]],
            }
        )
    (output / "camera.json").write_text(
        json.dumps(
            {
                "width": width,
                "height": height,
                "fps": scene.render.fps,
                "unit": "metre",
                "coordinates": "Blender Z-up, camera -Z forward, +Y up",
                "samples": cameras,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    with (
        output / next(item["filename"] for item in outputs if item["role"] == "multilayer_conditions")
    ).open("rb") as exr:
        header = exr.read(20000)
    index_pass = "Object Index" if b".Object Index." in header else "IndexOB"
    if not all(name in header for name in [b".Depth.", b".Normal.", index_pass.encode()]):
        raise ValueError("Required render passes were not present in the EXR output")
    manifest = {
        "format": "p201-blender-previs-1",
        "blender_version": bpy.app.version_string,
        "shot_id": shot["shot_id"],
        "width": width,
        "height": height,
        "sampled_frames": frames,
        "passes": ["Combined", "Depth", "Normal", index_pass],
        "object_ids": ids,
        "outputs": outputs
        + [{"filename": "previs.blend", "role": "scene"}, {"filename": "camera.json", "role": "camera"}],
        "limitations": [
            "Generic blockout, not final artwork or character likeness",
            "No pose or rig pass",
            "Raw multilayer EXR passes need model-specific extraction/normalization",
            "Only named camera moves are approximated",
        ],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("P201_PREVIS_COMPLETE=" + str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    run(json.loads(args.request.read_text(encoding="utf-8")), args.output.resolve())
