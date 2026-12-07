"""SpaceAgency – punkt startowy aplikacji."""
import logging
import tkinter as tk
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def main():
    logging.basicConfig(filename=BASE_DIR / "spaceagency.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    from gui.app import SpaceAgencyApp
    root = tk.Tk()
    SpaceAgencyApp(root, str(BASE_DIR / "data" / "spaceagency.db"))
    root.mainloop()


if __name__ == "__main__":
    main()
