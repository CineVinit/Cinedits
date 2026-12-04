# CineEditor

CineEditor is an early, open-source desktop video-editing MVP built with Python/Tkinter and FFmpeg. It targets a small native UI and an external media engine rather than a browser runtime.

## Current MVP features (Version 0.3)

- Import common video/audio/image media and inspect video/audio metadata with FFprobe.
- Six timeline lanes: V1, V2, V3 and A1, A2, A3.
- Drag clips horizontally to reposition them and vertically to move them between tracks.
- V1 is the base video layer; V2 and V3 are composited above it at their actual timeline positions.
- Multiple V1/V2/V3 clips are composited at their timeline positions, including overlaps and gaps.
- Clip-level keyframes for horizontal position, vertical position, scale, opacity and volume.
- Linear, ease-in, ease-out and ease-in-out interpolation.
- Keyframe list in the inspector; add/update/delete keyframes and select an existing keyframe to edit it.
- Keyframe markers are drawn on timeline clips.
- Audio from V1/V2/V3 clips (when present) and A1/A2/A3 tracks is mixed at timeline positions; volume keyframes are applied during export.
- Split clips while preserving and re-basing keyframes on the new right-hand clip.
- Save/open `.cineproj` JSON projects; older Version 0.1 projects load with empty keyframe data.
- Preview a selected source clip with FFplay (if installed), or extract a still preview with FFmpeg and Pillow.
- Export H.264 MP4; completed output is checked with FFprobe.

## Current limitations

- The preview window still previews an individual source clip, not the full composited timeline. Full timeline playback/preview is planned.
- Native text/title layers, animated captions, automatic transcription, waveform drawing, chroma key, stabilization, transitions, proxy generation, autosave/recovery, export progress percentage, and a Windows installer are not implemented. A title-card PNG can be generated and imported as an image clip. Basic clip looks are applied during export only.
- Image-sequence duration handling is not yet production-ready.
- Media paths are absolute; if a source file is moved, relinking is not yet implemented.
- V1/V2/V3 compositing and keyframed transforms are applied during export, not as a real-time GPU preview.
- This is an MVP, not a finished professional editor.

## Requirements

- Python 3.10+ with Tkinter.
- FFmpeg tools `ffmpeg` and `ffprobe` on PATH. `ffplay` is optional for external playback.
- Pillow is optional; it enables still-frame preview display.

## Run on Windows

1. Install a 64-bit Python version that includes Tcl/Tk.
2. Install an FFmpeg Windows build and add its `bin` directory to PATH.
3. Extract the CineEditor folder.
4. Double-click `run_windows.bat`.

No Python packages are required for the core editor. Pillow is optional (`python -m pip install Pillow`) for still previews.

## Run on Linux/macOS

Run `python3 app.py` from this folder after installing FFmpeg and Tkinter.

## Project format

`.cineproj` files are JSON documents. Media is referenced by absolute path; original media is never modified. Keyframes are stored per clip and use clip-local seconds. V1/V2/V3 position values are normalized frame fractions: `0` is centered, `-0.5` shifts by half the project width/height, and `0.5` shifts by half the project width/height in the positive direction.

## License

MIT. FFmpeg is a separate dependency and its build's license depends on the options used by the distributor. The source project does not include FFmpeg binaries. The optional GitHub Actions portable build downloads and bundles FFmpeg separately; see the third-party notices.


## Windows portable EXE build

See [BUILD_WINDOWS.md](BUILD_WINDOWS.md) for a browser-only GitHub Actions workflow that builds a 64-bit Windows portable folder containing `CineEditor.exe` and bundled FFmpeg tools. No Python or FFmpeg installation is needed on the target PC. Keep the `tools` folder beside the EXE. Review [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) before redistributing builds.


### Version 0.3 updates
- Refreshed CapCut-inspired dark editing workspace and CineEditor application branding.
- Three video layers (V1–V3) and three audio layers (A1–A3).
- Export-time clip looks: Cinematic, Monochrome, Vintage, Vivid, Cool, Warm, Soft Blur, Sharpen, and Sepia.
- The Windows build embeds the logo and application icon.

Note: this is an incremental editor build, not full CapCut feature parity. Several advanced features remain on the roadmap; see `FEATURE_STATUS.md`.
