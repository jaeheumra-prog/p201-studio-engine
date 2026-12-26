# Third-party components

P201's own source code is MIT licensed. Python and bundled dependencies keep their respective licenses. User media and project references retain their original rights.

The Windows bundle includes Python, FastAPI, Starlette, Pydantic, Uvicorn, HTTPX, Pillow, OpenTimelineIO, imageio-ffmpeg and their runtime dependencies. Their installed license files are copied to `licenses/` during packaging. The complete dependency versions are recorded in requirements.lock and the bundle's dependency inventory.

imageio-ffmpeg is BSD-2-Clause; the FFmpeg executable it provides is a separately licensed program, invoked as a subprocess. The binary's own `-version` and `-L` output are included with the portable build. Preserve those notices and the binary distribution's source and build links when redistributing.

- [imageio-ffmpeg source and distribution](https://github.com/imageio/imageio-ffmpeg)
- [FFmpeg project and source](https://ffmpeg.org/)
- [FFmpeg Windows build distribution and source links](https://www.gyan.dev/ffmpeg/builds/)
- [OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO)
- [Python license](https://docs.python.org/3/license.html)

These notices describe dependencies; they do not grant rights to user-uploaded media or model weights. Model installations are outside the P201 distribution.
