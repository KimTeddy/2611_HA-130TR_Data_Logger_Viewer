# Third-party notices

The source code of the HA-130TR Data Logger & Viewer is licensed under the MIT License (see `LICENSE`).

The Windows release (`HA130TR-v<version>-win64.zip`) also contains the third-party software below.
Each component stays under its own license; the full license texts are in this folder.
The exact versions bundled in a release are listed in that release's notes.

| Component | License | License text | Source |
|---|---|---|---|
| Python runtime, including OpenSSL, libffi and bzip2 | PSF License Agreement, plus the licenses of those libraries (OpenSSL: Apache-2.0) | `Python.txt` | https://www.python.org/ |
| Software incorporated in the Python runtime: expat, libmpdec, zlib, Mersenne Twister, SipHash, dtoa and others | MIT, BSD, zlib and similar permissive licenses, as listed in the file | `Python-incorporated.txt` | https://docs.python.org/3.12/license.html |
| xz / liblzma (built into the Python runtime's `_lzma.pyd`) | Public domain | - | https://tukaani.org/xz/ |
| Qt 6 (Core, Gui, Widgets, Svg, OpenGL, OpenGLWidgets, Network, Test and plugins) | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://download.qt.io/official_releases/qt/ |
| Qt for Python (PySide6, Shiboken6) | LGPL-3.0-only | `LGPL-3.0.txt`, `GPL-3.0.txt` | https://download.qt.io/official_releases/QtForPython/ |
| pyqtgraph | MIT | `pyqtgraph.txt` | https://github.com/pyqtgraph/pyqtgraph |
| colorama (used by pyqtgraph) | BSD-3-Clause | `colorama.txt` | https://github.com/tartley/colorama |
| NumPy, including OpenBLAS, LAPACK and the GCC runtime libraries | BSD-3-Clause, plus the licenses of its bundled libraries (GCC runtime: GPL-3.0 with the GCC Runtime Library Exception) | `NumPy.txt`, `NumPy-components.txt` (pocketfft, Highway, SVML, x86-simd-sort, libdivide, random generators and others) | https://numpy.org/ |
| pySerial | BSD-3-Clause | `pyserial.txt` | https://github.com/pyserial/pyserial |
| PyInstaller bootloader (the start-up code inside each `.exe`) | GPL-2.0 with the bootloader exception, which allows distributing the bundled program under any license | `PyInstaller.txt` | https://pyinstaller.org/ |
| Microsoft Visual C++ runtime (`VCRUNTIME140*.dll`, `MSVCP140*.dll`) | Microsoft Visual C++ Redistributable license (see "Additional Conditions for this Windows binary build" in `Python.txt`) | - | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |

## Qt and Qt for Python (LGPL-3.0)

- This program uses Qt and Qt for Python under the GNU Lesser General Public License version 3 (`LGPL-3.0.txt`, which builds on `GPL-3.0.txt`).
- They are used unmodified and linked dynamically: the Qt and PySide6 libraries are separate files in the `_internal\PySide6` and `_internal\shiboken6` folders of the release, and you may replace them with your own builds of the same version.
- Their corresponding source code is available from the Qt Project download server linked in the table above.
- Qt itself contains third-party components (for example FreeType, HarfBuzz, libpng, libjpeg-turbo, libtiff, libwebp, zlib, PCRE2 and md4c). Their licenses are listed at https://doc.qt.io/qt-6/licenses-used-in-qt.html.
- Qt modules that are available only under the GPL (such as Qt Virtual Keyboard) are not included in the release.

## Acknowledgments

Some of the bundled libraries ask for these statements in the documentation of programs that include them:

- Portions of this software are copyright © 2026 The FreeType Project (https://freetype.org). All rights reserved.
- This software is based in part on the work of the Independent JPEG Group.

## Not included

- No documents or software from the manufacturer of the HA-130TR are included. This is an unofficial tool.
