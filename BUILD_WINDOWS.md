# Build CineEditor Windows portable EXE (no setup on your PC)

This repository includes a GitHub Actions workflow that builds CineEditor on a hosted Windows 2022 x64 machine. You do not need to install Python, FFmpeg, a compiler, or any development tools on your own computer to run that hosted build.

## Easiest browser-only route

1. Sign in to GitHub and create a **new public or private repository** named `CineEditor`.
2. On the new repository page, choose **Add file → Upload files**.
3. Extract the CineEditor source ZIP on your computer.
4. Upload the project files and folders to the repository root. Make sure the `.github/workflows/main.yml` file is included. If your file picker hides `.github`, enable **Hidden items** in Windows File Explorer before selecting the project folder contents, or create the workflow file in GitHub using **Add file → Create new file** and name it exactly `.github/workflows/main.yml`.
5. Commit the uploaded files to the `main` branch.
6. Open the repository's **Actions** tab. Select **Build CineEditor for Windows**, then **Run workflow** if it has not started automatically.
7. Wait for the run to finish successfully. Open that run and scroll to **Artifacts**.
8. Download `CineEditor-Windows-x64-Portable` and extract it.
9. Double-click `CineEditor.exe`. Keep the `tools` folder beside the EXE; it contains FFmpeg and is required for importing/exporting media.

## What the workflow builds

- A 64-bit Windows portable application folder (one-folder PyInstaller build; not a single-file EXE).
- Bundled Python/Tk runtime and Pillow support.
- Bundled `ffmpeg.exe`, `ffprobe.exe`, and `ffplay.exe` under `tools`.
- A ZIP artifact named `CineEditor-Windows-x64-Portable.zip`.

## Important limitations

- The hosted Windows build is not a guarantee that CineEditor runs smoothly on every PC. It must still be tested on the target Windows machine.
- The current application is an incremental MVP. Full timeline playback, automatic captions, transitions, autosave, proxy editing and many features in the master specification are not implemented yet.
- FFmpeg is a separate third-party component. Read `THIRD_PARTY_NOTICES.md` before redistributing the package; some FFmpeg builds include GPL components.
- The workflow artifact is retained by GitHub for 14 days. Download it before it expires.
