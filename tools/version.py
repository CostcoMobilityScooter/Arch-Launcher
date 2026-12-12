import os, re
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(here, "archlib", "base.py"), encoding="utf-8") as f:
    print(re.search(r'VERSION = "(.+?)"', f.read()).group(1))
