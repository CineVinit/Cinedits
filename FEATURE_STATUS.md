# CineEditor feature status (Version 0.2)

Legend: **Working** = implemented and tested in this build; **Partial** = limited implementation; **Planned** = not implemented.

| Area | Status | Notes |
|---|---|---|
| Native desktop window | Working | Tkinter GUI; Linux smoke-tested, Windows not yet tested |
| Media import | Working | Video/audio/image file import; FFprobe metadata for video/audio |
| Four timeline lanes | Working | V1/V2/A1/A2 visible and clips can be moved between lanes |
| Horizontal clip positioning | Working | Drag clips along timeline |
| Vertical track movement | Working | Drag a clip to another lane and release |
| V1/V2 multitrack compositing | Working | V1 base layer and V2 overlay layer; exact timeline positions, overlaps and gaps rendered |
| A1/A2 audio mixing | Working | Positioned audio tracks mixed during export |
| Clip-level transform keyframes | Working | X, Y, scale and opacity on V1/V2; applied during export |
| Audio volume keyframes | Working | Applied to V1/V2 source audio and A1/A2 clips during export |
| Keyframe interpolation | Working | Linear, ease-in, ease-out, ease-in-out |
| Keyframe inspector | Working | Add/update/delete; select an existing keyframe to edit |
| Timeline keyframe markers | Working | Small markers displayed on clips |
| Split clips | Working | Keyframes retained and re-based on right split segment |
| Project save/open | Working | JSON `.cineproj`; Version 0.1 projects are upgraded with empty keyframes on load |
| External source preview | Working | FFplay, if installed |
| Still-frame preview | Partial | FFmpeg + optional Pillow; not full timeline compositing |
| H.264 MP4 export | Working | FFmpeg export with FFprobe verification |
| Full timeline playback preview | Planned | Current preview is an individual source clip |
| Autosave/recovery | Planned | Not implemented |
| Text/captions/transcription | Planned | Not implemented |
| Waveforms/audio effects | Planned | Not implemented |
| Transitions/colour effects/chroma key | Planned | Not implemented |
| Proxy generation/performance monitor | Planned | Not implemented |
| Windows portable EXE build workflow | Build configuration added; EXE not yet generated | GitHub Actions workflow targets Windows x64; actual hosted build and target-PC test still required |

## Tests run in this workspace

- Python syntax compilation: passed.
- Project save/load and clip split tests: passed.
- Keyframe add, validation, interpolation and split-offset tests: passed.
- V2 overlay/filter graph construction tests: passed.
- FFmpeg integration export with V1 video/audio, V2 video overlay, animated scale/position/opacity and volume keyframes: passed; output duration checked with FFprobe.
- Tkinter GUI smoke test under Xvfb: passed (window remained open until test timeout).

These tests do not establish performance on 2 GB RAM hardware or compatibility on Windows 10/11. Those require testing on the actual target machines.


## Windows packaging work

- Added `.github/workflows/build-windows.yml` for a hosted Windows x64 PyInstaller build.
- Added bundled FFmpeg discovery so `ffmpeg.exe`, `ffprobe.exe` and `ffplay.exe` can live in the portable `tools` folder.
- Added `BUILD_WINDOWS.md` and `THIRD_PARTY_NOTICES.md`.
- This Linux workspace cannot execute the Windows packaging workflow; no Windows EXE is claimed as built or tested yet.
