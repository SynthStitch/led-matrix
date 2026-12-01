#!/usr/bin/env python3
"""Pick what the LED sign shows. Arrows/j/k move, Enter runs, +/- brightness, s stops, q quits (sign keeps running)."""
import curses, os, subprocess, time

LIB = "/opt/rpi-rgb-led-matrix"
EX = LIB + "/examples-api-use"
CONF = "/opt/signtest/sign.conf"  # this sign's panel flags; see sign.conf.example

def load_flags():
    with open(CONF) as f:
        return " ".join(line.split("#")[0] for line in f).split()

FLAGS = load_flags()
# Matches every sign program by its path (anchored, so this menu itself never matches).
# Names alone fail: pkill -x only sees the first 15 characters ("scrolling-text-").
PATTERN = "^/opt/(rpi-rgb-led-matrix|signtest|aop)/"
AOP = "/opt/aop/examples"  # Marc Merlin's demos (ArduinoOnPc); panel layout is compiled into them, see CLAUDE.md

def demo(n, *extra): return [EX + "/demo", "-D", str(n), *extra]
def aop(name): return [f"{AOP}/{name}/{name}"]
ITEMS = [
    ("Aurora (13 effects)",  aop("Aurora")),
    ("Matrix rain and more", aop("Sublime_Demos")),
    ("TwinkleFOX",           aop("TwinkleFOX")),
    ("Table Mark Estes",     aop("Table_Mark_Estes")),
    ("Plasma",               aop("PlasmaAnimation")),
    ("Fireworks",            aop("FireWorks2")),
    ("Pac-Man",              ["/opt/signtest/pacman", "96"]),  # 96 = visible rows on the nine-panel frame
    ("Tetris",               ["/opt/signtest/tetris", "96"]),
    ("Shapes: all, cycling", ["/opt/signtest/shaders", "96"]),
    ("Shapes: Neon shapes",   ["/opt/signtest/shaders", "96", "0"]),
    ("Shapes: 3D torus",      ["/opt/signtest/shaders", "96", "1"]),
    ("Shapes: Kaleidoscope",  ["/opt/signtest/shaders", "96", "2"]),
    ("Shapes: Voronoi cells", ["/opt/signtest/shaders", "96", "3"]),
    ("Shapes: Tunnel",        ["/opt/signtest/shaders", "96", "4"]),
    ("Shapes: Metaballs",     ["/opt/signtest/shaders", "96", "5"]),
    ("Shapes: Plasma",        ["/opt/signtest/shaders", "96", "6"]),
    ("Game of Life",         demo(7, "-m", "80")),
    ("Colour evolution",     demo(10, "-m", "30")),
    ("Sandpile",             demo(6, "-m", "10")),
    ("Volume bars",          demo(9, "-m", "60")),
    ("Langton\x27s ant",     demo(8, "-m", "5")),
    ("Pulsing colour",       demo(4)),
    ("Brightness pulse",     demo(11)),
    ("Spinning square",      demo(0)),
    ("3D cube",              demo(12)),
    ("Clock",                [EX + "/clock", "-f", LIB + "/fonts/texgyre-27.bdf", "-x", "8", "-y", "14", "-C", "0,200,255"]),
    ("Scrolling text...",    None),   # asks for the text
    ("Panel ID test",        ["/opt/signtest/panel-id"]),
    ("Colour cycle test",    ["/opt/signtest/color-cycle"]),
]

# Videos converted on a PC with tools/ledvideo.py; each .ledv in this folder becomes a menu entry.
VIDEOS = "/opt/signtest/videos"
if os.path.isdir(VIDEOS):
    ITEMS[:0] = [(f"Video: {os.path.splitext(f)[0]}", ["/opt/signtest/videoplay", os.path.join(VIDEOS, f)])
                 for f in sorted(os.listdir(VIDEOS)) if f.endswith(".ledv")]

# cycle.py runs as "python3 /opt/signtest/cycle.py", which PATTERN does not match; stop it first, separately,
# so it cannot start its next design while we clean up.
CYCLE = "/opt/signtest/cycle.py"
CYCLE_PATTERN = r"^(/usr/bin/)?python3 /opt/signtest/cycle\.py"
ITEMS[0:0] = [("Cycle everything", [CYCLE]), ("Cycle: Akira clips", [CYCLE, "--only", "akira"]),
              ("Live: PC screen / TouchDesigner", ["/opt/signtest/tdlive"])]  # 96x96 rgb24 frames on UDP 5005

