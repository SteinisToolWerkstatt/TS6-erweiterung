from tkinter import font, ttk


BACKGROUND = "#171c29"
PANEL = "#222a3c"
FIELD = "#181f30"
TEXT = "#eef3ff"
MUTED = "#bdc8dc"
BORDER = "#46546c"
ACCENT = "#91c0ff"
SELECTED = "#334e73"


def apply_theme(root):
    root.configure(background=BACKGROUND)
    style = ttk.Style(root)
    # Clam uses Tk's colors for controls on both platforms.
    style.theme_use("clam")
    normal = font.nametofont("TkDefaultFont", root=root)
    heading = normal.copy()
    heading.configure(weight="bold", size=normal.actual("size") + 2)
    title = normal.copy()
    title.configure(weight="bold", size=normal.actual("size") + 7)
    row_height = normal.metrics("linespace")
    style.configure(".", font=normal, background=BACKGROUND, foreground=TEXT,
                    bordercolor=BORDER, darkcolor=BORDER, lightcolor=BORDER,
                    focuscolor=ACCENT, troughcolor=FIELD, selectbackground=SELECTED,
                    selectforeground=TEXT)
    style.configure("Title.TLabel", font=title)
    style.configure("Status.TLabel", foreground=MUTED)
    style.configure("Panel.TFrame", background=PANEL)
    style.configure("Panel.TLabel", background=PANEL, foreground=MUTED)
    style.configure("Section.TLabel", background=PANEL, font=heading)
    style.configure("TButton", background="#303d54", padding=(10, 5), anchor="center")
    style.map("TButton", background=[("disabled", PANEL), ("pressed", SELECTED),
                                     ("active", "#3c506f")],
              foreground=[("disabled", "#94a3ba")],
              bordercolor=[("focus", ACCENT), ("active", ACCENT)])
    style.configure("Save.TButton", background=ACCENT, foreground=FIELD)
    style.map("Save.TButton", background=[("disabled", "#30394c"), ("pressed", "#73a7eb"),
                                          ("active", "#b2d3ff")],
              foreground=[("disabled", "#99a7bd")])
    style.configure("TCheckbutton", background=PANEL, foreground=TEXT, indicatorbackground=FIELD,
                    indicatorforeground=FIELD, padding=(1, 3))
    style.map("TCheckbutton", background=[("active", PANEL)],
              indicatorbackground=[("selected", ACCENT), ("active", SELECTED)])
    for widget in ("TCombobox", "TEntry"):
        style.configure(widget, fieldbackground=FIELD, background=FIELD, foreground=TEXT,
                        insertcolor=TEXT, arrowcolor=ACCENT, padding=5, borderwidth=1)
        style.map(widget, fieldbackground=[("disabled", PANEL), ("readonly", FIELD)],
                  foreground=[("disabled", MUTED), ("readonly", TEXT)],
                  bordercolor=[("focus", ACCENT)],
                  darkcolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
                  background=[("active", SELECTED)])
    # The open combobox menu is a classic Tk Listbox, outside the ttk theme.
    for option, value in (("background", FIELD), ("foreground", TEXT),
                          ("selectBackground", SELECTED), ("selectForeground", TEXT),
                          ("font", normal)):
        root.option_add("*TCombobox*Listbox." + option, value)
    style.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT,
                    rowheight=row_height + 12, borderwidth=1, relief="flat")
    style.map("Treeview", background=[("selected", SELECTED)],
              foreground=[("selected", TEXT)], bordercolor=[("focus", ACCENT)])
    style.configure("Treeview.Heading", background="#2b354a", foreground=MUTED,
                    padding=(8, 5), relief="flat", borderwidth=0)
    style.map("Treeview.Heading", background=[("active", "#334058")])
    style.configure("Vertical.TScrollbar", background="#3d4d65", arrowcolor=TEXT,
                    troughcolor=FIELD, borderwidth=0, arrowsize=11)
    style.map("Vertical.TScrollbar", background=[("active", "#526582")])
    # Keep Tk's named fonts alive while the styles refer to them.
    return heading, title
