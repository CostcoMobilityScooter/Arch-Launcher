"""Prints ARCH's version, or sets it everywhere it's written:  python tools/version.py [13.3]"""
import os
import re
import sys

here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def change(name, *rules):
    path = os.path.join(here, *name.split("/"))
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    for pattern, new in rules:
        text, n = re.subn(pattern, new, text)
        if not n:
            sys.exit(f"{name}: couldn't find where the version goes ({pattern})")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


with open(os.path.join(here, "archlib", "base.py"), encoding="utf-8") as f:
    now = re.search(r'VERSION = "(.+?)"', f.read()).group(1)
if len(sys.argv) < 2:
    print(now)
else:
    new = sys.argv[1]
    if not re.fullmatch(r"\d+(\.\d+){1,2}", new):
        sys.exit("a version looks like 13.3 or 13.3.1")
    old = re.escape(now)
    change("archlib/base.py", (rf'(?m)^VERSION = "{old}"', f'VERSION = "{new}"'))
    change("README.txt", (rf"\AARCH {old}", f"ARCH {new}"))
    change("docs/index.html", (r"download/v[\d.]+/ARCH-Setup-[\d.]+\.exe", f"download/v{new}/ARCH-Setup-{new}.exe"),
           (r"ARCH-Setup-\d[\d.]*\.exe", f"ARCH-Setup-{new}.exe"), (r"\bARCH \d+(\.\d+)+", f"ARCH {new}"))
    print(new)