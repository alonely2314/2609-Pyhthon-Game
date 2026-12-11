"""Doodle Quest - entry point.

    python main.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from game.app import App                      # noqa: E402
from game.scenes.title import LoadingScene    # noqa: E402


def main():
    app = App()
    app.main(LoadingScene(app))


if __name__ == "__main__":
    main()
