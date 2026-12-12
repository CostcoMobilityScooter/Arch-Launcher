"""Example ARCH plugin: dice and coins.

Plugins are Python files in this folder. ARCH runs them at startup (or on: plugins reload).
Each @command becomes a command you can type, with its own entry in help.

Your function gets `arch` (ARCH itself) and `arg` (whatever was typed after the command).
Handy things on `arch`:
    arch.line("text", "good")      print a line ("good", "err", "info", "dim", "bold" or None)
    arch.toast("Title", "body")    pop-up card
    arch.execute("vol 40")         run any ARCH command
    arch.open_url("https://...")   open a web page
    arch.cfg["my_key"] = 1; arch.save()   remember something
    arch.ui_sound.play("done")     play one of ARCH's sounds

Only add plugins you trust: they can do anything ARCH can.
"""
import random


@command("dice", "roll dice, like 2d6 or d20", "dice [NdM]")
def dice(arch, arg):
    n, _, m = (arg.strip() or "1d6").lower().partition("d")
    try:
        n, m = int(n or 1), int(m or 6)
    except ValueError:
        arch.line("Usage: dice 2d6", "err")
        return
    rolls = [random.randint(1, max(2, m)) for _ in range(max(1, min(n, 100)))]
    arch.line(f"{' + '.join(map(str, rolls))} = {sum(rolls)}" if len(rolls) > 1 else str(rolls[0]), "good")
    arch.ui_sound.play("tab")


@command("coin", "flip a coin")
def coin(arch, arg):
    arch.line(random.choice(["heads", "tails"]), "bold")
