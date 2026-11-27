"""Command line entry point for Lin-to-Win."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__
from .core import AppStore, LinToWinError, Paths, WineEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lin-to-win",
        description="Manage Windows applications running directly on Linux through Wine.",
    )
    parser.add_argument("--version", action="version", version=f"Lin-to-Win {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("gui", help="Open the Linux desktop application")
    commands.add_parser("doctor", help="Check the host and Wine runtime")
    commands.add_parser("list", help="List managed Windows applications")

    prefix = commands.add_parser("prefix", help="Create, list, and delete managed Wine prefixes")
    prefix_commands = prefix.add_subparsers(dest="prefix_command", required=True)
    prefix_commands.add_parser("list", help="List managed prefixes")
    prefix_create = prefix_commands.add_parser("create", help="Create an independent Wine prefix")
    prefix_create.add_argument("name")
    prefix_create.add_argument("--windows-version", default="win10")
    prefix_delete = prefix_commands.add_parser("delete", help="Permanently delete a managed prefix")
    prefix_delete.add_argument("name")

    install = commands.add_parser("install", help="Install an .exe or .msi into an isolated Wine prefix")
    install.add_argument("name")
    install.add_argument("installer", type=Path)
    install.add_argument("--windows-version", default="win10")

    add = commands.add_parser("add", help="Add and run an existing Windows executable")
    add.add_argument("name")
    add.add_argument("executable", type=Path)
    add.add_argument("--windows-version", default="win10")

    launch = commands.add_parser("launch", help="Launch a managed Windows application")
    launch.add_argument("name")
    launch.add_argument("--exe", help="Use this executable for this launch")

    remove = commands.add_parser("remove", help="Remove an app record; prefix deletion is explicit")
    remove.add_argument("name")
    remove.add_argument("--delete-prefix", action="store_true", help="Also delete the app's Wine prefix and data")

    version = commands.add_parser("windows-version", help="Set a managed prefix Windows version")
    version.add_argument("name")
    version.add_argument("version", choices=sorted(AppStore.WINDOWS_VERSIONS))

    override = commands.add_parser("dll-overrides", help="Set per-app Wine DLL overrides")
    override.add_argument("name")
    override.add_argument("value", help="For example: d3d11=n;dxgi=n. Empty string clears overrides.")

    env = commands.add_parser("environment", help="Set one per-app environment variable")
    env.add_argument("name")
    env.add_argument("assignment", help="NAME=VALUE")

    dependencies = commands.add_parser(
        "dependencies", help="Install common Windows components with Winetricks"
    )
    dependencies.add_argument("name")
    dependencies.add_argument("verbs", nargs="+", help="Winetricks verbs such as corefonts, vcrun2019, or dxvk")

    log = commands.add_parser("logs", help="Print the log file path or its contents")
    log.add_argument("name")
    log.add_argument("--tail", type=int, default=0, help="Print only the last N lines")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    command_line = sys.argv[1:] if argv is None else argv
    if command_line[:1] == ["launch"]:
        args, program_args = parser.parse_known_args(command_line)
    else:
        args = parser.parse_args(command_line)
        program_args = []
    if args.command == "gui":
        from .gui import run_gui

        return run_gui()

    store = AppStore()
    try:
        if args.command == "doctor":
            return _doctor(store)
        if args.command == "list":
            for app in store.list_apps():
                target = app.executable or "Choose an executable after installation"
                print(f"{app.name}\t{app.prefix}\t{app.windows_version}\t{target}")
            return 0
        if args.command == "prefix":
            if args.prefix_command == "list":
                for name, path in store.list_prefixes():
                    print(f"{name}\t{path}")
                return 0
            if args.prefix_command == "create":
                print(store.create_prefix(args.name, args.windows_version))
                return 0
            if args.prefix_command == "delete":
                store.delete_prefix(args.name)
                return 0
        if args.command == "install":
            result = store.install(args.name, args.installer, args.windows_version)
            print(f"Installer exited with status {result}; log: {store.log_path(args.name)}")
            print("Set the installed program's .exe in the desktop app or use 'lin-to-win launch --exe'.")
            return result
        if args.command == "add":
            app = store.add_executable(args.name, args.executable, args.windows_version)
            result = store.launch(app.name)
            print(f"Program exited with status {result}; log: {store.log_path(app.name)}")
            return result
        if args.command == "launch":
            if program_args[:1] == ["--"]:
                program_args = program_args[1:]
            result = store.launch(args.name, args.exe, program_args)
            print(f"Program exited with status {result}; log: {store.log_path(args.name)}")
            return result
        if args.command == "remove":
            store.remove_app(args.name, delete_prefix=args.delete_prefix)
            return 0
        if args.command == "windows-version":
            store.set_windows_version(args.name, args.version)
            return 0
        if args.command == "dll-overrides":
            store.set_dll_overrides(args.name, args.value)
            return 0
        if args.command == "environment":
            key, separator, value = args.assignment.partition("=")
            if not separator:
                raise LinToWinError("Use NAME=VALUE for environment settings.")
            store.set_environment(args.name, key, value)
            return 0
        if args.command == "dependencies":
            result = store.install_dependencies(args.name, args.verbs)
            print(f"Dependency installer exited with status {result}; log: {store.log_path(args.name)}")
            return result
        if args.command == "logs":
            path = store.log_path(args.name)
            if not path.is_file():
                raise LinToWinError(f"No log has been written for '{args.name}'.")
            if args.tail > 0:
                print("".join(path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)[-args.tail:]), end="")
            else:
                print(path.read_text(encoding="utf-8", errors="replace"), end="")
            return 0
    except (LinToWinError, OSError) as exc:
        print(f"lin-to-win: {exc}", file=sys.stderr)
        return 2
    return 1


def _doctor(store: AppStore) -> int:
    print(f"Host: {platform.system()} {platform.release()} ({platform.machine()})")
    if sys.platform != "linux":
        print("Status: this application is intended to run on Linux.")
        return 1

    distro = "unknown Linux distribution"
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if line.startswith("PRETTY_NAME="):
                distro = line.split("=", 1)[1].strip().strip('"')
                break
    except OSError:
        pass
    print(f"Distribution: {distro}")
    print(f"Data directory: {store.paths.data}")
    try:
        wine = store.engine.tool("wine")
        print(f"Wine executable: {wine}")
        version_result = subprocess.run([wine, "--version"], capture_output=True, text=True, check=False)
        version = (version_result.stdout or version_result.stderr).strip()
        print(f"Wine version: {version or 'version unavailable'}")
    except LinToWinError as exc:
        print(f"Wine runtime: missing ({exc})")
        return 1
    for tool in ("wineboot", "winecfg"):
        try:
            print(f"{tool}: {store.engine.tool(tool)}")
        except LinToWinError as exc:
            print(f"{tool}: missing ({exc})")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
