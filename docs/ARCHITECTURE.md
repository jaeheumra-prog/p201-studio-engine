# P201 Studio Engine architecture

The portable Python application serves a static browser workspace and a FastAPI API from one loopback origin. No Node build step or external CDN is required.

```
Browser workspace
      ↓ HTTP / JSON / uploads
FastAPI routes → Protocol validation → SQLite documents + revision journal
      ↓                                  ↘ managed media directory
Prompt compiler → Adapter boundary → Mock / Manual / ComfyUI / optional Blender
      ↓
Director reviews → Timeline → Project ZIP / OTIO / FFmpeg picture/audio preview
```

`models.py` defines Pydantic protocol 1.1 documents (with 1.0 input upgrade). Relationship validation rejects duplicate IDs, missing scene/sequence/asset links, mismatched takes and timeline references. JSON Schemas are generated from the same models.

`store.py` persists validated aggregate documents in SQLite. Each save checks the expected revision under a transaction and stores a historical snapshot. A restore creates a new revision. The local media registry contains generated identifiers; original paths are not used as serving paths. Backups use an explicit manifest and never extract archive paths directly.

`compiler.py` composes stable, inspectable text. Nonempty style properties inherit from studio, project, sequence, scene, a shot-selected style asset and the shot override. The selected asset sits directly below the shot override so that choosing an explicit style is effective. Empty strings inherit. The baseline planner is a heading/paragraph/sentence heuristic, not an LLM.

`planner.py` optionally calls an explicitly configured Chat Completions server. A bounded nested JSON draft is validated and converted to server-issued production IDs, preserving the existing asset graph. Requests run outside the project lock; revisions are checked again after inference. A successful preview is stored separately and applied by ID without another inference. A managed JSON planning record is added as a workflow asset for portable provenance. Credentials come from a named P201_ environment variable and are absent from settings, project data and export bundles. Actual model inference quality remains unverified; a real local HTTP contract server tests the protocol.

`adapters.py` contains the capabilities/submit/status/collect/cancel interface. Mock produces labelled geometry PNGs. Manual imports user-provided media. ComfyUI binds explicitly selected node inputs to compiled values, records the submitted graph and does not presume model support for conditions. The system does not infer generation quality scores or synthesize progress percentages.

`app.py` creates local tasks for submission and export. SQLite persists run state and provider IDs; an interrupted submission is not automatically retried. This is a single-process desktop baseline, not a distributed worker queue. ComfyUI polling happens when the generation workspace is open or the refresh endpoint is called. Provider outputs can consume substantial storage. There is no garbage collector or user role system yet.

`exporter.py` uses OpenTimelineIO's library rather than a hand-labelled JSON approximation. Relative media URLs require the exported project ZIP's media directory. FFmpeg normalizes clips to 1280×720 and timeline FPS, pads shorter videos with the final frame and concatenates picture, then mixes explicitly registered source audio. Missing takes are labelled storyboard images. It is an editorial preview, not a final master pipeline.

No cloud model, LLM, VLM score or generated music is implicitly invoked. Blender is an explicit optional adapter that starts only when requested. AudioSpec stores user-provided media placement, source trims, gain and fades. audio.py probes the first audio stream, resolves clip duration and performs a bounded stereo AAC mix using FFmpeg. Automatic audio production is deferred.

`qc.py` measures image/video dimensions, video duration and FPS, and first-frame decoding. Results preserve the expected ShotSpec values and measurement timestamp on the take. It does not fabricate identity or temporal consistency scores. The browser also supports sequence/scene editing, media selectors for shot references, a bounded missing-storyboard batch and snapshot-preserving retries.

Protocol and server references: [Pydantic JSON Schema](https://pydantic.dev/docs/validation/latest/concepts/json_schema/), [FastAPI deployment](https://fastapi.tiangolo.com/deployment/manually/), [ComfyUI server routes](https://docs.comfy.org/development/comfyui-server/comms_routes).


blender.py supervises a separate Blender process with timeout and per-job cancellation. The packaged worker creates generic geometry, samples the camera animation and saves measured RGB/EXR passes, camera matrices and a portable .blend. Asset reference_roles identifies each control file and is remapped on backup import. No bpy dependency is loaded into the P201 server.

