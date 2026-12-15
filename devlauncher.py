# -*- coding: utf-8 -*-
"""DevLauncher - Windows用プロジェクト管理ツール"""
import os
import sys
import shutil
import sqlite3
import subprocess
from queue import SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from datetime import datetime
from pathlib import Path

APP_NAME = "DevLauncher"
APP_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
DATA_DIR = APP_DIR / "data"
DB_PATH = DATA_DIR / "devlauncher.db"

BG = "#1b1f27"
PANEL = "#232834"
PANEL2 = "#2b3242"
ACCENT = "#5b8def"
ACCENT2 = "#7dd3a8"
TEXT = "#e6e9f0"
SUB = "#a6aebf"
BORDER = "#343c4e"
DANGER = "#e06c6c"
STAR = "#f2c94c"

# ---------- DB ----------
def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS projects(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        path TEXT NOT NULL UNIQUE,
        description TEXT DEFAULT '',
        tags TEXT DEFAULT '',
        progress INTEGER DEFAULT 0,
        favorite INTEGER DEFAULT 0,
        created_at TEXT DEFAULT '',
        updated_at TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS commands(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER,
        name TEXT NOT NULL,
        command TEXT NOT NULL,
        execute_count INTEGER DEFAULT 0,
        created_at TEXT DEFAULT ''
    );
    """)
    con.commit()
    return con

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# ---------- Git ----------
def git_info(path):
    git = shutil.which("git")
    if not git:
        return {"available": False}
    def run(*args):
        return subprocess.check_output(
            [git, "--no-optional-locks", *args], cwd=path, timeout=8,
            stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW).strip()
    try:
        status = run("status", "--porcelain")
        try:
            branch = run("symbolic-ref", "--short", "HEAD")
        except subprocess.CalledProcessError:
            branch = "HEAD @ " + run("rev-parse", "--short", "HEAD")
        return dict(available=True, branch=branch, dirty=bool(status),
                    changes=len(status.splitlines()))
    except subprocess.TimeoutExpired:
        error = "Git の応答がタイムアウトしました"
    except subprocess.CalledProcessError as exc:
        error = exc.stderr.strip()[:200] or "Git の状態を取得できませんでした"
    except OSError as exc:
        error = str(exc)
    return dict(available=True, error=error)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DevLauncher")
        self.geometry("1180x760")
        self.minsize(940, 620)
        self.configure(bg=BG)
        self.con = init_db()

        self.git_results = SimpleQueue()
        self.git_version = 0
        self.poll_id = self.after(100, self._poll_git)
        self.selected_id = None
        self.filter_text = ""
        self._build_ui()
        self.refresh_list()

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Treeview", background=PANEL, foreground=TEXT,
                        fieldbackground=PANEL, borderwidth=0, rowheight=34)
        style.configure("Treeview.Heading", background=PANEL2, foreground=SUB,
                        font=("Yu Gothic UI", 9, "bold"), borderwidth=0)
        style.map("Treeview", background=[("selected", ACCENT)],
                  foreground=[("selected", "#ffffff")])
        style.configure("TScrollbar", background=PANEL2, troughcolor=PANEL,
                        borderwidth=0, arrowsize=11)

        header = tk.Frame(self, bg=BG, padx=18, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="DevLauncher", font=("Yu Gothic UI", 22, "bold"),
                 fg=TEXT, bg=BG).pack(side="left")
        tk.Label(header, text="プロジェクト管理", font=("Yu Gothic UI", 10),
                 fg=SUB, bg=BG).pack(side="left", padx=(10, 0), pady=(8, 0))

        tk.Button(header, text="DB バックアップ", command=self.backup,
                  bg=PANEL2, fg=TEXT, relief="flat").pack(side="right")

        search_wrap = tk.Frame(self, bg=BG, padx=18)
        search_wrap.pack(fill="x", pady=(0, 10))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *a: self._on_filter())
        search = tk.Entry(search_wrap, textvariable=self.search_var,
                          font=("Yu Gothic UI", 12), bg=PANEL2, fg=TEXT,
                          insertbackground=TEXT, borderwidth=0,
                          highlightthickness=1, highlightbackground=BORDER,
                          highlightcolor=ACCENT, width=46)
        search.pack(side="left", ipady=8, padx=(0, 8))
        tk.Button(search_wrap, text="+ プロジェクトを追加", command=self.add_project,
                  bg=ACCENT, fg="#0c1220", font=("Yu Gothic UI", 10, "bold"),
                  borderwidth=0, padx=14, pady=8, cursor="hand2").pack(side="left")
        tk.Button(search_wrap, text="⭐ よく使うコマンド",
                  command=self.show_frequent_commands,
                  bg=PANEL2, fg=STAR, font=("Yu Gothic UI", 10, "bold"),
                  borderwidth=0, padx=12, pady=8, cursor="hand2").pack(side="left", padx=(8, 0))

        main = tk.Frame(self, bg=BG, padx=18, pady=14)
        main.pack(fill="both", expand=True)

        left = tk.Frame(main, bg=PANEL, highlightbackground=BORDER,
                        highlightthickness=1)
        left.pack(side="left", fill="y", padx=(0, 14))
        tk.Label(left, text="プロジェクト", font=("Yu Gothic UI", 13, "bold"),
                 fg=TEXT, bg=PANEL, padx=14, pady=12).pack(anchor="w")
        self.listbox = tk.Listbox(left, bg=PANEL, fg=TEXT, borderwidth=0,
                                  highlightthickness=0, font=("Yu Gothic UI", 11),
                                  activestyle="none", selectmode="single", exportselection=False,
                                  width=36, cursor="hand2")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scroll.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=(0, 14))
        scroll.configure(command=self.listbox.yview)
        scroll.pack(side="right", fill="y", padx=(0, 8), pady=(0, 14))
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._select_project())
        self.listbox.bind("<Double-Button-1>", lambda e: self.run_primary_action())

        self.detail = tk.Frame(main, bg=PANEL, highlightbackground=BORDER,
                               highlightthickness=1)
        self.detail.pack(side="left", fill="both", expand=True)
        self.detail_canvas = tk.Canvas(self.detail, bg=PANEL, highlightthickness=0)
        self.detail_canvas.pack(side="left", fill="both", expand=True)
        dscroll = ttk.Scrollbar(self.detail, orient="vertical", command=self.detail_canvas.yview)
        self.detail_canvas.configure(yscrollcommand=dscroll.set)
        dscroll.pack(side="right", fill="y")
        self.detail_canvas.bind("<Configure>", self._canvas_configure)
        self.detail_canvas.bind("<MouseWheel>", self._canvas_mousewheel)

        self.detail_inner = tk.Frame(self.detail_canvas, bg=PANEL, padx=22, pady=18)
        self.detail_window = self.detail_canvas.create_window(
            (0, 0), window=self.detail_inner, anchor="nw", width=1)
        self.detail_inner.bind("<Configure>", lambda e: self.detail_canvas.configure(scrollregion=self.detail_canvas.bbox("all")))

        self._render_empty()

    def _canvas_configure(self, event):
        self.detail_canvas.itemconfigure(self.detail_window, width=event.width)

    def _canvas_mousewheel(self, event):
        self.detail_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _clear_detail(self):
        self.git_version += 1
        for w in self.detail_inner.winfo_children():
            w.destroy()

    def fetch_projects(self):
        rows = self.con.execute(
            "SELECT id, name, path, description, tags, progress, favorite, created_at, updated_at FROM projects ORDER BY favorite DESC, name ASC"
        ).fetchall()
        return [
            {"id": r[0], "name": r[1], "path": r[2], "description": r[3],
             "tags": r[4], "progress": r[5], "favorite": r[6],
             "created_at": r[7], "updated_at": r[8]} for r in rows
        ]

    def filtered_projects(self):
        q = self.filter_text.strip().lower()
        rows = self.fetch_projects()
        if not q:
            return rows
        return [p for p in rows if q in p["name"].lower()
                or q in p["description"].lower()
                or q in p["tags"].lower()
                or q in p["path"].lower()]

    def fetch_commands(self, project_id):
        rows = self.con.execute(
            "SELECT id, name, command, execute_count FROM commands WHERE project_id=? ORDER BY execute_count DESC, created_at DESC",
            (project_id,)).fetchall()
        return [{"id": r[0], "name": r[1], "command": r[2], "count": r[3]} for r in rows]

    def _on_filter(self):
        self.filter_text = self.search_var.get()
        self.refresh_list(keep_selection=True, filtering=True)

    def refresh_list(self, keep_selection=False, filtering=False):
        projects = self.filtered_projects()
        previous = getattr(self, "visible_projects", [])
        self.visible_projects = projects
        self.listbox.delete(0, "end")
        for p in projects:
            star = "⭐ " if p["favorite"] else ""
            self.listbox.insert("end", f"{star}{p['name']}  ({p['progress']}%)")
        if keep_selection and self.selected_id:
            ids = [p["id"] for p in projects]
            if self.selected_id in ids:
                idx = ids.index(self.selected_id)
                self.listbox.selection_set(idx)
                self.listbox.activate(idx)
                self.listbox.see(idx)
                if not filtering or projects[idx] not in previous:
                    self._select_project()
                return
        if self.listbox.size() > 0:
            self.listbox.selection_set(0)
            self.listbox.activate(0)
            self._select_project()
        else:
            self.selected_id = None
            self._render_empty()

    def _select_project(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        projects = self.visible_projects
        if idx >= len(projects):
            return
        p = projects[idx]
        self.selected_id = p["id"]
        self._render_detail(p)

    def _render_empty(self):
        self._clear_detail()
        frame = tk.Frame(self.detail_inner, bg=PANEL)
        frame.pack(expand=True)
        tk.Label(frame, text="🐱", font=("Yu Gothic UI", 44), fg=SUB, bg=PANEL).pack(pady=(30, 10))
        tk.Label(frame, text="該当するプロジェクトがありません", font=("Yu Gothic UI", 16, "bold"),
                 fg=TEXT, bg=PANEL).pack()
        tk.Label(frame, text="検索条件を変更するか、\n「+ プロジェクトを追加」でフォルダーを登録してください。",
                 font=("Yu Gothic UI", 11), fg=SUB, bg=PANEL, justify="center").pack(pady=(8, 0))

    def _section(self, parent, title):
        tk.Label(parent, text=title, font=("Yu Gothic UI", 11, "bold"),
                 fg=ACCENT, bg=PANEL).pack(anchor="w", pady=(12, 4))
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", pady=(0, 6))

    def _render_detail(self, p):
        self._clear_detail()

        top = tk.Frame(self.detail_inner, bg=PANEL)
        top.pack(fill="x")
        tk.Button(top, text="⭐" if p["favorite"] else "☆", command=lambda: self.toggle_favorite(p),
                  bg=PANEL, fg=STAR if p["favorite"] else SUB,
                  font=("Yu Gothic UI", 16), borderwidth=0, cursor="hand2").pack(side="right")
        tk.Label(top, text=p["name"], font=("Yu Gothic UI", 22, "bold"),
                 fg=TEXT, bg=PANEL).pack(side="left", fill="x", expand=True)
        tk.Label(top, text=p["path"], font=("Consolas", 9), fg=SUB, bg=PANEL).pack(anchor="w", pady=(4, 0))

        self._section(self.detail_inner, "概要")
        tk.Label(self.detail_inner, text=p["description"] or "(説明なし)",
                 font=("Yu Gothic UI", 11), fg=TEXT, bg=PANEL, wraplength=560,
                 justify="left").pack(anchor="w", fill="x")

        self._section(self.detail_inner, "タグと進捗")
        tags_row = tk.Frame(self.detail_inner, bg=PANEL)
        tags_row.pack(fill="x")
        for t in [t.strip() for t in p["tags"].split(",") if t.strip()]:
            tk.Label(tags_row, text="#" + t, font=("Yu Gothic UI", 9, "bold"),
                     bg=PANEL2, fg=ACCENT2, padx=8, pady=3).pack(side="left", padx=(0, 6))
        if not p["tags"].strip():
            tk.Label(tags_row, text="(タグなし)", fg=SUB, bg=PANEL, font=("Yu Gothic UI", 10)).pack(side="left")

        progress_row = tk.Frame(self.detail_inner, bg=PANEL)
        progress_row.pack(fill="x", pady=(10, 0))
        tk.Label(progress_row, text="進捗", fg=SUB, bg=PANEL, font=("Yu Gothic UI", 10)).pack(side="left")
        val = tk.IntVar(value=p["progress"])
        bar = ttk.Scale(progress_row, from_=0, to=100, variable=val,
                        orient="horizontal", length=280,
                        command=lambda v: self._set_progress_label(v))
        bar.pack(side="left", padx=(10, 8))
        self.progress_label = tk.Label(progress_row, text=f"{p['progress']}%",
                                       fg=ACCENT, bg=PANEL, font=("Consolas", 11, "bold"), width=5)
        self.progress_label.pack(side="left")
        tk.Button(progress_row, text="適用", command=lambda: self.update_progress(p, val.get()),
                  bg=ACCENT, fg="#0c1220", font=("Yu Gothic UI", 9, "bold"),
                  borderwidth=0, padx=10, pady=3, cursor="hand2").pack(side="left", padx=(8, 0))

        self._section(self.detail_inner, "状態")
        self._render_git(p)
        tk.Label(self.detail_inner, text=f"最終更新: {p['updated_at'] or '-'}",
                 font=("Yu Gothic UI", 9), fg=SUB, bg=PANEL).pack(anchor="w")

        self._section(self.detail_inner, "操作")
        actions = tk.Frame(self.detail_inner, bg=PANEL)
        actions.pack(fill="x")
        for idx, (label, cmd) in enumerate([("エクスプローラー", lambda: self.open_explorer(p)),
                           ("VS Code", lambda: self.open_vscode(p)),
                           ("PowerShell", lambda: self.open_powershell(p)),
                           ("READMEを表示", lambda: self.show_readme(p)),
                           ("編集", lambda: self.edit_project(p)),
                           ("パス", lambda: self.change_path(p)),
                           ("削除", lambda: self.delete_project(p))]):
            tk.Button(actions, text=label, command=cmd,
                      bg=PANEL2, fg=TEXT, font=("Yu Gothic UI", 9, "bold"),
                      borderwidth=0, padx=7, pady=7, cursor="hand2").grid(row=idx//4, column=idx%4, padx=2, pady=2, sticky="ew")

        self._section(self.detail_inner, "実行コマンド")
        for cmd in self.fetch_commands(p["id"]):
            row = tk.Frame(self.detail_inner, bg=PANEL2, padx=10, pady=6)
            row.pack(fill="x", pady=(0, 6))
            tk.Label(row, text=f"▶  {cmd['name']}", fg=TEXT, bg=PANEL2,
                     font=("Yu Gothic UI", 10, "bold"), anchor="w",
                     width=13).pack(side="left")
            tk.Label(row, text=cmd["command"], fg=SUB, bg=PANEL2,
                     font=("Consolas", 9), anchor="w", width=10).pack(side="left", fill="x", expand=True)
            tk.Label(row, text=f"実行 {cmd['count']}回", fg=SUB, bg=PANEL2,
                     font=("Yu Gothic UI", 8)).pack(side="left", padx=(8, 0))
            tk.Button(row, text="実行", command=lambda c=cmd: self.run_command(c),
                      bg=ACCENT2, fg="#0c1220", font=("Yu Gothic UI", 9, "bold"),
                      borderwidth=0, padx=10, pady=3, cursor="hand2").pack(side="left", padx=(8, 0))
            tk.Button(row, text="編集", command=lambda c=cmd: self.edit_command(c["id"]),
                      bg=PANEL2, fg=TEXT, relief="flat").pack(side="left")
            tk.Button(row, text="—", command=lambda c=cmd: self.delete_command(c),
                      bg=PANEL2, fg=DANGER, font=("Yu Gothic UI", 9, "bold"),
                      borderwidth=0, padx=6, cursor="hand2").pack(side="left", padx=(6, 0))
        tk.Button(self.detail_inner, text="+ コマンドを追加", command=lambda: self.add_command(p),
                  bg=PANEL2, fg=ACCENT2, font=("Yu Gothic UI", 9, "bold"),
                  borderwidth=0, padx=12, pady=6, cursor="hand2").pack(anchor="w")

    def _set_progress_label(self, v):
        self.progress_label.configure(text=f"{int(float(v))}%")

    def _render_git(self, p):
        holder = tk.Frame(self.detail_inner, bg=PANEL)
        holder.pack(fill="x", pady=(0, 4))
        label = tk.Label(holder, text="Git の状態を確認中…", fg=SUB, bg=PANEL,
                         font=("Yu Gothic UI", 10))
        label.pack(anchor="w")

        results, version = self.git_results, self.git_version
        def worker():
            results.put((version, git_info(p["path"])))
        self.git_holder = holder
        Thread(target=worker, daemon=True).start()

    def _poll_git(self):
        while not self.git_results.empty():
            version, info = self.git_results.get()
            if version == self.git_version:
                self._show_git(self.git_holder, info)
        self.poll_id = self.after(100, self._poll_git)

    def _show_git(self, holder, info):
        if not holder.winfo_exists():
            return
        for w in holder.winfo_children():
            w.destroy()
        if not info.get("available"):
            tk.Label(holder, text="Git が見つかりません。PATH に追加してアプリを再起動してください。",
                     fg=DANGER, bg=PANEL, font=("Yu Gothic UI", 10)).pack(anchor="w")
            return
        if info.get("error"):
            tk.Label(holder, text=f"Git — {info['error']}", fg=SUB, bg=PANEL,
                     font=("Yu Gothic UI", 10)).pack(anchor="w")
            return
        branch = info.get("branch") or "(ブランチなし)"
        dirty = info.get("dirty")
        changes = info.get("changes", 0)
        status = f"ブランチ: {branch}"
        if dirty:
            status += f"  ·  未コミットの変更 {changes}件"
            color = STAR
        else:
            status += "  ·  変更なし"
            color = ACCENT2
        tk.Label(holder, text=status, fg=color, bg=PANEL, font=("Yu Gothic UI", 10, "bold")).pack(anchor="w")

    def toggle_favorite(self, p):
        new = 0 if p["favorite"] else 1
        self.con.execute("UPDATE projects SET favorite=?, updated_at=? WHERE id=?", (new, now_str(), p["id"]))
        self.con.commit()
        self.refresh_list(keep_selection=True)

    def update_progress(self, p, val):
        self.con.execute("UPDATE projects SET progress=?, updated_at=? WHERE id=?",
                        (int(val), now_str(), p["id"]))
        self.con.commit()
        self.refresh_list(keep_selection=True)

    def backup(self):
        dest = filedialog.asksaveasfilename(
            defaultextension=".db", initialfile=datetime.now().strftime("DevLauncher-%Y%m%d-%H%M%S.db"))
        if not dest:
            return
        try:
            with open(dest, "xb"):
                pass
            target = sqlite3.connect(dest)
            try:
                self.con.backup(target)
            finally:
                target.close()
        except FileExistsError:
            messagebox.showerror("バックアップ", "別のファイル名を指定してください。")
        except (OSError, sqlite3.Error) as exc:
            messagebox.showerror("バックアップ失敗", str(exc))
        else:
            messagebox.showinfo("バックアップ完了", dest)

    def valid_folder(self, p):
        if p and Path(p["path"]).is_dir():
            return True
        messagebox.showerror("フォルダーエラー", "プロジェクトを選択し、フォルダーが存在するか確認してください。")
        return False

    def open_tool(self, p, tool):
        if not self.valid_folder(p):
            return
        path = p["path"]
        try:
            if tool == "explorer":
                os.startfile(path)
            elif tool == "powershell":
                subprocess.Popen(["powershell.exe", "-NoExit"], cwd=path,
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
            else:
                code = shutil.which("code")
                if not code:
                    messagebox.showinfo("VS Code", "PATH に code が見つかりません。")
                    return
                if Path(code).suffix.lower() in (".cmd", ".bat"):
                    exe = Path(code).parent.parent / "Code.exe"
                    if exe.is_file():
                        code = str(exe)
                subprocess.Popen([code, "."], cwd=path)
        except OSError as exc:
            messagebox.showerror("開けませんでした", str(exc))

    def open_explorer(self, p):
        self.open_tool(p, "explorer")

    def open_vscode(self, p):
        self.open_tool(p, "code")

    def open_powershell(self, p):
        self.open_tool(p, "powershell")

    def show_readme(self, p):
        if not self.valid_folder(p):
            return
        candidates = ["README.md", "readme.md", "README.txt", "README.rst", "readme.txt", "Readme.md"]
        found = None
        for c in candidates:
            f = Path(p["path"]) / c
            if f.is_file():
                found = f
                break
        win = tk.Toplevel(self)
        win.title(f"README - {p['name']}")
        win.geometry("720x540")
        win.configure(bg=BG)
        win.grab_set()
        tk.Label(win, text=f"README - {p['name']}", font=("Yu Gothic UI", 14, "bold"),
                 fg=TEXT, bg=BG, pady=10).pack(fill="x")
        if not found:
            tk.Label(win, text="README が見つかりません。",
                     fg=SUB, bg=BG, font=("Yu Gothic UI", 12)).pack(pady=30)
            return
        text = tk.Text(win, bg=PANEL, fg=TEXT, font=("Consolas", 10),
                       borderwidth=0, highlightthickness=0, wrap="word")
        text.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        try:
            text.insert("1.0", found.read_text(encoding="utf-8", errors="replace"))
        except Exception as e:
            text.insert("1.0", f"読み込み失敗: {e}")
        text.configure(state="disabled")

    def touch(self, pid):
        self.con.execute("UPDATE projects SET updated_at=? WHERE id=?", (now_str(), pid))

    def run_command(self, cmd, frequent=False):
        row = self.con.execute("SELECT project_id, name, command FROM commands WHERE id=?",
                               (cmd["id"],)).fetchone()
        p = next((x for x in self.fetch_projects() if x["id"] == self.selected_id), None)
        if not self.valid_folder(p):
            return False
        if not row or row[0] != (None if frequent else p["id"]) or row[2] != cmd["command"]:
            messagebox.showerror("実行中止", "プロジェクトまたはコマンドが変更されました。選択し直してください。")
            return False
        pid, name, command = row
        path = p["path"]
        if path.startswith("\\\\"):
            messagebox.showerror("実行中止", "CMD で実行するにはローカルまたは割り当て済みドライブを指定してください。")
            return False
        if not messagebox.askyesno("コマンドの実行",
                f"プロジェクト: {p['name']}\n作業フォルダー: {path}\n\n{command}\n\n実行しますか？"):
            return False
        try:
            subprocess.Popen(command, shell=True, cwd=path)
        except OSError as exc:
            messagebox.showerror("実行失敗", str(exc))
            return False
        try:
            with self.con:
                self.con.execute("UPDATE commands SET execute_count=execute_count+1 WHERE id=?", (cmd["id"],))
                if not frequent:
                    self.touch(pid)
                    result = self.con.execute(
                        "UPDATE commands SET execute_count=execute_count+1 WHERE id=(SELECT id FROM commands WHERE project_id IS NULL AND command=? LIMIT 1)", (command,))
                    if not result.rowcount:
                        self.con.execute("INSERT INTO commands(name,command,execute_count,created_at) VALUES(?,?,1,?)",
                                         (name, command, now_str()))
        except sqlite3.Error as exc:
            messagebox.showerror("実行済み", f"実行しましたが履歴を保存できませんでした: {exc}")
        self.refresh_list(keep_selection=True)
        return True

    def edit_command(self, cid, win=None):
        pid, name, command = self.con.execute(
            "SELECT project_id,name,command FROM commands WHERE id=?", (cid,)).fetchone()
        name = simpledialog.askstring("編集", "コマンド名:", initialvalue=name, parent=win or self)
        if not name:
            return
        command = simpledialog.askstring("編集", "実行するコマンド:", initialvalue=command, parent=win or self)
        if not command:
            return
        with self.con:
            self.con.execute("UPDATE commands SET name=?, command=? WHERE id=?", (name, command, cid))
            if pid is not None:
                self.touch(pid)
        if win:
            win.destroy()
            self.show_frequent_commands()
        else:
            self.refresh_list(keep_selection=True)

    def add_command(self, p):
        name = simpledialog.askstring("コマンドを追加", "コマンド名:", parent=self)
        if not name:
            return
        command = simpledialog.askstring("コマンドを追加", "実行するコマンド（例 npm run dev）:", parent=self)
        if not command:
            return
        self.con.execute("INSERT INTO commands(project_id, name, command, execute_count, created_at) VALUES(?, ?, ?, 0, ?)",
                         (p["id"], name, command, now_str()))
        self.touch(p["id"])
        self.con.commit()
        self.refresh_list(keep_selection=True)

    def delete_command(self, cmd):
        if messagebox.askyesno("コマンドの削除", f"'{cmd['name']}' を削除しますか？"):
            with self.con:
                self.con.execute("DELETE FROM commands WHERE id=? AND project_id=?", (cmd["id"], self.selected_id))
                self.touch(self.selected_id)
            self.refresh_list(keep_selection=True)

    def show_frequent_commands(self):
        win = tk.Toplevel(self)
        win.title("よく使うコマンド")
        win.geometry("760x560")
        win.configure(bg=BG)
        win.grab_set()
        tk.Label(win, text="よく使うコマンド", font=("Yu Gothic UI", 16, "bold"),
                 fg=TEXT, bg=BG, pady=12).pack(fill="x")
        canvas = tk.Canvas(win, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(16, 0))
        scroll.pack(side="right", fill="y", pady=(0, 16))
        inner = tk.Frame(canvas, bg=BG)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        rows = self.con.execute(
            "SELECT id, name, command, execute_count FROM commands WHERE project_id IS NULL ORDER BY execute_count DESC, created_at DESC"
        ).fetchall()
        if not rows:
            tk.Label(inner, text="まだ履歴がありません。\nプロジェクトのコマンドを実行すると自動で記録されます。",
                     fg=SUB, bg=BG, font=("Yu Gothic UI", 11), justify="center").pack(pady=40)
        else:
            for r in rows:
                cid, name, command, count = r
                row = tk.Frame(inner, bg=PANEL2, padx=10, pady=8)
                row.pack(fill="x", pady=(0, 8))
                tk.Label(row, text=f"▶ {name}", fg=TEXT, bg=PANEL2,
                         font=("Yu Gothic UI", 10, "bold")).pack(side="left")
                tk.Label(row, text=command, fg=SUB, bg=PANEL2,
                         font=("Consolas", 9), width=15).pack(side="left", padx=(10, 0), fill="x", expand=True)
                tk.Label(row, text=f"{count}回", fg=STAR, bg=PANEL2, font=("Yu Gothic UI", 9, "bold")).pack(side="left", padx=(8, 0))
                btn = tk.Button(row, text="実行", bg=ACCENT, fg="#0c1220",
                                font=("Yu Gothic UI", 9, "bold"), borderwidth=0,
                                padx=10, pady=3, cursor="hand2",
                                command=lambda c=command, i=cid: self.run_frequent(c, i, win))
                btn.pack(side="left", padx=(8, 0))
                tk.Button(row, text="編集", command=lambda i=cid: self.edit_command(i, win),
                          bg=PANEL2, fg=TEXT, relief="flat").pack(side="left")
                tk.Button(row, text="—", bg=PANEL2, fg=DANGER, borderwidth=0,
                          cursor="hand2",
                          command=lambda i=cid: self.delete_frequent(i, inner)).pack(side="left", padx=(6, 0))

        add_row = tk.Frame(win, bg=BG)
        add_row.pack(fill="x", padx=16, pady=(4, 16))
        tk.Button(add_row, text="+ よく使うコマンドを追加", command=lambda: self.add_frequent(win),
                  bg=ACCENT2, fg="#0c1220", font=("Yu Gothic UI", 10, "bold"),
                  borderwidth=0, padx=12, pady=6, cursor="hand2").pack(side="left")

    def delete_frequent(self, cid, inner):
        if messagebox.askyesno("削除", "よく使うコマンドから削除しますか？"):
            self.con.execute("DELETE FROM commands WHERE id=?", (cid,))
            self.con.commit()
            inner.winfo_toplevel().destroy()
            self.show_frequent_commands()

    def add_frequent(self, win):
        name = simpledialog.askstring("コマンドを追加", "コマンド名:", parent=self)
        if not name:
            return
        command = simpledialog.askstring("コマンドを追加", "実行するコマンド:", parent=self)
        if not command:
            return
        self.con.execute("INSERT INTO commands(project_id, name, command, execute_count, created_at) VALUES(NULL, ?, ?, 0, ?)",
                         (name, command, now_str()))
        self.con.commit()
        win.destroy()
        self.show_frequent_commands()

    def run_frequent(self, command, cid, win):
        if self.run_command(dict(id=cid, command=command), frequent=True):
            win.destroy()
            self.show_frequent_commands()

    def run_primary_action(self):
        """ダブルクリックでフォルダーを開く。"""
        p = next((x for x in self.fetch_projects() if x["id"] == self.selected_id), None)
        if p:
            self.open_explorer(p)

    def add_project(self):
        folder = filedialog.askdirectory(title="プロジェクトフォルダーの選択")
        if not folder:
            return
        folder = os.path.abspath(folder)
        default_name = Path(folder).name
        name = simpledialog.askstring("プロジェクト名", "プロジェクト名:", initialvalue=default_name, parent=self)
        if not name:
            return
        description = simpledialog.askstring("説明", "プロジェクトの説明（任意）:", parent=self) or ""
        tags = simpledialog.askstring("タグ", "タグ（カンマ区切り、任意）:", parent=self) or ""
        try:
            self.con.execute(
                "INSERT INTO projects(name, path, description, tags, progress, favorite, created_at, updated_at) VALUES(?, ?, ?, ?, 0, 0, ?, ?)",
                (name, folder, description, tags, now_str(), now_str()))
            self.con.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("エラー", "登録済みのパスです。")
            return
        self.refresh_list(keep_selection=True)

    def change_path(self, p):
        folder = filedialog.askdirectory(title="プロジェクトのパスを変更", mustexist=True)
        if folder:
            try:
                with self.con:
                    self.con.execute("UPDATE projects SET path=?,updated_at=? WHERE id=?",
                                     (os.path.abspath(folder), now_str(), p["id"]))
            except sqlite3.IntegrityError:
                messagebox.showerror("エラー", "登録済みのパスです。")
            self.refresh_list(keep_selection=True)

    def edit_project(self, p):
        name = simpledialog.askstring("編集", "プロジェクト名:", initialvalue=p["name"], parent=self)
        if not name:
            return
        description = simpledialog.askstring("編集", "説明:", initialvalue=p["description"], parent=self)
        if description is None:
            description = p["description"]
        tags = simpledialog.askstring("編集", "タグ（カンマ区切り）:", initialvalue=p["tags"], parent=self)
        if tags is None:
            tags = p["tags"]
        self.con.execute("UPDATE projects SET name=?, description=?, tags=?, updated_at=? WHERE id=?",
                        (name, description, tags, now_str(), p["id"]))
        self.con.commit()
        self.refresh_list(keep_selection=True)

    def delete_project(self, p):
        if not messagebox.askyesno("削除", f"'{p['name']}' の登録を削除しますか？\n専用コマンドと登録情報も削除されます。\nフォルダーと共有履歴は残ります。"):
            return
        with self.con:
            self.con.execute("DELETE FROM commands WHERE project_id=?", (p["id"],))
            self.con.execute("DELETE FROM projects WHERE id=?", (p["id"],))
        self.selected_id = None
        self.refresh_list()

    def destroy(self):
        self.after_cancel(self.poll_id)
        self.con.close()
        super().destroy()

    def mainloop_app(self):
        self.mainloop()


def main():
    app = App()
    app.mainloop_app()


if __name__ == "__main__":
    main()
