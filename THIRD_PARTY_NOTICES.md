# Third-party components bundled with CineEditor Windows builds

CineEditor source code is licensed under the MIT License. Windows portable builds also bundle the following separate third-party components:

- **FFmpeg** (`ffmpeg.exe`, `ffprobe.exe`, `ffplay.exe`): obtained from the FFmpeg Windows essentials build published by Gyan. FFmpeg is a separate project and is not covered by CineEditor's MIT license. The selected build may include GPL-enabled components (including x264); users must review the license and source-code availability terms supplied by the build publisher before redistribution.
  - Build publisher and build information: https://www.gyan.dev/ffmpeg/builds/
  - FFmpeg project and licensing information: https://ffmpeg.org/legal.html
  - FFmpeg source: https://ffmpeg.org/download.html
- **Python runtime and Tcl/Tk**: bundled by PyInstaller into the application directory. Python is PSF-licensed; Tcl/Tk has its own license terms. See https://docs.python.org/3/license.html and https://www.tcl.tk/software/tcltk/license.html.
- **Pillow**: used for still-image preview support and bundled by PyInstaller. Pillow is licensed under the HPND license. See https://pillow.readthedocs.io/en/stable/about.html#license.
- **PyInstaller bootloader**: distributed under the PyInstaller exception to the GPL; see https://pyinstaller.org/en/stable/license.html.

The exact notices and licensing terms of the downloaded FFmpeg build are determined by that build's publisher. This notice is informational and is not legal advice. Do not redistribute a generated package until you have checked the applicable third-party terms.
