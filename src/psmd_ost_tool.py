"""Tkinter front end for the ROM-to-audio pipeline."""

from __future__ import annotations

import json
import math
import os
import queue
import shutil
import subprocess
import sys
import threading
import uuid
from pathlib import Path
from i18n import tr, set_language, LANGUAGES, windows_preferred_language, load_settings, save_settings, localize_message, settings_path
from records import load_inventory, resolve_title
from path_safety import output_inside_input
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
DATABASE = APP_DIR / "data" / "psmd_tracks.json"
ALBUM_EN = "Pokémon Super Mystery Dungeon Original Soundtrack"
ALBUM = "ポケモン超不思議のダンジョン オリジナル・サウンドトラック"
ARTIST = "スパイク・チュンソフト"
GENRE = "Soundtrack"
CUSTOM_ENTRY = "自分で入力(custom)"
ARTIST_CHOICES = (ARTIST, "Spike Chunsoft", CUSTOM_ENTRY)
ALBUM_CHOICES = (ALBUM, ALBUM_EN, CUSTOM_ENTRY)
COMPOSER_IDS = ("ja", "en", "none", "custom")
COMPOSER_NAMES = ("いとうけいすけ,川越康弘,村上徳子", "Keisuke Ito,Yasuhiro Kawagoe,Noriko Murakami", "", "")
GENRE_IDS = ("soundtrack", "video_game", "custom")
GENRE_LABELS = ("Soundtrack", "Video Game", CUSTOM_ENTRY)


PIPELINE = APP_DIR / "tools" / "psmd_pipeline.py"
PIPELINE_EXE = APP_DIR / "tools" / "psmd_pipeline.exe"
CONFIG_DIR = APP_DIR / "config"
LOOP_SETTINGS = settings_path().parent / "loop_settings.json"
MAX_REPEATS = 32
MAX_JOBS = 8
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def load_records() -> list[dict]:
    return load_inventory(APP_DIR)


def loop_status(internal_name: str) -> str:
    return "BCSTM"


class IntegratedApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PSMD-jukebox Converter V1.2.1")
        self.root.geometry("1180x1000")
        self.root.minsize(970, 820)
        self.icon_path = APP_DIR / "artwork" / "jukebox_icon.ico"
        if self.icon_path.is_file():
            try:
                self.root.iconbitmap(str(self.icon_path))
            except tk.TclError:
                pass
        self.records = load_records()
        self.by_id = {str(r["internal_name"]): r for r in self.records}
        self.loop_counts = self._load_loop_settings()
        self.row_states = {}
        self.visible_ids = None
        self._marked = set()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.process: subprocess.Popen[str] | None = None
        self.worker: threading.Thread | None = None
        self.stop_event = threading.Event()

        self.rom_var = tk.StringVar(value="")
        self.output_var = tk.StringVar(value=str(APP_DIR / "output"))
        self.language_var = tk.StringVar(value="jp")
        self.format_var = tk.StringVar(value="WAV")
        self.rate_var = tk.StringVar(value="source")
        self.channels_var = tk.StringVar(value="source")
        self.depth_var = tk.StringVar(value="16")
        self.bitrate_var = tk.StringVar(value="320")
        self.mp3_mode_var = tk.StringVar(value="CBR")
        self.flac_level_var = tk.StringVar(value="5")
        self.loop_var = tk.StringVar(value="0")
        self.loop_minutes_var = tk.StringVar(value="")
        self.loop_mode_var = tk.StringVar(value="repeats")
        self.fade_var = tk.StringVar(value="5.0")
        self.jobs_var = tk.StringVar(value="4")
        self.tags_var = tk.BooleanVar(value=True)
        self.artist_var = tk.StringVar(value=ARTIST)
        self.album_var = tk.StringVar(value=ALBUM)
        self.artist_choice_var = tk.StringVar(value=ARTIST)
        self.album_choice_var = tk.StringVar(value=ALBUM)
        self.artist_custom_var = tk.StringVar()
        self.album_custom_var = tk.StringVar()
        self.composer_choice_var = tk.StringVar(value="ja")
        self.composer_custom_var = tk.StringVar()
        self.genre_var = tk.StringVar(value=GENRE)
        self.genre_choice_var = tk.StringVar(value="soundtrack")
        self.genre_custom_var = tk.StringVar()
        self.artwork_var = tk.StringVar(value="")
        self.artwork_choice_var = tk.StringVar()
        self.artwork_choices: dict[str, str] = {}
        self.preview_image = None
        # Optional non-jukebox candidates extend the official list.
        self.output_scope_var = tk.StringVar(value="known_only")
        self.status_var = tk.StringVar(value="PSMD")
        self.preferences = load_settings()
        self.gui_code = self.preferences.get("gui_language", windows_preferred_language())
        if self.gui_code not in LANGUAGES: self.gui_code = "ja"
        set_language(self.gui_code)
        self.status_var.set(tr("待機中"))
        self._restore_preferences()
        self.tags_var.set(True)
        self._build_ui()
        self._populate_tree()
        self._load_artwork_choices()
        if self.rom_var.get() and Path(self.rom_var.get()).is_dir():
            self.refresh_tracks()
        self.language_var.trace_add("write", lambda *_: self._refresh_titles())
        self.language_var.trace_add("write", self._sync_title_box)
        self.format_var.trace_add("write", self._update_audio_controls)
        self.mp3_mode_var.trace_add("write", self._update_audio_controls)
        self.root.after(100, self._poll_events)
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._bind_preferences()

    def _preference_vars(self):
        return {"input":self.rom_var, "output":self.output_var, "track_language":self.language_var,
                "format":self.format_var, "rate":self.rate_var, "channels":self.channels_var,
                "depth":self.depth_var, "bitrate":self.bitrate_var, "mp3_mode":self.mp3_mode_var,
                "flac_level":self.flac_level_var, "loop":self.loop_var,
                "minutes":self.loop_minutes_var, "loop_mode":self.loop_mode_var,
                "fade":self.fade_var, "jobs":self.jobs_var, "tags":self.tags_var,
                "artist_choice":self.artist_choice_var, "album_choice":self.album_choice_var,
                "artist_custom":self.artist_custom_var, "album_custom":self.album_custom_var,
                "composer_choice":self.composer_choice_var, "composer_custom":self.composer_custom_var,
                "genre":self.genre_var, "genre_choice":self.genre_choice_var,
                "genre_custom":self.genre_custom_var, "artwork":self.artwork_var, "scope":self.output_scope_var}

    def _restore_preferences(self):
        allowed = {"track_language":("jp","en"), "format":("WAV","FLAC","MP3","ALAC"),
                   "rate":("source","22050","44100","48000","96000"),
                   "channels":("source","1","2"), "depth":("16","24","32"),
                   "mp3_mode":("CBR","VBR"), "loop_mode":("repeats","common","minutes"),
                   "artist_choice":ARTIST_CHOICES, "album_choice":ALBUM_CHOICES,
                   "genre_choice":GENRE_IDS, "composer_choice":COMPOSER_IDS,
                   "scope":("known_only","with_candidates")}
        for key, var in self._preference_vars().items():
            value = self.preferences.get(key)
            if value is None or (key in allowed and value not in allowed[key]): continue
            try: var.set(value)
            except (tk.TclError, TypeError, ValueError): pass
        if "genre_choice" not in self.preferences and self.genre_var.get() not in ("Soundtrack","Video Game"):
            self.genre_choice_var.set("custom")
            self.genre_custom_var.set(self.genre_var.get())

    def _bind_preferences(self):
        self._save_timer = None
        for var in self._preference_vars().values():
            var.trace_add("write", self._schedule_save)

    def _schedule_save(self, *_):
        if self._save_timer: self.root.after_cancel(self._save_timer)
        self._save_timer = self.root.after(400, self._save_preferences)

    def _save_preferences(self):
        self._save_timer = None
        data = {k:v.get() for k,v in self._preference_vars().items()}
        data["gui_language"] = self.gui_code
        try: save_settings(data)
        except OSError as exc: self._log(str(exc))

    def _switch_language(self, _event=None):
        code = list(LANGUAGES)[self.gui_box.current()]
        if code == self.gui_code: return
        selected = self.tree.selection()
        log_text = self.log.get("1.0", "end-1c")
        status = self.status_var.get()
        status_key = next((key for key in ("待機中","停止済み","完了 - ログとサマリーを確認してください")
                           if status == tr(key)), None)
        progress = (self.progress["maximum"], self.progress["value"])
        self.gui_code = code
        set_language(code)
        for child in self.root.winfo_children(): child.destroy()
        self._build_ui()
        self._populate_tree()
        self._load_artwork_choices()
        self.tree.selection_set([k for k in selected if self.tree.exists(k)])
        if log_text:
            self.log.configure(state="normal")
            self.log.insert("end", log_text)
            self.log.configure(state="disabled")
        self.status_var.set(tr(status_key) if status_key else status)
        self.progress.configure(maximum=progress[0], value=progress[1])
        self._save_preferences()

    def _close(self):
        if self.worker and self.worker.is_alive(): self.stop()
        self._save_preferences()
        self.root.destroy()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=10)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(4, weight=1)
        outer.rowconfigure(9, weight=0)
        pad = dict(padx=4, pady=4)
        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew", **pad)
        if self.icon_path.is_file():
            try:
                from PIL import Image, ImageTk
                with Image.open(self.icon_path) as im:
                    icon=im.convert("RGBA")
                icon.thumbnail((48,48))
                self.header_icon=ImageTk.PhotoImage(icon)
                ttk.Label(header,image=self.header_icon).pack(side="left",padx=(0,8))
            except Exception:
                self.header_icon=None
        ttk.Label(header, text="PSMD-jukebox Converter V1.2.1", font=("Segoe UI", 17, "bold")).pack(side="left")
        selectors=ttk.Frame(outer)
        selectors.grid(row=1,column=0,sticky="ew",**pad)
        ttk.Label(selectors, text=tr("表示言語")).pack(side="left", padx=(0, 5))
        self.gui_box = ttk.Combobox(selectors, state="readonly", width=12, values=list(LANGUAGES.values()))
        self.gui_box.current(list(LANGUAGES).index(self.gui_code))
        self.gui_box.pack(side="left")
        self.gui_box.bind("<<ComboboxSelected>>", self._switch_language)
        ttk.Label(selectors, text=tr("曲名の言語")).pack(side="left", padx=(18, 5))
        self.title_box = ttk.Combobox(selectors, state="readonly", width=13, values=["日本語", "English"])
        self.title_box.current(0 if self.language_var.get()=="jp" else 1)
        self.title_box.pack(side="left")
        self.title_box.bind("<<ComboboxSelected>>", lambda _e: self.language_var.set(("jp","en")[self.title_box.current()]))

        source = ttk.LabelFrame(outer, text=tr("入出力・基本設定"), padding=8)
        source.grid(row=2, column=0, sticky="ew", **pad)
        source.columnconfigure(1, weight=1)
        source.columnconfigure(3, weight=1)
        ttk.Label(source, text=tr("入力フォルダ (Input Folder)")).grid(row=0,column=0,sticky="w",padx=6)
        entry=ttk.Entry(source, textvariable=self.rom_var)
        entry.grid(row=0,column=1,columnspan=4,sticky="ew",padx=6,pady=3)
        entry.bind("<Return>", lambda _e: self.refresh_tracks())
        ttk.Button(source,text=tr("参照"),command=self._browse_rom).grid(row=0,column=5,padx=6)
        ttk.Label(source,text=tr("作品")).grid(row=1,column=0,sticky="w",padx=6)
        ttk.Label(source,text=tr("ポケモン超不思議のダンジョン")).grid(row=1,column=1,sticky="w",padx=6)
        ttk.Label(source,text=tr("出力先 (Output)")).grid(row=1,column=2,sticky="w",padx=6)
        ttk.Entry(source,textvariable=self.output_var).grid(row=1,column=3,columnspan=2,sticky="ew",padx=6,pady=3)
        ttk.Button(source,text=tr("変更"),command=self._browse_output).grid(row=1,column=5,padx=6)

        options=ttk.LabelFrame(outer,text=tr("出力オプション・メタデータ"),padding=8)
        options.grid(row=3,column=0,sticky="ew",**pad)
        options.columnconfigure(1,weight=1)
        meta=ttk.LabelFrame(options,text=tr("メタデータ"),padding=6)
        meta.grid(row=0,column=0,columnspan=5,sticky="ew",padx=6,pady=(5,2))
        for col,weight in enumerate((3,4,2)):
            meta.columnconfigure(col,weight=weight,uniform="metadata")
        self.artist_combo,self.artist_entry=self._metadata_controls(meta,0,tr("アーティスト (Artist)"),self.artist_choice_var,self.artist_custom_var,ARTIST_CHOICES)
        self.album_combo,self.album_entry=self._metadata_controls(meta,1,tr("アルバム (Album)"),self.album_choice_var,self.album_custom_var,ALBUM_CHOICES)
        ttk.Label(meta,text=tr("ジャンル (Genre)")).grid(row=0,column=2,sticky="w",padx=6)
        self.genre_combo=ttk.Combobox(meta,state="readonly",values=[tr(x) for x in GENRE_LABELS])
        self.genre_combo.current(GENRE_IDS.index(self.genre_choice_var.get()))
        self.genre_combo.grid(row=1,column=2,sticky="ew",padx=6)
        self.genre_entry=ttk.Entry(meta,textvariable=self.genre_custom_var)
        self.genre_entry.grid(row=2,column=2,sticky="ew",padx=6)
        self.genre_combo.bind("<<ComboboxSelected>>",self._genre_changed)
        ttk.Label(meta,text=tr("作曲者（作品全体）")).grid(row=3,column=0,sticky="w",padx=6,pady=(3,0))
        self.composer_combo=ttk.Combobox(meta,state="readonly",values=(COMPOSER_NAMES[0],COMPOSER_NAMES[1],tr("なし"),tr(CUSTOM_ENTRY)))
        self.composer_combo.current(COMPOSER_IDS.index(self.composer_choice_var.get()))
        self.composer_combo.grid(row=3,column=1,columnspan=2,sticky="ew",padx=6,pady=(3,0))
        self.composer_combo.bind("<<ComboboxSelected>>",self._composer_changed)
        self.composer_entry=ttk.Entry(meta,textvariable=self.composer_custom_var)
        self.composer_entry.grid(row=4,column=1,columnspan=2,sticky="ew",padx=6,pady=2)
        ttk.Label(options,text=tr("ジャケット画像 (Artwork)")).grid(row=1,column=0,sticky="w",padx=6,pady=3)
        self.artwork_combo=ttk.Combobox(options,textvariable=self.artwork_choice_var,state="readonly")
        self.artwork_combo.grid(row=1,column=1,sticky="ew",padx=6)
        self.artwork_combo.bind("<<ComboboxSelected>>",self._select_artwork)
        ttk.Button(options,text=tr("プレビュー (Preview)"),command=self._show_artwork_preview).grid(row=1,column=2,padx=6)
        ttk.Button(options,text=tr("更新"),command=self._load_artwork_choices).grid(row=1,column=3,padx=6)
        ttk.Button(options,text=tr("画像を選択"),command=self._browse_artwork).grid(row=1,column=4,padx=6)
        self._update_metadata_entries()

        trackf=ttk.LabelFrame(outer,text=tr("曲の選択"),padding=6)
        trackf.grid(row=4,column=0,sticky="nsew",**pad)
        trackf.columnconfigure(0,weight=1); trackf.rowconfigure(0,weight=1)
        style=ttk.Style(self.root)
        style.map("PSMD.Treeview",background=[("selected","#ffffff")],foreground=[("selected","#000000")])
        self.tree=ttk.Treeview(trackf,columns=("check","number","title","id","repeats","state"),
                               show="headings",selectmode="extended",height=7,style="PSMD.Treeview")
        heads={"check":"","number":tr("曲番号 (No.)"),"title":tr("曲名 (Title)"),
               "id":tr("内部ID (ID)"),
               "repeats":tr("追加回数 (Repeats)"),"state":tr("状態 (State)")}
        widths={"check":34,"number":80,"title":360,"id":220,"repeats":100,"state":100}
        for col,heading in heads.items():
            self.tree.heading(col,text=heading)
            self.tree.column(col,width=widths[col],minwidth=30,stretch=col in ("title","id"))
        self.tree.grid(row=0,column=0,sticky="nsew")
        scroll=ttk.Scrollbar(trackf,orient="vertical",command=self.tree.yview)
        scroll.grid(row=0,column=1,sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>",self._show_record_details)
        self.tree.bind("<Button-1>",self._toggle_check)
        self.tree.bind("<<TreeviewSelect>>",self._selection_changed)
        bar=ttk.Frame(trackf); bar.grid(row=1,column=0,columnspan=2,sticky="ew",pady=(4,0))
        ttk.Button(bar,text=tr("全選択 (Select All)"),command=lambda:self.tree.selection_set(self.tree.get_children())).pack(side="left")
        ttk.Button(bar,text=tr("全解除 (Clear)"),command=lambda:self.tree.selection_remove(self.tree.selection())).pack(side="left",padx=6)
        ttk.Button(bar,text=tr("再スキャン"),command=self.refresh_tracks).pack(side="left")
        ttk.Checkbutton(bar,text=tr("未使用曲も追加"),variable=self.output_scope_var,
                        onvalue="with_candidates",offvalue="known_only",
                        command=self._scope_changed).pack(side="left",padx=8)
        self.count_var=tk.StringVar()
        ttk.Label(bar,textvariable=self.count_var).pack(side="left",padx=8)

        tabs=ttk.Notebook(outer); tabs.grid(row=5,column=0,sticky="ew",**pad)
        adv=ttk.Frame(tabs,padding=8); tabs.add(adv,text=tr("音声詳細設定"))
        for col in range(4): adv.columnconfigure(col,weight=1)
        specs=[(tr("形式 (Format)"),self.format_var,[(x,x) for x in ("WAV","FLAC","MP3","ALAC")]),
               (tr("サンプルレート (Sample Rate)"),self.rate_var,[("source","source (Source)")]+[(x,x) for x in ("22050","44100","48000","96000")]),
               (tr("チャンネル (Channels)"),self.channels_var,[("source","source (Source)"),("1","モノラル (Mono)"),("2","ステレオ (Stereo)")]),
               (tr("ビット深度 (Bit Depth)"),self.depth_var,[(x,x) for x in ("16","24","32")]),
               (tr("FLAC level (Compression)"),self.flac_level_var,[(str(x),str(x)) for x in range(9)]),
               (tr("MP3 kbps (Bitrate)"),self.bitrate_var,[(x,x) for x in ("128","192","256","320")]),
               (tr("MP3 mode (Mode)"),self.mp3_mode_var,[(x,x) for x in ("CBR","VBR")])]
        self._audio_boxes={}
        for i,(label,var,values) in enumerate(specs):
            box=self._combo(adv,i//4,i%4,label,var,values)
            self._audio_boxes[str(var)]=(box,var,values)
        self._update_audio_controls()
        loop=ttk.Frame(tabs,padding=8); tabs.add(loop,text=tr("ループ設定"))
        for col in (1,3): loop.columnconfigure(col,weight=1)
        ttk.Label(loop,text=tr("設定方式 (Mode)")).grid(row=0,column=0,sticky="w",padx=6)
        self.loop_mode_combo=ttk.Combobox(loop,state="readonly",width=25,
            values=[tr("ループ回数 (Repeats)"),tr("共通回数"),tr("目標時間分 (Target minutes)")])
        self.loop_mode_combo.current(("repeats","common","minutes").index(self.loop_mode_var.get()))
        self.loop_mode_combo.grid(row=0,column=1,sticky="w",padx=6)
        self.loop_mode_combo.bind("<<ComboboxSelected>>",self._update_loop_mode_widgets)
        ttk.Label(loop,text=tr("フェードアウト秒 (Fade-out seconds)")).grid(row=0,column=2,sticky="w",padx=6)
        ttk.Spinbox(loop,from_=0,to=60,increment=0.5,width=8,textvariable=self.fade_var).grid(row=0,column=3,sticky="w",padx=6)
        self.loop_label=ttk.Label(loop,text=tr("追加回数")); self.loop_label.grid(row=1,column=0,sticky="w",padx=6)
        self.loop_spin=ttk.Spinbox(loop,from_=0,to=MAX_REPEATS,width=6,textvariable=self.loop_var)
        self.loop_spin.grid(row=1,column=1,sticky="w",padx=6)
        self.loop_minutes_entry=ttk.Entry(loop,textvariable=self.loop_minutes_var,width=8)
        self.loop_minutes_entry.grid(row=1,column=1,sticky="w",padx=6)
        ttk.Label(loop,text=tr("並列数 (Parallel jobs)")).grid(row=1,column=2,sticky="w",padx=6)
        ttk.Spinbox(loop,from_=1,to=MAX_JOBS,width=6,textvariable=self.jobs_var).grid(row=1,column=3,sticky="w",padx=6)
        actions=ttk.Frame(loop); actions.grid(row=2,column=0,columnspan=4,sticky="w",padx=6,pady=4)
        self.apply_loop_button=ttk.Button(actions,text=tr("選択曲へ適用 (Apply)"),command=self.apply_loop)
        self.apply_loop_button.pack(side="left")
        ttk.Button(actions,text=tr("設定保存 (Save)"),command=self.save_loop_settings).pack(side="left",padx=6)
        ttk.Label(loop,text=tr("0=元の1パス / 2=元の1パス＋追加2回 (2 additional plays)")).grid(row=3,column=0,columnspan=4,sticky="w",padx=6)
        self._update_loop_mode_widgets()
        ttk.Label(outer,textvariable=self.status_var).grid(row=7,column=0,sticky="w",padx=6)
        self.progress=ttk.Progressbar(outer,mode="determinate")
        self.progress.grid(row=8,column=0,sticky="ew",padx=4,pady=4)
        logf=ttk.LabelFrame(outer,text=tr("処理ログ"),padding=6)
        logf.grid(row=9,column=0,sticky="nsew",**pad)
        logf.columnconfigure(0,weight=1); logf.rowconfigure(0,weight=1)
        self.log=tk.Text(logf,height=3,wrap="word",state="disabled",font=("Segoe UI",9))
        self.log.grid(row=0,column=0,sticky="nsew")
        sb=ttk.Scrollbar(logf,orient="vertical",command=self.log.yview); sb.grid(row=0,column=1,sticky="ns")
        self.log.configure(yscrollcommand=sb.set)
        buttons=ttk.Frame(outer); buttons.grid(row=6,column=0,sticky="ew",**pad)
        self.start_btn=ttk.Button(buttons,text=tr("一括変換開始 (Start)"),command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn=ttk.Button(buttons,text=tr("停止 (Stop)"),command=self.stop)
        self.stop_btn.pack(side="left",padx=8)
        self._sync_buttons()

    def _sync_title_box(self,*_):
        if hasattr(self,"title_box") and self.title_box.winfo_exists():
            self.title_box.current(0 if self.language_var.get()=="jp" else 1)

    def _metadata_controls(self,parent,col,label,var,custom,choices):
        ttk.Label(parent,text=label).grid(row=0,column=col,sticky="w",padx=6)
        box=ttk.Combobox(parent,state="readonly",values=[tr(x) for x in choices],width=28)
        box.current(choices.index(var.get()))
        box.grid(row=1,column=col,sticky="ew",padx=6)
        box.bind("<<ComboboxSelected>>",self._metadata_choice_changed)
        entry=ttk.Entry(parent,textvariable=custom)
        entry.grid(row=2,column=col,sticky="ew",padx=6,pady=2)
        return box,entry

    def _update_metadata_entries(self):
        for entry,active in ((self.artist_entry,self.artist_combo.current()==2),
                             (self.album_entry,self.album_combo.current()==2),
                             (self.genre_entry,self.genre_combo.current()==2),
                     (self.composer_entry,self.composer_combo.current()==3)):
            entry.configure(state="normal" if active else "disabled")

    def _sync_buttons(self):
        busy=bool(self.worker and self.worker.is_alive())
        self.start_btn.configure(state="disabled" if busy else "normal")
        self.stop_btn.configure(state="normal" if busy and not self.stop_event.is_set() else "disabled")

    def _toggle_check(self,event):
        if self.tree.identify_column(event.x)=="#1":
            key=self.tree.identify_row(event.y)
            if key:
                if key in self.tree.selection(): self.tree.selection_remove(key)
                else: self.tree.selection_add(key)
                return "break"

    def _selection_changed(self,*_):
        selected=set(self.tree.selection())
        children=self.tree.get_children()
        for key in (self._marked ^ selected):
            if self.tree.exists(key): self.tree.set(key,"check","☑" if key in selected else "☐")
        self._marked = selected
        self.count_var.set(tr("selected_count",selected=len(selected),total=len(children)))
        if len(selected) == 1 and self.loop_mode_var.get() == "repeats":
            self.loop_var.set(str(self.loop_counts.get(next(iter(selected)), 0)))

    def _scope_changed(self):
        selected=set(self.tree.selection())
        children=self.tree.get_children()
        select_all=bool(children) and len(selected)==len(children)
        if children: self.tree.delete(*children)
        self._marked=set()
        self._populate_tree()
        if select_all:
            self.tree.selection_set(self.tree.get_children())
        else:
            self.tree.selection_set([key for key in selected if self.tree.exists(key)])
        self._selection_changed()

    def refresh_tracks(self,select_all=True):
        folder=Path(self.rom_var.get())
        if not self.rom_var.get() or not folder.is_dir():
            messagebox.showwarning(tr("対象なし (No selection)"),tr("PSMDのBCSTMを含む入力フォルダを選択してください"))
            return
        try: names={p.name.casefold() for p in folder.rglob("*.bcstm") if p.is_file()}
        except OSError as exc:
            self._log(str(exc)); return
        self.visible_ids={r["internal_name"] for r in self.records if r["internal_filename"].casefold() in names}
        children=self.tree.get_children()
        if children: self.tree.delete(*children)
        self._marked = set()
        self._populate_tree()
        if select_all: self.tree.selection_set(self.tree.get_children())
        self._selection_changed()
        self._log(tr("scan_count",count=len(self.visible_ids)))
    def _path_row(self, parent, row, label, variable, command) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=3)
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=3)
        ttk.Button(parent, text=tr("参照"), command=command).grid(row=row, column=2, padx=8, pady=3)

    def _combo(self, parent, row, col, label, variable, values, compact=False):
        labels = [tr(label) for _, label in values]
        display = tk.StringVar(value=next((tr(label) for value, label in values
                                          if value == variable.get()), labels[0]))
        combo = ttk.Combobox(parent, values=labels, state="readonly", width=12, textvariable=display)
        combo._display_var = display
        combo.bind("<<ComboboxSelected>>", lambda _event: variable.set(values[combo.current()][0]))
        r = row * 2
        ttk.Label(parent, text=label).grid(row=r, column=col, sticky="w", padx=6, pady=(3, 0))
        combo.grid(row=r+1, column=col, sticky="ew", padx=6, pady=(0, 3))
        return combo

    def _update_audio_controls(self,*_):
        if not hasattr(self,"_audio_boxes"): return
        fmt=self.format_var.get()
        if str(self.depth_var) in self._audio_boxes:
            box,var,values=self._audio_boxes[str(self.depth_var)]
            depths=("16","24","32") if fmt=="WAV" else ("16","24")
            values[:]=[(x,x) for x in depths]
            box.configure(values=list(depths))
            if var.get() not in depths: var.set("24" if var.get()=="32" else "16")
        if str(self.rate_var) in self._audio_boxes:
            box,var,values=self._audio_boxes[str(self.rate_var)]
            rates=("22050","44100","48000") if fmt=="MP3" else ("22050","44100","48000","96000")
            values[:]=[("source","source (Source)")]+[(x,x) for x in rates]
            box.configure(values=[tr(label) for _value,label in values])
            if var.get() not in ("source",)+rates: var.set("48000")
        enabled={str(self.depth_var):fmt!="MP3",str(self.flac_level_var):fmt=="FLAC",
                 str(self.bitrate_var):fmt=="MP3" and self.mp3_mode_var.get()=="CBR",
                 str(self.mp3_mode_var):fmt=="MP3"}
        for name,(box,var,values) in self._audio_boxes.items():
            if not box.winfo_exists(): continue
            box.configure(state="readonly" if enabled.get(name,True) else "disabled")
            for index,(value,_label) in enumerate(values):
                if value==var.get():
                    box.current(index)
                    break

    def _title_for(self, record: dict) -> str:
        return resolve_title(record, self.language_var.get(), APP_DIR)

    def _show_record_details(self, event):
        key=self.tree.identify_row(event.y)
        if not key or key not in self.by_id: return
        record=self.by_id[key]
        lines = [self._title_for(record), f"{tr('内部ID (ID)')}: {key}"]
        research = record.get("research_evidence", {})
        if record.get("status") != "verified":
            lines.append(tr("未収録曲の曲名や使用場面は未確認の場合があります。"))
        messagebox.showinfo(tr("曲情報"), "\n".join(lines))

    def _populate_tree(self) -> None:
        ordered=sorted(self.records,key=lambda r: (0,int(r["jukebox_number"])) if
                       str(r.get("jukebox_number","")).isdigit() else (1,0))
        for record in ordered:
            key = str(record["internal_name"])
            if self.visible_ids is not None and key not in self.visible_ids:
                continue
            number=record.get("jukebox_number")
            if self.output_scope_var.get()=="known_only" and not (
                str(number).isdigit() and 1 <= int(number) <= 171):
                continue
            if self.output_scope_var.get()=="research" and not record.get("research_candidate"):
                continue
            state = self.row_states.get(key, "未処理")
            self.tree.insert("", "end", iid=key, values=("☐", record.get("jukebox_number") or "-",
                self._title_for(record), key, self.loop_counts.get(key, 0), tr(state)))
        self._selection_changed()

    def _refresh_titles(self) -> None:
        for key, record in self.by_id.items():
            if self.tree.exists(key):
                self.tree.set(key, "title", self._title_for(record))

    def _load_loop_settings(self) -> dict[str, int]:
        source = LOOP_SETTINGS if LOOP_SETTINGS.exists() else CONFIG_DIR / "loop_settings.json"
        try:
            data = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict): return {}
        names = {key.casefold():key for key in self.by_id}
        return {names.get(str(k).casefold(),str(k).casefold()): int(v)
                for k, v in data.items() if str(v).isdigit() and 0 <= int(v) <= MAX_REPEATS}

    def _update_loop_mode_widgets(self, _event=None) -> None:
        index = self.loop_mode_combo.current()
        target = index == 2
        self.loop_mode_var.set(("repeats","common","minutes")[max(0,index)])
        self.loop_spin.configure(state="disabled" if target else "normal")
        self.loop_minutes_entry.configure(state="normal" if target else "disabled")
        self.apply_loop_button.configure(state="normal" if index == 0 else "disabled")

    def _genre_changed(self, _event=None):
        index = max(0, self.genre_combo.current())
        self.genre_choice_var.set(GENRE_IDS[index])
        self.genre_var.set(self.genre_custom_var.get() if index == 2 else GENRE_LABELS[index])
        self._update_metadata_entries()

    def _composer_changed(self, _event=None):
        self.composer_choice_var.set(COMPOSER_IDS[max(0,self.composer_combo.current())])
        self._update_metadata_entries()

    def _composer_value(self):
        index=COMPOSER_IDS.index(self.composer_choice_var.get())
        return self.composer_custom_var.get() if index==3 else COMPOSER_NAMES[index]

    def _metadata_choice_changed(self, _event=None) -> None:
        artist = ARTIST_CHOICES[max(0, self.artist_combo.current())]
        album = ALBUM_CHOICES[max(0, self.album_combo.current())]
        self.artist_choice_var.set(artist)
        self.album_choice_var.set(album)
        self.artist_var.set(self.artist_custom_var.get() if artist == CUSTOM_ENTRY else artist)
        self.album_var.set(self.album_custom_var.get() if album == CUSTOM_ENTRY else album)
        self._update_metadata_entries()

    def save_loop_settings(self) -> None:
        LOOP_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        LOOP_SETTINGS.write_text(json.dumps(dict(sorted(self.loop_counts.items())), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._log("追加ループ設定を保存しました")

    def apply_loop(self) -> None:
        if self.loop_mode_var.get() == "minutes":
            messagebox.showinfo(tr("設定方式 (Mode)"), tr("目標分数からループ対応曲ごとの追加回数を自動計算します (Target duration computes repeats for each loopable track)"))
            return
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning(tr("対象なし (No selection)"), tr("曲を選択してください (Select tracks)"))
            return
        try:
            count = int(self.loop_var.get())
        except ValueError:
            messagebox.showerror(tr("入力エラー (Input error)"), tr("追加ループ回数は整数で指定してください (Enter an integer)"))
            return
        if not 0 <= count <= MAX_REPEATS:
            messagebox.showerror(tr("入力エラー (Input error)"), tr("追加ループ回数は0〜32です (Use 0-32)"))
            return
        for key in selected:
            self.loop_counts[key] = count
            self.tree.set(key, "repeats", count)
        self.save_loop_settings()

    def _browse_rom(self) -> None:
        path = filedialog.askdirectory(title=tr("PSMD sound/stream フォルダを選択"))
        if path:
            self.rom_var.set(path)
            self.refresh_tracks()

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title=tr("出力先を選択"))
        if path:
            self.output_var.set(path)

    def _browse_artwork(self) -> None:
        path = filedialog.askopenfilename(title=tr("ジャケット画像"), filetypes=[(tr("Images"), "*.png *.jpg *.jpeg"), (tr("All files"), "*.*")])
        if path:
            self.artwork_var.set(path)
            self._load_artwork_choices()

    def _load_artwork_choices(self) -> None:
        previous = self.artwork_var.get()
        self.artwork_choices = {tr("なし"): ""}
        for path in sorted((APP_DIR / "artwork").glob("*")):
            if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                self.artwork_choices[path.name] = str(path)
        if previous and previous not in self.artwork_choices.values():
            self.artwork_choices[tr("外部") + ": " + Path(previous).name] = previous
        self.artwork_combo["values"] = list(self.artwork_choices)
        selected = next((k for k,v in self.artwork_choices.items() if v == previous), tr("なし"))
        self.artwork_choice_var.set(selected)
        self.artwork_var.set(self.artwork_choices[selected])

    def _select_artwork(self, _event=None) -> None:
        self.artwork_var.set(self.artwork_choices.get(self.artwork_choice_var.get(), ""))

    def _show_artwork_preview(self) -> None:
        path_text = self.artwork_var.get()
        if not path_text or not Path(path_text).is_file():
            messagebox.showinfo(tr("ジャケット画像 (Artwork)"), tr("artwork内の画像を選択してください (Select an image)"))
            return
        path = Path(path_text)
        window = tk.Toplevel(self.root)
        window.title(tr("ジャケット画像プレビュー (Artwork Preview)") + " - " + path.name)
        try:
            from PIL import Image, ImageTk
            # Always display a fixed 480x480 preview surface, while preserving
            # the source aspect ratio and avoiding a full-size raw image.
            with Image.open(path) as source:
                preview = source.convert("RGBA")
            resampling = getattr(Image, "Resampling", Image).LANCZOS
            preview.thumbnail((480, 480), resampling)
            canvas = Image.new("RGBA", (480, 480), (255, 255, 255, 255))
            offset = ((480 - preview.width) // 2, (480 - preview.height) // 2)
            canvas.alpha_composite(preview, offset)
            image = ImageTk.PhotoImage(canvas)
            self.preview_image = image
            ttk.Label(window, image=image).pack(padx=10, pady=10)
            window.resizable(False, False)
        except Exception as exc:
            window.destroy()
            messagebox.showerror(tr("プレビューエラー (Preview error)"), tr("画像を表示できません") + f": {exc}")

    def _command(self, keys: list[str] | None = None) -> list[str]:
        runner = [str(PIPELINE_EXE)] if getattr(sys, "frozen", False) and PIPELINE_EXE.is_file() else [sys.executable, str(PIPELINE)]
        if self.loop_mode_var.get() == "minutes":
            loop_minutes = self.loop_minutes_var.get().strip() or "0"
        else:
            loop_minutes = "0"
        self._metadata_choice_changed()
        self._genre_changed()
        self._composer_changed()
        session = uuid.uuid4().hex
        session_dir = APP_DIR / "temp" / ("run_" + session)
        session_dir.mkdir(parents=True, exist_ok=True)
        self.cancel_file = session_dir / "cancel"
        command = runner + ["--input", self.rom_var.get(), "--output", self.output_var.get(), "--language", self.language_var.get(), "--format", self.format_var.get(), "--sample-rate", self.rate_var.get(), "--channels", self.channels_var.get(), "--bit-depth", self.depth_var.get(), "--bitrate", self.bitrate_var.get(), "--mp3-mode", self.mp3_mode_var.get(), "--flac-level", self.flac_level_var.get(), "--loop-repeats", "0", "--loop-minutes", loop_minutes, "--loop-settings-path", str(LOOP_SETTINGS), "--fadeout", self.fade_var.get(), "--artist", self.artist_var.get(), "--album", self.album_var.get(), "--genre", self.genre_var.get(), "--composer", self._composer_value(), "--jobs", self.jobs_var.get(), "--temp-session", session]
        mode = self.loop_mode_var.get()
        command += ["--cancel-file", str(self.cancel_file)]
        command += ["--loop-mode", {"repeats":"track","common":"common","minutes":"target"}[mode]]
        if mode == "common":
            command[command.index("--loop-repeats") + 1] = self.loop_var.get()
        if keys and len(keys) > 100:
            folder = APP_DIR / "temp" / ("run_" + session)
            folder.mkdir(parents=True, exist_ok=True)
            selection = folder / "selection.json"
            selection.write_text(json.dumps(keys, ensure_ascii=False), encoding="utf-8")
            command += ["--selection-file", str(selection)]
        elif keys:
            # An explicitly selected track is always intentional, including
            # an unknown record. Batch mode uses the radio selection below.
            for key in keys:
                command += ["--track", key]
        if self.output_scope_var.get() == "with_candidates":
            command += ["--include-candidates"]
        command += ["--tags"]
        if self.artwork_var.get():
            command += ["--artwork", self.artwork_var.get()]
        return command

    def start(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        try:
            jobs = int(self.jobs_var.get())
            fade = float(self.fade_var.get())
            repeats = int(self.loop_var.get())
            if not 1 <= jobs <= MAX_JOBS or not math.isfinite(fade) or not 0 <= fade <= 60 or not 0 <= repeats <= MAX_REPEATS:
                raise ValueError
        except ValueError:
            messagebox.showerror(tr("入力エラー (Input error)"), tr("数値設定を確認してください"))
            return
        if self.loop_mode_var.get() == "minutes":
            try:
                target_minutes = float(self.loop_minutes_var.get().strip())
            except ValueError:
                target_minutes = 0
            if not math.isfinite(target_minutes) or not 0 < target_minutes <= 240:
                messagebox.showerror(tr("入力エラー (Input error)"), tr("目標時間は0より大きく240分以下で指定してください (Enter a target greater than 0 and at most 240 minutes)"))
                return
        if not self.rom_var.get().strip() or not Path(self.rom_var.get()).is_dir():
            messagebox.showerror(tr("入力エラー (Input error)"), tr("PSMDのBCSTMを含む入力フォルダを選択してください"))
            return
        if not self.output_var.get().strip() or output_inside_input(self.rom_var.get(), self.output_var.get()):
            messagebox.showerror(tr("入力エラー (Input error)"), tr("出力先は入力フォルダの外に指定してください"))
            return
        selected = list(self.tree.selection())
        if not selected:
            messagebox.showwarning(tr("対象なし (No selection)"), tr("曲を選択してください (Select tracks)"))
            return
        if selected and self.output_scope_var.get() == "known_only":
            in_scope = [key for key in selected
                        if str(self.by_id.get(key, {}).get("jukebox_number", "")).isdigit()
                        and 1 <= int(self.by_id[key]["jukebox_number"]) <= 171]
            excluded = len(selected) - len(in_scope)
            if excluded:
                if not in_scope:
                    messagebox.showinfo(tr("出力対象 (Output scope)"), tr("選択曲は公式ジュークボックス171曲の範囲外です"))
                    return
                self.events.put(("log", f"出力対象外を除外: {excluded} 曲 (公式ジュークボックス 1〜171 のみ)"))
            selected = in_scope
        # A blank selection means "run the selected scope", never "force all
        # visible BGM IDs". Explicit row selections still take precedence.
        commands = [self._command(selected if selected else None)]
        self.stop_event.clear()
        expected = len(selected) if selected else (171 if self.output_scope_var.get() == "known_only" else 227)
        self.progress.configure(maximum=max(expected, 1), value=0)
        self.worker = threading.Thread(target=self._run, args=(commands, selected or [self.output_scope_var.get()]), daemon=True)
        self.worker.start()
        self._sync_buttons()

    def _run(self, commands: list[list[str]], selected: list[str]) -> None:
        for index, command in enumerate(commands, start=1):
            if self.stop_event.is_set():
                self._cleanup_temp_session(command[command.index("--temp-session") + 1])
                break
            scope = selected[index - 1] if len(commands) > 1 else tr("log_all")
            self.events.put(("log", tr("log_start", scope=scope)))
            temp_session = command[command.index("--temp-session") + 1]
            try:
                child_env = os.environ.copy()
                child_env["PYTHONUTF8"] = "1"
                child_env["PYTHONIOENCODING"] = "utf-8"
                self.process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=child_env, creationflags=NO_WINDOW)
                assert self.process.stdout is not None
                for line in self.process.stdout:
                    self.events.put(("output", line.rstrip()))
                returncode = self.process.wait()
                if self.stop_event.is_set():
                    break
                if returncode != 0:
                    self.events.put(("error", f"処理失敗 (Failed): exit={returncode}"))
                else:
                    self.events.put(("progress", len(selected)))
            except Exception as exc:
                self.events.put(("error", str(exc)))
                break
            finally:
                self.process = None
                self._cleanup_temp_session(temp_session, command[command.index("--output") + 1])
        self.events.put(("done", None))

    def _cleanup_temp_session(self, session: str, output: str = "") -> None:
        if not session or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for character in session):
            return
        temp_root = APP_DIR / "temp"
        run_temp = temp_root / f"run_{session}"
        try:
            if run_temp.resolve().parent != temp_root.resolve():
                return
        except OSError:
            return
        shutil.rmtree(run_temp, ignore_errors=True)
        try:
            temp_root.rmdir()
        except OSError:
            pass
        if output:
            output_root = Path(output).resolve()
            stage = output_root / (".psmd-run_" + session)
            if stage.resolve().parent == output_root:
                shutil.rmtree(stage, ignore_errors=True)

    def stop(self) -> None:
        self.stop_event.set()
        if self.worker and self.worker.is_alive() and getattr(self, "cancel_file", None):
            try: self.cancel_file.touch(exist_ok=True)
            except OSError as exc: self._log(str(exc))
        self._log(tr("停止を要求しました"))
        self._sync_buttons()

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "output":
                    line = str(payload)
                    prefix, separator, body = line.partition(" ")
                    if prefix == "PROGRESS" and separator:
                        try:
                            data = json.loads(body)
                            current = int(data.get("current", 0))
                            total = int(data.get("total", 0))
                            self.progress.configure(maximum=total, value=current)
                            self.status_var.set(f"{current}/{total} {data.get('internal_id')}")
                            key = data.get("internal_id")
                            state = {"converted":"完了","skipped":"スキップ","error":"エラー"}.get(data.get("status"))
                            if key in self.by_id and state:
                                self.row_states[key] = state
                                if self.tree.exists(key): self.tree.set(key, "state", tr(state))
                        except ValueError:
                            self._log(line)
                    elif prefix in {"LOG", "ERROR", "ROM", "DONE"} and separator:
                        try:
                            data = json.loads(body)
                            if prefix == "LOG":
                                message = str(data.get("message", ""))
                                self._log(message)
                            elif prefix == "ERROR":
                                self._log(tr("log_error", id=data.get("internal_id",""),
                                             message=localize_message(str(data.get("message","")))).strip())
                            elif prefix == "ROM":
                                self._log(f"ROM: {data.get('title', '')} / {data.get('game_code', '')} / {data.get('region', '?')} / SMD={data.get('smd_count')} SWD={data.get('swd_count')}")
                            else:
                                self._log(tr("log_done", converted=data.get("converted",0),
                                             skipped=data.get("skipped",0), errors=data.get("errors",0)))
                        except (TypeError, ValueError):
                            self._log(line)
                    else:
                        self._log(line)
                elif kind == "progress":
                    self.progress.configure(value=int(payload))
                elif kind == "error":
                    self._log(str(payload))
                elif kind == "log":
                    self._log(str(payload))
                elif kind == "done":
                    self.root.after(100, self._sync_buttons)
                    self.status_var.set(tr("停止済み") if self.stop_event.is_set() else tr("完了 - ログとサマリーを確認してください"))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", localize_message(text) + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")


