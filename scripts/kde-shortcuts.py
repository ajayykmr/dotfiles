#!/usr/bin/env python3
"""Sync KDE global shortcuts between fedora/prefs/kde-shortcuts and the session.

KWin keeps global shortcuts in memory and reads ~/.config/kglobalshortcutsrc
only at startup, rewriting it from memory on every change, so editing the file
doesn't work. This sets and reads them over D-Bus (org.kde.KGlobalAccel), the
way System Settings does.

  apply: repo -> KDE. Run by home/.chezmoiscripts/run_onchange_after_kde-prefs-apply.sh.tmpl
  save:  KDE -> repo. Run by scripts/kde-prefs-re-add.sh (chezmoi re-add)

Exit codes: 0 done, 1 a line failed, 2 usage error, 3 no Plasma session
(the org.kde.kglobalaccel D-Bus service isn't running).
"""

import argparse
import re
import subprocess
import sys

VERSION = "1.0.0"
SERVICE = "org.kde.kglobalaccel"

# Qt key codes (Qt::Key) and their names in QKeySequence::PortableText, the
# format kglobalshortcutsrc and System Settings use. Letters, digits and
# punctuation are their ASCII code; F1-F35 are computed.
MODIFIERS = [("Meta", 0x10000000), ("Ctrl", 0x04000000), ("Alt", 0x08000000),
             ("Shift", 0x02000000), ("Num", 0x20000000)]
MODIFIER_MASK = 0xFE000000
NAMED_KEYS = {
    "Esc": 0x1000000, "Tab": 0x1000001, "Backtab": 0x1000002, "Backspace": 0x1000003,
    "Return": 0x1000004, "Enter": 0x1000005, "Ins": 0x1000006, "Del": 0x1000007,
    "Pause": 0x1000008, "Print": 0x1000009, "SysReq": 0x100000A, "Home": 0x1000010,
    "End": 0x1000011, "Left": 0x1000012, "Up": 0x1000013, "Right": 0x1000014,
    "Down": 0x1000015, "PgUp": 0x1000016, "PgDown": 0x1000017, "Space": 0x20,
    "Menu": 0x1000055,
    # A modifier pressed on its own, such as Meta for the application launcher
    "Shift": 0x1000020, "Meta": 0x1000022, "Alt": 0x1000023,
    "Volume Down": 0x1000070, "Volume Mute": 0x1000071, "Volume Up": 0x1000072,
    "Media Play": 0x1000080, "Media Stop": 0x1000081, "Media Previous": 0x1000082,
    "Media Next": 0x1000083, "Media Pause": 0x1000085,
    "Toggle Media Play/Pause": 0x1000086, "Media Fast Forward": 0x1000102,
    "Media Rewind": 0x10000C5,
    "Monitor Brightness Up": 0x10000B2, "Monitor Brightness Down": 0x10000B3,
    "Keyboard Light On/Off": 0x10000B4, "Keyboard Brightness Up": 0x10000B5,
    "Keyboard Brightness Down": 0x10000B6,
    "Microphone Mute": 0x1000113, "Microphone Volume Up": 0x100011D,
    "Microphone Volume Down": 0x100011E,
    "Power Off": 0x10000B7, "Power Down": 0x100010B, "Sleep": 0x1020004,
    "Hibernate": 0x1000108, "Battery": 0x10000FE, "Search": 0x1000092, "Launch (C)": 0x10000AE,
    "Calculator": 0x10000CB, "Launch Mail": 0x10000A0, "Home Page": 0x1000090,
    "Touchpad Toggle": 0x1000110, "Touchpad On": 0x1000111, "Touchpad Off": 0x1000112,
}
for _n in range(1, 36):
    NAMED_KEYS[f"F{_n}"] = 0x1000030 + _n - 1
KEY_BY_NAME = {name.lower(): code for name, code in NAMED_KEYS.items()}
NAME_BY_KEY = {code: name for name, code in NAMED_KEYS.items()}
NONE = "none"


