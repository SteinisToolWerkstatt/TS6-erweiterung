import argparse
import configparser
import os
import queue
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from appearance import ACCENT, BACKGROUND, apply_theme
from channel import Channels, automatic, clean
from remote import Remote
from settings import Settings, config_home
from speech import play, render, write_wav
from voices import BUILTINS, LANGUAGES, available, install


class Window:
    def __init__(self, root, settings):
        self.root, self.settings = root, settings
        self.channels = Channels()
        self.events = queue.Queue()
        self.audio = queue.Queue(maxsize=24)
        self.revision = 0
        self.remote = None
        self.people = {}
        self.voice_folder = settings.folder / "stimmen"
        self.voices = available(self.voice_folder)
        root.title("TS6-Kanalansage")
        self.ui_fonts = apply_theme(root)
        frame = ttk.Frame(root, padding=(18, 14))
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)

        header = ttk.Frame(frame)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.columnconfigure(1, weight=1)
        size = root.winfo_pixels("24p")
        wave = tk.Canvas(header, width=size, height=size, background=BACKGROUND,
                         highlightthickness=0, takefocus=0)
        wave.grid(row=0, column=0, padx=(0, 9))
        for i, amplitude in enumerate((0.16, 0.30, 0.46, 0.23, 0.13)):
            x = size * (0.10 + 0.20 * i)
            wave.create_line(x, size * (0.5 - amplitude), x, size * (0.5 + amplitude),
                             fill=ACCENT, width=max(2, size // 11), capstyle="round")
        ttk.Label(header, text="Kanalansage", style="Title.TLabel").grid(row=0, column=1, sticky="w")
        self.status = tk.StringVar(value="Verbindung zu TS6 wird aufgebaut …")
        status = ttk.Label(header, textvariable=self.status, style="Status.TLabel", wraplength=520)
        status.grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 0))
        header.bind("<Configure>", lambda e: status.configure(wraplength=max(1, e.width)))

        controls = ttk.Frame(frame, style="Panel.TFrame", padding=(14, 10))
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        controls.columnconfigure(1, weight=1)
        ttk.Label(controls, text="Ansagesprache", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        self.language = tk.StringVar(value=LANGUAGES[settings.data["language"]])
        language_box = ttk.Combobox(controls, textvariable=self.language, values=tuple(LANGUAGES.values()),
                                    state="readonly", width=9)
        language_box.grid(row=1, column=0, sticky="w", padx=(0, 7), pady=(3, 0))
        language_box.bind("<<ComboboxSelected>>", self.change_language)
        ttk.Label(controls, text="Stimme", style="Panel.TLabel").grid(row=0, column=1, sticky="w")
        self.voice = tk.StringVar()
        self.voice_box = ttk.Combobox(controls, textvariable=self.voice, state="readonly", width=14)
        self.voice_box.grid(row=1, column=1, sticky="ew", pady=(3, 0))
        self.voice_box.bind("<<ComboboxSelected>>", self.save_voice)
        self.show_voices()
        ttk.Button(controls, text="Hörprobe", command=self.preview).grid(row=1, column=2, padx=(6, 16), pady=(3, 0))
        ttk.Label(controls, text="Remote-Apps-Port", style="Panel.TLabel").grid(row=0, column=3, columnspan=2, sticky="w")
        self.port = tk.StringVar(value=str(settings.data["port"]))
        ttk.Entry(controls, width=6, textvariable=self.port).grid(row=1, column=3, pady=(3, 0))
        ttk.Button(controls, text="Neu verbinden", command=self.reconnect).grid(row=1, column=4, padx=(6, 0), pady=(3, 0))
        self.departures = tk.BooleanVar(value=settings.data["announceDepartures"])
        ttk.Checkbutton(controls, text="Verlassen des Kanals ansagen", variable=self.departures,
                        command=self.save_departures).grid(row=2, column=0, columnspan=5,
                                                          sticky="w", pady=(8, 0))

        people = ttk.Frame(frame, style="Panel.TFrame", padding=(14, 12))
        people.grid(row=2, column=0, sticky="nsew")
        people.columnconfigure(0, weight=1)
        people.rowconfigure(1, weight=1)
        ttk.Label(people, text="Personen im eigenen Kanal", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        table = ttk.Frame(people, style="Panel.TFrame")
        table.grid(row=1, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.list = ttk.Treeview(table, columns=("nick", "call"), show="headings", height=5, selectmode="browse")
        self.list.heading("nick", text="TeamSpeak-Name", anchor="w")
        self.list.heading("call", text="Ansage", anchor="w")
        self.list.column("nick", width=290, minwidth=120)
        self.list.column("call", width=170, minwidth=90)
        self.list.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.list.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.list.configure(yscrollcommand=scroll.set)
        self.list.bind("<<TreeviewSelect>>", self.select)
        edit = ttk.Frame(people, style="Panel.TFrame")
        edit.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ttk.Label(edit, text="Rufname", style="Panel.TLabel").pack(side="left")
        self.alias = tk.StringVar()
        self.entry = ttk.Entry(edit, textvariable=self.alias)
        self.entry.pack(side="left", fill="x", expand=True, padx=8)
        self.save = ttk.Button(edit, text="Speichern", command=self.save_alias, style="Save.TButton")
        self.save.pack(side="left")
        imports = ttk.Frame(frame)
        imports.grid(row=3, column=0, sticky="w", pady=(10, 0))
        self.import_button = ttk.Button(imports, text="Piper-Stimme importieren …", command=self.import_voice)
        self.import_button.pack(side="left", padx=(0, 8))
        ttk.Button(imports, text="TS3-Einstellungen importieren …", command=self.import_names).pack(side="left")
        self.notice = tk.StringVar()
        notice = ttk.Label(frame, textvariable=self.notice, style="Status.TLabel", wraplength=520)
        notice.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        notice.bind("<Configure>", lambda e: notice.configure(wraplength=max(1, e.width)))
        root.update_idletasks()
        root.minsize(frame.winfo_reqwidth(), frame.winfo_reqheight())
        self.select()
        self.start_remote()
        threading.Thread(target=self.speak_loop, daemon=True).start()
        root.after(60, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def start_remote(self):
        self.revision += 1
        revision = self.revision
        if self.remote:
            self.remote.close()
        self.channels.reset()
        self.refresh()
        self.remote = Remote(self.settings.data["port"], self.settings.data["apiKey"],
                             lambda kind, data: self.events.put((revision, kind, data)))
        threading.Thread(target=self.remote.run, daemon=True).start()

    def reconnect(self):
        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self.notice.set("Bitte einen Port von 1 bis 65535 eingeben.")
            return
        self.settings.data.update(port=port, apiKey="")
        self.settings.save()
        self.start_remote()

    def show_voices(self):
        language = self.settings.data["language"]
        self.language.set(LANGUAGES[language])
        self.voice_key = "voice" if language == "de" else "englishVoice"
        self.choices = {v.name: v for v in self.voices if v.language == language}
        self.voice_box.configure(values=tuple(self.choices))
        saved = self.settings.data[self.voice_key]
        self.voice.set(saved if saved in self.choices else next(iter(self.choices)))

    def change_language(self, _event=None):
        self.settings.data["language"] = next(key for key, label in LANGUAGES.items()
                                              if label == self.language.get())
        self.show_voices()
        self.settings.save()

    def save_voice(self, _event=None):
        self.settings.data[self.voice_key] = self.voice.get()
        self.settings.save()

    def save_departures(self):
        self.settings.data["announceDepartures"] = self.departures.get()
        self.settings.save()

    def selected(self):
        selection = self.list.selection()
        return self.people.get(selection[0]) if selection else None

    def select(self, _event=None):
        person = self.selected()
        self.alias.set(self.settings.data["aliases"].get(person.uid, "") if person and person.uid else "")
        for control in (self.entry, self.save):
            control.state(["!disabled"] if person and person.uid else ["disabled"])

    def save_alias(self):
        person = self.selected()
        if not person or not person.uid:
            return
        text = self.alias.get().strip()
        name = clean(text)
        if text and (not name or len(text) > 64):
            self.notice.set("Bitte einen aussprechbaren Rufnamen mit höchstens 64 Zeichen eingeben.")
            return
        if name:
            self.settings.data["aliases"][person.uid] = name
        else:
            self.settings.data["aliases"].pop(person.uid, None)
        self.settings.save()
        self.refresh()
        self.notice.set("Rufname gespeichert." if name else "Automatische Ansage wieder aktiv.")

    def import_names(self):
        home = Path(os.getenv("APPDATA", Path.home() / ".ts3client"))
        if os.name == "nt":
            home /= "TS3Client"
        path = filedialog.askopenfilename(title="TS3-Rufnamen und Stimme übernehmen",
            initialdir=str(home if home.is_dir() else Path.home()),
            filetypes=[("TS3-Rufnamen", "kanalansage-namen.ini"), ("INI-Dateien", "*.ini")])
        if path:
            try:
                count = self.settings.import_ts3(path)
            except (OSError, ValueError, configparser.Error) as err:
                messagebox.showerror("Import fehlgeschlagen", str(err))
                return
            self.show_voices()
            self.refresh()
            self.select()
            self.notice.set("%d Rufnamen importiert." % count)

    def import_voice(self):
        path = filedialog.askopenfilename(parent=self.root, title="Piper-Stimme auswählen (.onnx mit .onnx.json)",
                                          filetypes=[("Piper-Stimme", "*.onnx")])
        if not path:
            return
        self.import_button.state(["disabled"])
        self.notice.set("Stimme wird kopiert und mit Piper geprüft …")

        def copy_and_check():
            try:
                voice = install(path, self.voice_folder, lambda v: render("Max", v))
            except Exception as err:
                self.events.put((None, "import_error", str(err)))
                return
            self.events.put((None, "imported", voice))

        threading.Thread(target=copy_and_check, daemon=True).start()

    def call_name(self, person):
        return self.settings.data["aliases"].get(person.uid) or automatic(person.nickname)

    def refresh(self):
        new = {}
        for sid, cid, person in self.channels.nearby():
            key = sid + ":" + cid
            new[key] = person
            values = (person.nickname, self.call_name(person))
            if self.list.exists(key):
                self.list.item(key, values=values)
            else:
                self.list.insert("", "end", iid=key, values=values)
        for key in self.people.keys() - new.keys():
            self.list.delete(key)
        self.people = new
        if not self.selected():
            self.select()

    def preview(self):
        person = self.selected()
        name = (clean(self.alias.get()) or automatic(person.nickname)) if person else "Max"
        self.enqueue(name, lambda: True)

    def enqueue(self, name, valid, *, departed=False):
        try:
            self.audio.put_nowait((name, self.choices[self.voice.get()], valid, departed))
        except queue.Full:
            self.notice.set("Zu viele gleichzeitige Ansagen.")

    def speak_loop(self):
        while True:
            name, voice, valid, departed = self.audio.get()
            try:
                if valid():
                    rate, pcm = render(name, voice, departed=departed)
                    if valid():
                        play(rate, pcm)
            except Exception as err:
                self.events.put((None, "audio_error", str(err)))

    def announce(self, move):
        if move.departed and not self.settings.data["announceDepartures"]:
            return
        server = self.channels.servers[move.server_id]
        generation = server.generation

        def valid():
            if (self.channels.servers.get(move.server_id) is not server
                    or server.generation != generation or not server.ready):
                return False
            current = server.people.get(move.client_id)
            if move.departed:
                return (self.settings.data["announceDepartures"]
                        and (current is None or current.channel != server.channel()))
            return current is move.person and current.channel == server.channel()

        self.enqueue(self.call_name(move.person), valid, departed=move.departed)

    def poll(self):
        dirty = False
        for _ in range(250):
            try:
                revision, kind, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if revision is not None and revision != self.revision:
                continue
            if kind == "event":
                move = self.channels.apply(payload)
                dirty = True
                if move:
                    self.announce(move)
            elif kind == "reset":
                self.channels.reset()
                dirty = True
            elif kind == "key":
                self.settings.data["apiKey"] = payload
                self.settings.save()
            elif kind == "status":
                self.status.set(payload)
            elif kind == "audio_error":
                self.notice.set("Sprachausgabe: " + payload)
            elif kind in ("imported", "import_error"):
                self.import_button.state(["!disabled"])
                if kind == "import_error":
                    self.notice.set("Import fehlgeschlagen.")
                    messagebox.showerror("Stimmenimport fehlgeschlagen", payload, parent=self.root)
                else:
                    self.voices.append(payload)
                    self.settings.data["language"] = payload.language
                    self.show_voices()
                    self.voice.set(payload.name)
                    self.save_voice()
                    self.notice.set("Stimme importiert. Mit Hörprobe anhören.")
        if dirty:
            self.refresh()
        self.root.after(70, self.poll)

    def close(self):
        self.channels.reset()
        self.remote.close()
        self.root.destroy()


def instance_lock(folder):
    handle = (folder / "instanz.lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-audio", metavar="ORDNER", type=Path)
    args = parser.parse_args()
    if args.test_audio:
        args.test_audio.mkdir(parents=True, exist_ok=True)
        for voice in BUILTINS:
            write_wav(args.test_audio / (voice.name + ".wav"), *render("Max", voice))
            write_wav(args.test_audio / (voice.name + "-Abgang.wav"), *render("Max", voice, departed=True))
        return
    root = tk.Tk()
    root.withdraw()
    try:
        settings = Settings(config_home())
        lock = instance_lock(settings.folder)
        if lock is None:
            messagebox.showinfo("TS6-Kanalansage", "Die Kanalansage läuft bereits.")
            return
        with lock:
            Window(root, settings)
            root.deiconify()
            root.mainloop()
    except (OSError, ValueError) as err:
        messagebox.showerror("TS6-Kanalansage", str(err))


if __name__ == "__main__":
    main()