def running():
    return subprocess.run(["pgrep", "-f", PATTERN], stdout=subprocess.DEVNULL).returncode == 0

def stop():
    subprocess.run(["pkill", "-TERM", "-f", CYCLE_PATTERN])
    # Wait for the old program to exit before starting another: two at once fight over the panels.
    subprocess.run(["pkill", "-TERM", "-f", PATTERN])
    for _ in range(30):
        if not running(): return
        time.sleep(0.1)
    subprocess.run(["pkill", "-KILL", "-f", PATTERN])
    time.sleep(0.5)

def start(cmd, brightness):
    stop()
    # Merlin demos ignore flags (layout and brightness are compiled in) and expect to run from their folder.
    merlin = cmd[0].startswith(AOP)
    args = cmd if merlin else cmd + FLAGS + [f"--led-brightness={brightness}"]
    # New session + no stdin so it outlives this menu and the ssh connection.
    subprocess.Popen(args, cwd=os.path.dirname(cmd[0]) if merlin else None, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

def ask(scr, prompt):
    curses.echo(); curses.curs_set(1)
    h, _ = scr.getmaxyx(); scr.addstr(h - 1, 0, prompt); scr.clrtoeol()
    text = scr.getstr(h - 1, len(prompt), 60).decode(errors="ignore")
    curses.noecho(); curses.curs_set(0)
    return text

def put(scr, y, x, text, attr=0):
    # Clip to the window: curses raises if anything is drawn past the right or bottom edge.
    h, w = scr.getmaxyx()
    if 0 <= y < h and x < w - 1:
        scr.addstr(y, x, text[:w - 1 - x], attr)

def main(scr):
    curses.curs_set(0)
    sel, top, bright, last, status = 0, 0, 40, None, "Nothing started from this menu yet."
    while True:
        scr.erase()
        h, _ = scr.getmaxyx()
        rows = max(1, h - 5)  # list height: title, help, blank line above; blank and status line below
        top = min(max(top, sel - rows + 1), sel)  # scroll just enough to keep the selection in view
        put(scr, 0, 0, "LED sign", curses.A_BOLD)
        put(scr, 1, 0, "Enter run   +/- brightness   s stop   q quit (sign keeps running)   PgUp/PgDn scroll")
        for row, i in enumerate(range(top, min(top + rows, len(ITEMS)))):
            put(scr, 3 + row, 2, ("> " if i == sel else "  ") + ITEMS[i][0], curses.A_REVERSE if i == sel else 0)
        more = f"   ({sel + 1} of {len(ITEMS)})" if len(ITEMS) > rows else ""
        put(scr, 4 + rows, 0, f"Brightness {bright}%   {status}{more}")
        k = scr.getch()
        if k in (ord("q"), 27): return
        if k in (curses.KEY_UP, ord("k")): sel = (sel - 1) % len(ITEMS)
        elif k in (curses.KEY_DOWN, ord("j")): sel = (sel + 1) % len(ITEMS)
        elif k == curses.KEY_PPAGE: sel = max(0, sel - rows)
        elif k == curses.KEY_NPAGE: sel = min(len(ITEMS) - 1, sel + rows)
        elif k == ord("s"): stop(); last = None; status = "Stopped."
        elif k in (ord("+"), ord("=")) or k == ord("-"):
            bright = max(5, min(100, bright + (10 if k != ord("-") else -10)))
            if last: start(last[1], bright); status = f"Showing {last[0]}."
        elif k in (10, 13, curses.KEY_ENTER):
            name, cmd = ITEMS[sel]
            if cmd is None:
                text = ask(scr, "Text to scroll: ")
                if not text: continue
                cmd = [EX + "/scrolling-text-example", "-f", LIB + "/fonts/9x18B.bdf", "-y", "22", "-s", "6", "-C", "255,80,0", text]
                name = f"\"{text}\""
            last = (name, cmd); start(cmd, bright); status = f"Showing {name}."

if __name__ == "__main__":
    curses.wrapper(main)
