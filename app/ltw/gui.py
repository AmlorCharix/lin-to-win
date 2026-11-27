"""Lin-to-Win's Linux desktop manager, built with the Python standard library."""

from __future__ import annotations

import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import __version__
from .core import AppRecord, AppStore, LinToWinError


_COLORS = {
    "background": "#0b1020",
    "sidebar": "#10182a",
    "panel": "#131d31",
    "panel_lighter": "#1a2740",
    "border": "#26344d",
    "text": "#eef3fb",
    "muted": "#9aa9bf",
    "accent": "#79a9ff",
    "accent_hover": "#96bcff",
    "danger": "#f28b82",
    "selected": "#263d62",
}


class LinToWinWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.store = AppStore()
        self._apps: list[AppRecord] = []
        self.root.title(f"Lin-to-Win {__version__}")
        self.root.geometry("1120x720")
        self.root.minsize(900, 600)
        self.root.configure(background=_COLORS["background"])
        self._configure_styles()

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_args: self._render_apps())
        self.status = tk.StringVar(value=f"Data folder: {self.store.paths.data}")

        self._build_header()
        self._build_workspace()
        self._build_footer()
        self.refresh()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Background.TFrame", background=_COLORS["background"])
        style.configure("Sidebar.TFrame", background=_COLORS["sidebar"])
        style.configure("Panel.TFrame", background=_COLORS["panel"])
        style.configure("TLabel", background=_COLORS["background"], foreground=_COLORS["text"])
        style.configure("Sidebar.TLabel", background=_COLORS["sidebar"], foreground=_COLORS["text"])
        style.configure("Muted.TLabel", foreground=_COLORS["muted"])
        style.configure("Title.TLabel", font=("TkDefaultFont", 23, "bold"), foreground=_COLORS["text"])
        style.configure("Section.TLabel", font=("TkDefaultFont", 15, "bold"), foreground=_COLORS["text"])
        style.configure(
            "Panel.Section.TLabel",
            background=_COLORS["panel"],
            font=("TkDefaultFont", 15, "bold"),
            foreground=_COLORS["text"],
        )
        style.configure("Count.TLabel", foreground=_COLORS["muted"], font=("TkDefaultFont", 9))
        style.configure("Panel.Muted.TLabel", background=_COLORS["panel"], foreground=_COLORS["muted"])
        style.configure(
            "Accent.TButton",
            background=_COLORS["accent"],
            foreground="#101827",
            padding=(12, 9),
            borderwidth=0,
            font=("TkDefaultFont", 10, "bold"),
        )
        style.map("Accent.TButton", background=[("active", _COLORS["accent_hover"]), ("disabled", _COLORS["border"])])
        style.configure(
            "Soft.TButton",
            background=_COLORS["panel_lighter"],
            foreground=_COLORS["text"],
            padding=(10, 8),
            borderwidth=0,
        )
        style.map("Soft.TButton", background=[("active", _COLORS["border"])])
        style.configure(
            "Danger.TButton",
            background=_COLORS["panel_lighter"],
            foreground=_COLORS["danger"],
            padding=(10, 8),
            borderwidth=0,
        )
        style.map("Danger.TButton", background=[("active", _COLORS["border"])])
        style.configure(
            "Apps.Treeview",
            background=_COLORS["panel"],
            fieldbackground=_COLORS["panel"],
            foreground=_COLORS["text"],
            rowheight=34,
            borderwidth=0,
            font=("TkDefaultFont", 10),
        )
        style.map("Apps.Treeview", background=[("selected", _COLORS["selected"])])
        style.configure(
            "Apps.Treeview.Heading",
            background=_COLORS["panel_lighter"],
            foreground=_COLORS["muted"],
            padding=(10, 9),
            relief="flat",
            font=("TkDefaultFont", 9, "bold"),
        )
        style.map("Apps.Treeview.Heading", background=[("active", _COLORS["panel_lighter"])])
        style.configure("TEntry", fieldbackground=_COLORS["panel_lighter"], foreground=_COLORS["text"], padding=8)
        style.configure("TSeparator", background=_COLORS["border"])

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, style="Background.TFrame", padding=(26, 20, 26, 16))
        header.pack(fill="x")

        mark = tk.Label(
            header,
            text="LW",
            bg=_COLORS["accent"],
            fg="#101827",
            font=("TkDefaultFont", 12, "bold"),
            width=4,
            height=2,
        )
        mark.pack(side="left", padx=(0, 14))

        title_block = ttk.Frame(header, style="Background.TFrame")
        title_block.pack(side="left", fill="y")
        ttk.Label(title_block, text="Lin-to-Win", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_block,
            text="A Linux desktop manager for Windows apps through Wine",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        badge = tk.Label(
            header,
            text="LINUX  /  WINE",
            bg=_COLORS["panel"],
            fg=_COLORS["accent"],
            font=("TkDefaultFont", 9, "bold"),
            padx=12,
            pady=8,
        )
        badge.pack(side="right", anchor="center")

    def _build_workspace(self) -> None:
        workspace = ttk.Frame(self.root, style="Background.TFrame", padding=(26, 0, 26, 16))
        workspace.pack(fill="both", expand=True)

        sidebar = ttk.Frame(workspace, style="Sidebar.TFrame", padding=18, width=226)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="GET STARTED", style="Sidebar.TLabel", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(2, 12)
        )
        ttk.Button(
            sidebar,
            text="Install .exe / .msi",
            style="Accent.TButton",
            command=self.install,
        ).pack(fill="x", pady=(0, 8))
        ttk.Button(
            sidebar,
            text="Add existing .exe",
            style="Soft.TButton",
            command=self.add_existing,
        ).pack(fill="x")

        ttk.Separator(sidebar).pack(fill="x", pady=18)
        ttk.Label(sidebar, text="MANAGE", style="Sidebar.TLabel", font=("TkDefaultFont", 9, "bold")).pack(
            anchor="w", pady=(0, 10)
        )
        ttk.Button(sidebar, text="Refresh app list", style="Soft.TButton", command=self.refresh).pack(fill="x")

        info = tk.Frame(sidebar, bg=_COLORS["panel"], padx=13, pady=13)
        info.pack(side="bottom", fill="x", pady=(16, 0))
        tk.Label(
            info,
            text="Compatibility varies by app",
            bg=_COLORS["panel"],
            fg=_COLORS["text"],
            font=("TkDefaultFont", 10, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            info,
            text="Wine runs Windows programs as Linux processes. Some apps need extra components or may not work.",
            bg=_COLORS["panel"],
            fg=_COLORS["muted"],
            font=("TkDefaultFont", 9),
            justify="left",
            wraplength=178,
            anchor="w",
        ).pack(fill="x", pady=(7, 0))

        content = ttk.Frame(workspace, style="Background.TFrame", padding=(22, 0, 0, 0))
        content.pack(side="left", fill="both", expand=True)
        self._build_app_list(content)
        self._build_details(content)

    def _build_app_list(self, parent: ttk.Frame) -> None:
        toolbar = ttk.Frame(parent, style="Background.TFrame")
        toolbar.pack(fill="x", pady=(0, 12))
        heading = ttk.Frame(toolbar, style="Background.TFrame")
        heading.pack(side="left", fill="y")
        ttk.Label(heading, text="Your apps", style="Section.TLabel").pack(anchor="w")
        self.count_label = ttk.Label(heading, text="0 apps", style="Count.TLabel")
        self.count_label.pack(anchor="w", pady=(3, 0))

        search = ttk.Frame(toolbar, style="Background.TFrame")
        search.pack(side="right", fill="y")
        ttk.Label(search, text="Search", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        self.search_entry = ttk.Entry(search, textvariable=self.search_var, width=25)
        self.search_entry.pack(side="left")

        table_panel = ttk.Frame(parent, style="Panel.TFrame", padding=1)
        table_panel.pack(fill="both", expand=True)
        columns = ("name", "version", "prefix", "executable")
        self.table = ttk.Treeview(table_panel, columns=columns, show="headings", style="Apps.Treeview", height=10)
        self.table.heading("name", text="APPLICATION")
        self.table.heading("version", text="WINDOWS PROFILE")
        self.table.heading("prefix", text="PREFIX")
        self.table.heading("executable", text="EXECUTABLE")
        self.table.column("name", width=155, minwidth=110, stretch=False)
        self.table.column("version", width=125, minwidth=100, stretch=False)
        self.table.column("prefix", width=125, minwidth=90, stretch=False)
        self.table.column("executable", width=300, minwidth=130, stretch=True)

        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.table.bind("<Double-1>", lambda _event: self.launch())
        self.table.bind("<<TreeviewSelect>>", lambda _event: self._update_details())

    def _build_details(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent, style="Panel.TFrame", padding=(16, 14))
        panel.pack(fill="x", pady=(14, 0))

        heading = ttk.Frame(panel, style="Panel.TFrame")
        heading.pack(fill="x")
        self.detail_title = ttk.Label(heading, text="Select an app", style="Panel.Section.TLabel")
        self.detail_title.pack(anchor="w")
        self.detail_path = ttk.Label(
            heading,
            text="Choose an app above to launch it or change its settings.",
            style="Panel.Muted.TLabel",
            wraplength=680,
        )
        self.detail_path.pack(anchor="w", pady=(3, 0))

        actions = ttk.Frame(panel, style="Panel.TFrame")
        actions.pack(fill="x", pady=(13, 0))
        self.launch_button = ttk.Button(actions, text="Launch app", style="Accent.TButton", command=self.launch)
        self.launch_button.pack(side="left")
        ttk.Button(actions, text="Choose executable", style="Soft.TButton", command=self.choose_executable).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(actions, text="Windows version", style="Soft.TButton", command=self.change_version).pack(
            side="left", padx=(8, 0)
        )

        settings = ttk.Frame(panel, style="Panel.TFrame")
        settings.pack(fill="x", pady=(9, 0))
        ttk.Button(settings, text="Dependencies", style="Soft.TButton", command=self.install_dependencies).pack(
            side="left"
        )
        ttk.Button(settings, text="DLL overrides", style="Soft.TButton", command=self.change_overrides).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(settings, text="Environment", style="Soft.TButton", command=self.change_environment).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(settings, text="View log", style="Soft.TButton", command=self.view_log).pack(side="left", padx=(8, 0))
        ttk.Button(settings, text="Remove app…", style="Danger.TButton", command=self.remove).pack(
            side="right"
        )

    def _build_footer(self) -> None:
        footer = ttk.Frame(self.root, style="Background.TFrame", padding=(26, 0, 26, 14))
        footer.pack(fill="x")
        ttk.Separator(footer).pack(fill="x", pady=(0, 10))
        ttk.Label(footer, textvariable=self.status, style="Muted.TLabel", wraplength=1050).pack(anchor="w")

    def refresh(self, select_app: str | None = None) -> None:
        selected_id = select_app or (self.table.selection()[0] if self.table.selection() else None)
        try:
            self._apps = self.store.list_apps()
            self._render_apps(selected_id)
            self.status.set(f"Data folder: {self.store.paths.data}")
        except LinToWinError as exc:
            self._apps = []
            self._render_apps()
            self.status.set(str(exc))

    def _render_apps(self, preferred_id: str | None = None) -> None:
        if not hasattr(self, "table"):
            return
        query = self.search_var.get().strip().casefold()
        visible_apps = [
            app
            for app in self._apps
            if not query
            or query in app.name.casefold()
            or query in app.executable.casefold()
            or query in app.prefix.casefold()
        ]
        self.table.delete(*self.table.get_children())
        version_names = {
            "win11": "Windows 11",
            "win10": "Windows 10",
            "win81": "Windows 8.1",
            "win8": "Windows 8",
            "win7": "Windows 7",
            "winxp": "Windows XP",
        }
        for app in visible_apps:
            executable = Path(app.executable).name if app.executable else "Choose executable"
            self.table.insert(
                "",
                "end",
                iid=app.app_id,
                values=(app.name, version_names.get(app.windows_version, app.windows_version), app.prefix, executable),
            )
        if preferred_id and self.table.exists(preferred_id):
            self.table.selection_set(preferred_id)
            self.table.focus(preferred_id)
            self.table.see(preferred_id)
        total = len(self._apps)
        shown = len(visible_apps)
        self.count_label.configure(text=f"{shown} of {total} apps" if query else f"{total} app{'s' if total != 1 else ''}")
        self._update_details()

    def selected(self) -> AppRecord | None:
        selection = self.table.selection()
        if not selection:
            messagebox.showinfo("Select an app", "Select an app in the list first.", parent=self.root)
            return None
        return self.store.get_app(selection[0])

    def install(self) -> None:
        installer = filedialog.askopenfilename(
            parent=self.root,
            title="Choose a Windows installer",
            filetypes=[("Windows installers", "*.exe *.msi"), ("All files", "*.*")],
        )
        if not installer:
            return
        name = simpledialog.askstring("Install application", "Application name:", parent=self.root)
        if not name or not name.strip():
            return
        version = self._ask_version()
        if version is None:
            return
        self._background(
            f"Installing {name.strip()}…",
            lambda: self.store.install(name.strip(), Path(installer), version),
            lambda code: self.status.set(f"Installer finished with status {code}. Choose its executable to launch it."),
        )

    def add_existing(self) -> None:
        executable = filedialog.askopenfilename(
            parent=self.root,
            title="Choose a Windows executable",
            filetypes=[("Windows executables", "*.exe"), ("All files", "*.*")],
        )
        if not executable:
            return
        name = simpledialog.askstring("Add application", "Application name:", parent=self.root)
        if not name or not name.strip():
            return
        try:
            version = self._ask_version()
            if version is None:
                return
            record = self.store.add_executable(name.strip(), Path(executable), version)
            self.refresh(record.app_id)
        except (LinToWinError, OSError) as exc:
            messagebox.showerror("Could not add app", str(exc), parent=self.root)

    def choose_executable(self) -> None:
        app = self.selected()
        if not app:
            return
        executable = filedialog.askopenfilename(
            parent=self.root,
            title=f"Choose the executable for {app.name}",
            initialdir=self.store.paths.prefixes / app.prefix / "drive_c",
            filetypes=[("Windows executables", "*.exe"), ("All files", "*.*")],
        )
        if not executable:
            return
        try:
            self.store.set_executable(app.name, Path(executable))
            self.refresh(app.app_id)
        except (LinToWinError, OSError) as exc:
            messagebox.showerror("Could not set executable", str(exc), parent=self.root)

    def launch(self) -> None:
        app = self.selected()
        if not app:
            return
        if not app.executable:
            self.choose_executable()
            try:
                app = self.store.get_app(app.name)
            except LinToWinError as exc:
                messagebox.showerror("Could not load app", str(exc), parent=self.root)
                return
            if not app.executable:
                return
        self._background(
            f"Launching {app.name}…",
            lambda: self.store.launch(app.name),
            lambda code: self.status.set(f"{app.name} exited with status {code}. Log: {self.store.log_path(app.name)}"),
        )

    def change_version(self) -> None:
        app = self.selected()
        if not app:
            return
        version = self._ask_version(app.windows_version)
        if version is None:
            return
        self._background(
            f"Changing {app.name} profile…",
            lambda: self.store.set_windows_version(app.name, version),
            lambda _result: self.status.set(f"Updated the Windows profile for {app.name}."),
        )

    def change_overrides(self) -> None:
        app = self.selected()
        if not app:
            return
        value = simpledialog.askstring(
            "DLL overrides",
            "Wine DLL overrides (example: d3d11=n;dxgi=n). Leave blank to clear:",
            initialvalue=app.dll_overrides,
            parent=self.root,
        )
        if value is None:
            return
        try:
            self.store.set_dll_overrides(app.name, value)
            self.status.set(f"Updated DLL overrides for {app.name}.")
        except LinToWinError as exc:
            messagebox.showerror("Invalid overrides", str(exc), parent=self.root)

    def change_environment(self) -> None:
        app = self.selected()
        if not app:
            return
        assignment = simpledialog.askstring(
            "Environment variable",
            "Enter one app-specific setting as NAME=VALUE:",
            parent=self.root,
        )
        if not assignment:
            return
        key, separator, value = assignment.partition("=")
        if not separator:
            messagebox.showerror("Invalid setting", "Use NAME=VALUE.", parent=self.root)
            return
        try:
            self.store.set_environment(app.name, key.strip(), value)
            self.status.set(f"Updated the environment for {app.name}.")
        except LinToWinError as exc:
            messagebox.showerror("Invalid setting", str(exc), parent=self.root)

    def install_dependencies(self) -> None:
        app = self.selected()
        if not app:
            return
        value = simpledialog.askstring(
            "Install Windows components",
            "Enter Winetricks verbs separated by spaces (examples: corefonts vcrun2019 dxvk):",
            parent=self.root,
        )
        if not value or not value.strip():
            return
        verbs = value.split()
        self._background(
            f"Installing components for {app.name}…",
            lambda: self.store.install_dependencies(app.name, verbs),
            lambda code: self.status.set(
                f"Component installer exited with status {code}. Log: {self.store.log_path(app.name)}"
            ),
        )

    def view_log(self) -> None:
        app = self.selected()
        if not app:
            return
        log = self.store.log_path(app.name)
        if not log.is_file():
            messagebox.showinfo("No log yet", "Launch or install the app to create its log.", parent=self.root)
            return
        webbrowser.open(log.as_uri())

    def remove(self) -> None:
        app = self.selected()
        if not app:
            return
        remove_data = messagebox.askyesno(
            "Remove application",
            f"Remove {app.name} and permanently delete its Wine prefix and installed files?",
            parent=self.root,
        )
        if not remove_data and not messagebox.askyesno(
            "Remove app record only",
            f"Remove {app.name} from the list but keep its prefix and files on disk?",
            parent=self.root,
        ):
            return
        try:
            self.store.remove_app(app.name, delete_prefix=remove_data)
            self.refresh()
        except (LinToWinError, OSError) as exc:
            messagebox.showerror("Could not remove app", str(exc), parent=self.root)

    def _update_details(self) -> None:
        if not hasattr(self, "detail_title"):
            return
        selection = self.table.selection()
        if not selection:
            self.detail_title.configure(text="Select an app")
            self.detail_path.configure(text="Choose an app above to launch it or change its settings.")
            return
        try:
            app = self.store.get_app(selection[0])
        except LinToWinError as exc:
            self.detail_title.configure(text="App unavailable")
            self.detail_path.configure(text=str(exc))
            return
        self.detail_title.configure(text=app.name)
        if app.executable:
            self.detail_path.configure(text=app.executable)
        else:
            self.detail_path.configure(text="No executable selected yet. Use Choose executable after installation.")

    def _ask_version(self, initial: str = "win10") -> str | None:
        labels = {
            "win11": "Windows 11",
            "win10": "Windows 10",
            "win81": "Windows 8.1",
            "win8": "Windows 8",
            "win7": "Windows 7",
            "winxp": "Windows XP",
        }
        dialog = tk.Toplevel(self.root)
        dialog.title("Windows version")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(background=_COLORS["background"])
        ttk.Label(dialog, text="Set this prefix's reported Windows version:").pack(padx=18, pady=(18, 10))
        selected = tk.StringVar(value=labels.get(initial, "Windows 10"))
        ttk.Combobox(dialog, textvariable=selected, values=list(labels.values()), state="readonly").pack(
            padx=18, fill="x"
        )
        result: list[str | None] = [None]

        def finish() -> None:
            result[0] = next(key for key, value in labels.items() if value == selected.get())
            dialog.destroy()

        buttons = ttk.Frame(dialog, style="Background.TFrame")
        buttons.pack(padx=18, pady=18, fill="x")
        ttk.Button(buttons, text="Cancel", style="Soft.TButton", command=dialog.destroy).pack(side="right")
        ttk.Button(buttons, text="Apply", style="Accent.TButton", command=finish).pack(side="right", padx=(0, 8))
        self.root.wait_window(dialog)
        return result[0]

    def _background(self, message: str, operation, on_success) -> None:
        self.status.set(message)

        def work() -> None:
            try:
                result = operation()
            except Exception as exc:  # Worker errors are shown on the UI thread.
                error_text = str(exc)
                self.root.after(0, lambda: messagebox.showerror("Operation failed", error_text, parent=self.root))
                self.root.after(0, lambda: self.status.set("Operation failed. See the app log for details."))
            else:
                self.root.after(0, lambda: on_success(result))
                self.root.after(0, self.refresh)

        threading.Thread(target=work, daemon=True).start()


def run_gui() -> int:
    root = tk.Tk()
    LinToWinWindow(root)
    root.mainloop()
    return 0
