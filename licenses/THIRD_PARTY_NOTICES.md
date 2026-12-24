# Third-party notices

The source code of the HA-130TR Data Logger & Viewer is licensed under the MIT License (see `LICENSE`).

The Windows release (`HA130TR-v<version>-win64.zip`) also contains the third-party software below.
Each component stays under its own license; the full license texts are in this folder.
The exact versions bundled in a release are listed in that release's notes.

| Component | License | License text | Source |
|---|---|---|---|
| Python runtime, including Tcl/Tk (tkinter), OpenSSL, libffi and bzip2 | PSF License Agreement, plus the licenses of those libraries (OpenSSL: Apache-2.0) | `Python.txt` | https://www.python.org/ |
| Software incorporated in the Python runtime: expat, libmpdec, zlib (`zlib1.dll`), Mersenne Twister, SipHash, dtoa and others | MIT, BSD, zlib and similar permissive licenses, as listed in the file | `Python-incorporated.txt` | https://docs.python.org/3.12/license.html |
| xz / liblzma (built into the Python runtime's `_lzma.pyd`) | Public domain | - | https://tukaani.org/xz/ |
| Matplotlib, including FreeType, HarfBuzz, Qhull and its bundled STIX, BaKoMa Computer Modern and Last Resort fonts | Matplotlib License (PSF-based), plus the licenses listed in the file | `matplotlib.txt` | https://matplotlib.org/ |
| DejaVu fonts (bundled with Matplotlib) | Bitstream Vera Fonts license and Arev Fonts license; DejaVu changes are public domain | `DejaVu-fonts.txt` | https://dejavu-fonts.github.io/ |
| NumPy, including OpenBLAS, LAPACK and the GCC runtime libraries | BSD-3-Clause, plus the licenses of its bundled libraries (GCC runtime: GPL-3.0 with the GCC Runtime Library Exception) | `NumPy.txt`, `NumPy-components.txt` (pocketfft, Highway, SVML, x86-simd-sort, libdivide, random generators and others) | https://numpy.org/ |
| Pillow and the libraries built into it (libjpeg-turbo, libpng, libtiff, libwebp, libavif, OpenJPEG, Little CMS, zlib-ng and others listed in the file) | MIT-CMU, plus the licenses listed in the file | `Pillow.txt` | https://python-pillow.github.io/ |
| contourpy | BSD-3-Clause | `contourpy.txt` | https://github.com/contourpy/contourpy |
| cycler | BSD-3-Clause | `cycler.txt` | https://github.com/matplotlib/cycler |
| fontTools | MIT, plus the licenses listed in the file | `fonttools.txt` | https://github.com/fonttools/fonttools |
| kiwisolver | BSD-3-Clause | `kiwisolver.txt` | https://github.com/nucleic/kiwi |
| packaging | Apache-2.0 or BSD-2-Clause | `packaging.txt` | https://github.com/pypa/packaging |
| pyparsing | MIT | `pyparsing.txt` | https://github.com/pyparsing/pyparsing |
| python-dateutil | Apache-2.0 and BSD-3-Clause | `python-dateutil.txt` | https://github.com/dateutil/dateutil |
| tzdata | Apache-2.0 (the time zone data itself is public domain) | `tzdata.txt` | https://github.com/python/tzdata |
| pySerial | BSD-3-Clause | `pyserial.txt` | https://github.com/pyserial/pyserial |
| PyInstaller bootloader (the start-up code inside each `.exe`) | GPL-2.0 with the bootloader exception, which allows distributing the bundled program under any license | `PyInstaller.txt` | https://pyinstaller.org/ |
| Microsoft Visual C++ runtime (`VCRUNTIME140*.dll`, `msvcp140*.dll`) | Microsoft Visual C++ Redistributable license (see "Additional Conditions for this Windows binary build" in `Python.txt`) | - | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |

## Acknowledgments

Some of the bundled libraries ask for these statements in the documentation of programs that include them:

- Portions of this software are copyright © 2026 The FreeType Project (https://freetype.org). All rights reserved.
- This software is based in part on the work of the Independent JPEG Group.

## Not included

- No GPL-only or LGPL libraries are bundled. Pillow's optional libimagequant (GPL), FriBiDi (LGPL) and libraqm are not part of this release.
- No documents or software from the manufacturer of the HA-130TR are included. This is an unofficial tool.