class Failure(Exception):
    """A line or a D-Bus call failed; exit 1."""


class NoSession(Exception):
    """The global shortcut service isn't running; exit 3."""


def combo_to_int(text):
    """'Meta+Shift+A' -> Qt combined key code."""
    if text.endswith("++") or text == "+":
        mods, key = text[:-2], "+"
    else:
        mods, _, key = text.rpartition("+")
    code = 0
    for mod in filter(None, mods.split("+")):
        value = dict((m.lower(), v) for m, v in MODIFIERS).get(mod.lower())
        if value is None:
            raise ValueError(f"unknown modifier {mod!r} in {text!r}")
        code |= value
    if key.lower() in KEY_BY_NAME:
        return code | KEY_BY_NAME[key.lower()]
    if len(key) == 1 and 0x21 <= ord(key) <= 0x7E:
        return code | ord(key.upper())
    raise ValueError(f"unknown key {key!r} in {text!r}")


def int_to_combo(code):
    """Qt combined key code -> 'Meta+Shift+A'."""
    key = code & ~MODIFIER_MASK
    parts = [m for m, v in MODIFIERS if code & v]
    if key in NAME_BY_KEY:
        parts.append(NAME_BY_KEY[key])
    elif 0x21 <= key <= 0x7E:
        parts.append(chr(key))
    else:
        raise ValueError(f"key code {key:#x} isn't in this script's key table")
    return "+".join(parts)


def shortcut_to_ints(text):
    """'Meta+K, Meta+L' (a key sequence of up to 4 combinations) -> [int, ...]."""
    combos = [combo_to_int(c) for c in text.split(", ")]
    if len(combos) > 4:
        raise ValueError(f"more than 4 key combinations in {text!r}")
    return combos


def ints_to_shortcut(codes):
    return ", ".join(int_to_combo(c) for c in codes if c)


