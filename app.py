import argparse
import configparser
import os
import queue
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from channel import Channels, automatic, clean
from remote import Remote
from settings import Settings, VOICES, config_home
from speech import play, render, write_wav


class Window:
    def __init__(self, root, settings):
        self.root, self.settings = root, settings
        self.channels = Channels()
        self.events = queue.Queue()
        self.audio = queue.Queue(maxsize=24)
        self.revision = 0
        self.remote = None
        self.people = {}
        root.title("TS6-Kanalansage")
        root.minsize(540, 390)
        frame = ttk.Frame(root, padding=18)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=1)
        self.status = tk.StringVar()
        ttk.Label(frame, textvariable=self.status, wraplength=480).grid(row=0, column=0, sticky="w")
        line = ttk.Frame(frame)
        line.grid(row=1, column=0, sticky="ew", pady=(12, 4))
        ttk.Label(line, text="Stimme").pack(side="left")
        self.voice = tk.StringVar(value=settings.data["voice"])
        choice = ttk.Combobox(line, textvariable=self.voice, values=VOICES, state="readonly", width=13)
        choice.pack(side="left", padx=8)
        choice.bind("<<ComboboxSelected>>", self.save_voice)
        ttk.Button(line, text="Hörprobe", command=self.preview).pack(side="left")
        line2 = ttk.Frame(frame)
        line2.grid(row=2, column=0, sticky="w", pady=4)
        ttk.Label(line2, text="Remote-Apps-Port").pack(side="left")
        self.port = tk.StringVar(value=str(settings.data["port"]))
        ttk.Entry(line2, width=7, textvariable=self.port).pack(side="left", padx=8)
        ttk.Button(line2, text="Neu verbinden", command=self.reconnect).pack(side="left")
        ttk.Label(frame, text="Personen im eigenen Kanal").grid(row=3, column=0, sticky="w", pady=(10, 4))
        self.list = ttk.Treeview(frame, columns=("nick", "call"), show="headings", height=5, selectmode="browse")
        self.list.heading("nick", text="TeamSpeak-Name")
        self.list.heading("call", text="Ansage")
        self.list.grid(row=4, column=0, sticky="nsew")
        self.list.bind("<<TreeviewSelect>>", self.select)
        edit = ttk.Frame(frame)
        edit.grid(row=5, column=0, sticky="ew", pady=(10, 3))
        ttk.Label(edit, text="Rufname").pack(side="left")
        self.alias = tk.StringVar()
        self.entry = ttk.Entry(edit, textvariable=self.alias)
        self.entry.pack(side="left", fill="x", expand=True, padx=8)
        self.save = ttk.Button(edit, text="Speichern", command=self.save_alias)
        self.save.pack(side="left")
        ttk.Button(frame, text="TS3-Einstellungen importieren …", command=self.import_names).grid(row=6, column=0, sticky="w", pady=(8, 0))
        self.notice = tk.StringVar()
        ttk.Label(frame, textvariable=self.notice, wraplength=480).grid(row=7, column=0, sticky="w", pady=(6, 0))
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

    def save_voice(self, _event=None):
        self.settings.data["voice"] = self.voice.get()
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
            self.voice.set(self.settings.data["voice"])
            self.refresh()
            self.select()
            self.notice.set("%d Rufnamen importiert." % count)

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

    def enqueue(self, name, valid):
        try:
            self.audio.put_nowait((name, self.voice.get(), valid))
        except queue.Full:
            self.notice.set("Zu viele gleichzeitige Ansagen.")

    def speak_loop(self):
        while True:
            name, voice, valid = self.audio.get()
            try:
                if valid():
                    rate, pcm = render(name, voice)
                    if valid():
                        play(rate, pcm)
            except Exception as err:
                self.events.put((None, "audio_error", str(err)))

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
                joined = self.channels.apply(payload)
                dirty = True
                if joined:
                    sid, cid = joined
                    server = self.channels.servers[sid]
                    person = server.people[cid]
                    generation = server.generation
                    def valid(s=sid, c=cid, old=server, p=person, g=generation):
                        return (self.channels.servers.get(s) is old and old.generation == g and
                                old.people.get(c) is p and p.channel == old.channel())
                    self.enqueue(self.call_name(person), valid)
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
        for voice in VOICES:
            write_wav(args.test_audio / (voice + ".wav"), *render("Max", voice))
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
