"""python -m sie_fixer

The warmup subcommand stays on a small import path so it does not load the
chat client.
"""

import sys


def _dispatch() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "warmup":
        from sie_fixer.warmup import main

        return main(sys.argv[2:])
    from sie_fixer.cli import main

    return main()


if __name__ == "__main__":
    raise SystemExit(_dispatch())