def gdbus(method, *args):
    cmd = ["gdbus", "call", "--session", "--dest", SERVICE, "--object-path", "/kglobalaccel",
           "--method", f"org.kde.KGlobalAccel.{method}", *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise Failure(f"gdbus {method} failed: {result.stderr.strip()}")
    return result.stdout


def check_session():
    try:
        result = subprocess.run(
            ["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
             "--object-path", "/org/freedesktop/DBus",
             "--method", "org.freedesktop.DBus.NameHasOwner", SERVICE],
            capture_output=True, text=True)
    except FileNotFoundError:
        raise NoSession("gdbus isn't installed")
    if result.returncode != 0 or "true" not in result.stdout:
        raise NoSession(f"{SERVICE} isn't running on the session bus (no Plasma session)")


def action_id(component, action):
    return repr([component, action, "", ""])


def get_keys(component, action):
    """The action's shortcuts as a list of key sequences, each a list of ints."""
    out = gdbus("shortcutKeys", action_id(component, action))
    return [[int(n) for n in seq.split(",")] for seq in re.findall(r"\[([\d,\s]+)\]", out)]


def set_keys(component, action, sequences):
    if sequences:
        arg = "[" + ", ".join(f"({(seq + [0] * 4)[:4]},)" for seq in sequences) + "]"
    else:
        arg = "@a(ai) []"
    gdbus("setForeignShortcutKeys", action_id(component, action), arg)


def normalize(sequences):
    """Drop the zero padding D-Bus adds, so sequences compare equal."""
    return [[c for c in seq if c] for seq in sequences if any(seq)]


def same(a, b):
    """KGlobalAccel keeps an action's shortcuts as a set: compare without order."""
    return sorted(map(tuple, a)) == sorted(map(tuple, b))


def read_lines(path):
    """(all lines, [(index, component, action, [shortcut, ...])]) of a prefs file."""
    lines = open(path, encoding="utf-8").read().split("\n")
    rows = []
    for i, line in enumerate(lines):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3 or not all(parts):
            print(f"skipped {path}:{i + 1}: expected <component> <action> <shortcut>..., "
                  f"tab-separated: {line!r}", file=sys.stderr)
            continue
        component, action, *shortcuts = parts
        if shortcuts == [NONE]:
            shortcuts = []
        rows.append((i, component, action, shortcuts))
    return lines, rows


def show(sequences):
    """For messages only: a key outside the table shows as its hex code."""
    def one(seq):
        try:
            return ints_to_shortcut(seq)
        except ValueError:
            return ", ".join(f"{c:#x}" for c in seq)
    return ", ".join(f"[{one(s)}]" for s in sequences) or NONE


def apply(path, dry_run):
    _, rows = read_lines(path)
    failed = False
    plan = []
    for i, component, action, shortcuts in rows:
        try:
            wanted = [shortcut_to_ints(s) for s in shortcuts]
        except ValueError as e:
            print(f"error: {path}:{i + 1}: {e}", file=sys.stderr)
            failed = True
            continue
        current = normalize(get_keys(component, action))
        if not same(current, wanted):
            plan.append((component, action, current, wanted))

    # Pass 1 drops the keys each action loses, so pass 2 can give a key to
    # another action without a conflict. System Settings saves the same way.
    if not dry_run:
        for component, action, current, wanted in plan:
            kept = [s for s in current if s in wanted]
            if kept != current:
                set_keys(component, action, kept)
    for component, action, current, wanted in plan:
        print(f"{'would set' if dry_run else 'set'}: {component} {action}: "
              f"{show(current)} -> {show(wanted)}")
        if dry_run:
            continue
        set_keys(component, action, wanted)
        now = normalize(get_keys(component, action))
        if not same(now, wanted):
            print(f"error: {component} {action} is {show(now)} after setting it: the action "
                  "isn't registered, or another action already uses the key", file=sys.stderr)
            failed = True
    return failed


def save(path):
    lines, rows = read_lines(path)
    failed = False
    for i, component, action, shortcuts in rows:
        try:
            current = [ints_to_shortcut(s) for s in normalize(get_keys(component, action))]
        except ValueError as e:
            print(f"error: {component} {action}: {e}; line left unchanged", file=sys.stderr)
            failed = True
            continue
        if sorted(current) != sorted(shortcuts):
            print(f"saved: {component} {action}: "
                  f"{' '.join(shortcuts) or NONE} -> {' '.join(current) or NONE}")
            lines[i] = "\t".join([component, action, *(current or [NONE])])
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return failed


def main():
    parser = argparse.ArgumentParser(
        prog="kde-shortcuts.py",
        description="Sync KDE global shortcuts between a prefs file and the running Plasma "
                    "session, over D-Bus.",
        epilog="File format: one action per line, tab-separated: <component> <action> "
               "<shortcut> [<shortcut>...], or 'none' for no shortcut. Shortcuts use Qt's "
               "portable text (Meta+Ctrl+Alt+Shift+Key); a sequence is 'Meta+K, Meta+L'. "
               "Exit codes: 0 done, 1 a line failed, 2 usage error, 3 no Plasma session.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    p_apply = commands.add_parser("apply", help="set the session's shortcuts from FILE")
    p_apply.add_argument("-n", "--dry-run", action="store_true",
                         help="print what would change, and change nothing")
    p_apply.add_argument("file", metavar="FILE")
    p_save = commands.add_parser("save", help="write the session's shortcuts into FILE")
    p_save.add_argument("file", metavar="FILE")
    args = parser.parse_args()

    try:
        check_session()
        failed = apply(args.file, args.dry_run) if args.command == "apply" else save(args.file)
    except NoSession as e:
        print(f"kde-shortcuts: {e}", file=sys.stderr)
        return 3
    except (Failure, OSError) as e:
        print(f"kde-shortcuts: {e}", file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
