# Lin-to-Win

Lin-to-Win is a Linux desktop application for managing Windows programs with Wine. The manager, its user interface, Wine, and launched programs run directly as processes on Linux. It does **not** start a Windows virtual machine or container.

Windows `.exe` and `.msi` files remain Windows programs. Wine supplies Windows API behavior and connects those programs to Linux services; it does not convert them into native Linux binaries, and it cannot guarantee that every application will work.

## What is included

- A Linux desktop manager and command line tool.
- Per-application Wine prefixes, installer support, Windows version settings, DLL overrides, environment variables, and logs.
- Optional common component installation into each prefix through system Winetricks (for example, fonts, Visual C++ runtimes, or DXVK where supported).
- The supplied Wine 11.22 source tree as the compatibility engine source.
- Linux build and package scripts for AppImage, Debian, Fedora/RPM, and Arch package formats.
- API notes, contribution guidance, and automated tests for the manager.

The WinBoat source folder is retained as a reference for interface ideas. Its VM and container setup is not used by Lin-to-Win. This repository does not include a custom Proton build, DXVK, or VKD3D-Proton. Wine's own Direct3D implementations are present in the supplied source; behavior differs from Proton's game-focused translation stack.

## Quick start on Linux

Build Wine and stage the Linux application:

```bash
./scripts/build-wine.sh
```

The build needs a Linux development environment with a C compiler, `make`, and the dependencies reported by Wine's `configure` step. Enabling both Windows PE architectures also requires suitable 32-bit and MinGW development packages. Package names vary by distribution; see [Building and packaging](docs/BUILDING.md).

Build the package for the current distribution:

```bash
./scripts/package.sh deb       # Debian, Ubuntu, Linux Mint
./scripts/package.sh rpm       # Fedora and compatible RPM distributions
./scripts/package.sh arch      # Arch Linux and derivatives
./scripts/package.sh appimage  # requires appimagetool
```

Run the application from a source checkout after staging:

```bash
python3 app/lin-to-win gui
```

The desktop manager requires Python 3.10 or newer with Tk support. Wine is built into `/usr/lib/lin-to-win/wine` in staged packages. During development, set `LIN_TO_WIN_RUNTIME` to a runtime prefix or install Wine on the host.

Package targets are Debian/Ubuntu/Mint (`.deb`), Fedora and compatible systems (`.rpm`), and Arch/Garuda (`.pkg.tar.zst`). The runtime build currently targets x86_64 Linux. Other Linux distributions can build from source if Wine's dependencies are available; the AppImage target still relies on the host Python/Tk and system libraries.

## Use

1. Choose **Install .exe / .msi** to make an isolated prefix and run an installer, or **Add existing .exe** to register a portable program.
2. After installing, choose the program's executable from the app's `drive_c` directory.
3. Select the app and choose **Launch**. Double-clicking its row also launches it.
4. Use the settings buttons to change the reported Windows version or DLL overrides. Logs are stored under the Lin-to-Win data directory.

The default data directory is `$XDG_DATA_HOME/lin-to-win` or `~/.local/share/lin-to-win`. Set `LIN_TO_WIN_HOME` to move it. App removal asks whether to delete the entire managed prefix; prefix deletion is permanent.

CLI examples:

```bash
lin-to-win doctor
lin-to-win prefix list
lin-to-win prefix create test-prefix --windows-version win10
lin-to-win install photo-tool ./photo-tool-setup.exe
lin-to-win add portable-tool ./portable-tool.exe
lin-to-win launch portable-tool -- --safe-mode
lin-to-win windows-version portable-tool win10
lin-to-win dll-overrides portable-tool 'd3d11=n;dxgi=n'
lin-to-win dependencies portable-tool corefonts vcrun2019
lin-to-win logs portable-tool --tail 80
lin-to-win prefix delete test-prefix
```

## Architecture

```mermaid
flowchart LR
  User[Linux desktop user] --> UI[Lin-to-Win Tk desktop app]
  UI --> Manager[Prefix and app manager]
  Manager --> Runtime[Wine runtime built from wine-master]
  Runtime --> App[Windows EXE or MSI process]
  Runtime --> Linux[Linux files, sockets, graphics and audio]
```

Read [architecture notes](docs/ARCHITECTURE.md), [API coverage](docs/API_COMPATIBILITY.md), [testing](docs/TESTING.md), [troubleshooting](docs/TROUBLESHOOTING.md), and [publishing steps](docs/PUBLISHING.md) before reporting compatibility results.

## Project layout

```text
app/                 Linux desktop app and runtime manager
docs/                Architecture, compatibility, build and testing notes
packaging/           Desktop entry, icon and distro package metadata
scripts/             Wine build, staging, packaging and upstream test commands
tests/               Manager unit tests and optional real-Wine smoke test
wine-master/         Supplied Wine 11.22 source (LGPL; original notices retained)
winboat-main/        Supplied WinBoat source, kept as a reference (MIT)
```

## Tests and limits

Run manager tests on any host with:

```bash
python3 -m unittest discover -s tests -v
```

The real Wine smoke test runs only on Linux when Wine is installed. Wine's upstream suite can be run after a successful build with `./scripts/test-wine.sh`. This Windows development session cannot compile or execute Linux Wine, test Linux desktop integration, or create and verify Linux packages. See [test status](docs/TESTING.md) for the exact limits; no package is claimed as built here.

For the complete Linux test path, run `./scripts/qa-linux.sh`. To compile the bundled Wine source, run its upstream test harness, and run the app tests against that build, use `./scripts/qa-linux.sh --build-runtime` on Linux.

## Licensing

Lin-to-Win's new manager code is MIT-licensed. Wine's source retains its LGPL license and third-party notices inside `wine-master/`. WinBoat's source retains its MIT license inside `winboat-main/`. See [third-party notices](THIRD_PARTY_NOTICES.md) before redistributing the combined repository or any binaries.
