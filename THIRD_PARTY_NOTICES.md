# Third-party notices

This repository preserves complete source folders supplied with the project. The license files and copyright notices in each component remain authoritative for that component.

| Component | Location | License / notice |
|---|---|---|
| Wine 11.22 | `wine-master/` | GNU LGPL 2.1 or later; see `wine-master/LICENSE`, `wine-master/COPYING.LIB`, and `wine-master/NOTICES.md`. |
| WinBoat 0.9.0 source | `winboat-main/` | MIT; see `winboat-main/LICENSE`. It is retained for reference and is not part of Lin-to-Win's runtime launch path. |
| NSSM guest helper | `winboat-main/guest_server/nssm.exe` | Public domain according to the [official NSSM download page](https://www.nssm.cc/download/). It belongs to the reference source and is not staged into Lin-to-Win packages. |
| Lin-to-Win manager | `app/`, `scripts/`, `packaging/`, `tests/`, and project documentation | MIT; see the top-level `LICENSE`. |

Wine imports additional third-party components under their own terms; see the Wine notices and license files inside `wine-master/`. Packaging the combined repository or binaries may trigger source-distribution and notice obligations. Review the exact files and licenses before redistribution. No Proton, DXVK, or VKD3D-Proton source is included by this project.
