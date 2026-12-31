"""Start here: opens the window. With arguments it does the same as python -m autoplay.

    python main.py                      the window
    python main.py tos --team           any other command, see README.md
"""
import sys

from autoplay.__main__ import main

if __name__ == "__main__":
    main(sys.argv[1:] or ["gui"])