def _qa_self_test(args) -> int:
    """Explicit opt-in developer smoke test using the real GUI event/worker path."""
    import argparse, time, traceback
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--report",required=True)
    parser.add_argument("--format",choices=("WAV","FLAC","MP3","ALAC"),default="ALAC")
    parser.add_argument("--repeats",type=int,default=0)
    parser.add_argument("--track",action="append",default=[])
    a=parser.parse_args(args)
    report=Path(a.report); result={"passed":False}; root=None
    try:
        if not os.environ.get("PSMD_SETTINGS_DIR"):
            raise RuntimeError("Set PSMD_SETTINGS_DIR to an isolated QA folder")
        if Path(a.output).exists(): raise RuntimeError("QA output must be a new folder")
        def fail_dialog(*values,**kwargs): raise RuntimeError(str(values))
        for kind in ("showerror","showwarning","showinfo"):
            setattr(messagebox,kind,fail_dialog)
        root=tk.Tk(); root.withdraw()
        app=IntegratedApp(root)
        result["window_title"]=root.title()
        result["default_jobs"]=app.jobs_var.get()
        app.rom_var.set(a.input); app.output_var.set(a.output)
        app.language_var.set("jp"); app.format_var.set(a.format)
        app.output_scope_var.set("with_candidates"); app.loop_mode_var.set("common")
        app.loop_var.set(str(a.repeats)); app.refresh_tracks()
        available=list(app.tree.get_children())
        chosen=a.track or available
        if not set(chosen).issubset(available):raise RuntimeError("QA track unavailable")
        app.tree.selection_set(chosen); app._selection_changed()
        result["available"]=len(available); result["selected"]=len(chosen)
        started=time.perf_counter(); app.start()
        if app.worker is None: raise RuntimeError("GUI did not start worker")
        deadline=time.monotonic()+1800
        while app.worker.is_alive():
            root.update(); time.sleep(.02)
            if time.monotonic()>deadline: app.stop(); raise RuntimeError("GUI QA timeout")
        app._poll_events(); root.update()
        result["seconds"]=time.perf_counter()-started
        result["log"]=app.log.get("1.0","end")
        result["row_states"]={k:app.row_states.get(k) for k in chosen}
        result["output_files"]=sorted(x.name for x in Path(a.output).iterdir() if x.is_file())
        result["stage_remaining"]=list(str(x.name) for x in Path(a.output).glob(".psmd-run_*"))
        result["passed"]=len(result["output_files"])==len(chosen) and not result["stage_remaining"] and all(result["row_states"].values())
    except Exception:
        result["error"]=traceback.format_exc()
    finally:
        if root is not None:root.destroy()
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    return 0 if result["passed"] else 1


def main() -> None:
    if len(sys.argv)>1 and sys.argv[1]=="--qa-self-test":
        raise SystemExit(_qa_self_test(sys.argv[2:]))
    root = tk.Tk()
    IntegratedApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()


