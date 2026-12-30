#!/usr/bin/env python3
"""Pick a Steam game, pick a trainer .exe, and both start together."""
import os
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

import live
import steam

SHUTDOWN_TIMEOUT = 60


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trainer Launcher")
        self.resize(680, 300)
        self.options = ""   # launch options currently saved for the game
        self.trainer = ""   # trainer currently selected

        self.game = QComboBox()
        for name, appid in steam.games():
            self.game.addItem(name, appid)
        self.game.setCurrentIndex(-1)
        self.game.setPlaceholderText("Choose a game…")

        self.path = QLineEdit(readOnly=True, placeholderText="No trainer")
        self.browse = QPushButton("Choose…")
        row = QHBoxLayout()
        row.addWidget(self.path)
        row.addWidget(self.browse)

        self.preview = QPlainTextEdit(readOnly=True)
        self.status = QLabel(wordWrap=True)

        form = QFormLayout()
        form.addRow("Game:", self.game)
        form.addRow("Trainer:", row)
        form.addRow("Launch options:", self.preview)

        self.remove = QPushButton("Remove trainer")
        self.copy = QPushButton("Copy")
        self.apply = QPushButton("Apply", default=True)
        buttons = QHBoxLayout()
        buttons.addWidget(self.remove)
        buttons.addStretch()
        buttons.addWidget(self.copy)
        buttons.addWidget(self.apply)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.status)
        layout.addLayout(buttons)

        self.game.currentIndexChanged.connect(self.load_game)
        self.browse.clicked.connect(self.choose)
        self.copy.clicked.connect(self.copy_options)
        self.apply.clicked.connect(lambda: self.save(self.trainer))
        self.remove.clicked.connect(lambda: self.save(""))
        self.refresh()

    def load_game(self):
        self.status.clear()
        try:
            self.options = self.read_options(self.game.currentData())
        except (steam.SteamError, OSError) as e:
            self.options = ""
            self.status.setText(str(e))
        self.trainer = steam.get_trainer(self.options)
        if self.trainer and not os.path.isfile(self.trainer):
            self.status.setText("The saved trainer file no longer exists. Choose another one.")
        self.refresh()

    @staticmethod
    def read_options(appid):
        if steam.steam_running():
            try:
                return live.get_options(appid)  # the file can lag behind a running Steam
            except live.Unavailable:
                pass
        return steam.get_options(appid)

    def refresh(self):
        has_game = self.game.currentIndex() >= 0
        self.path.setText(self.trainer)
        self.path.setToolTip(self.trainer)
        self.preview.setPlainText(
            steam.set_trainer(self.options, self.trainer) if self.trainer else self.options)
        self.browse.setEnabled(has_game)
        self.copy.setEnabled(has_game and bool(self.trainer))
        self.apply.setEnabled(has_game and bool(self.trainer))
        self.remove.setEnabled(bool(steam.get_trainer(self.options)))

    def choose(self):
        start = os.path.dirname(self.trainer)
        if not os.path.isdir(start):
            start = str(Path.home() / "Downloads")
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a trainer", start, "Windows programs (*.exe *.EXE)")
        if path:
            self.select(path)

    def select(self, path):
        try:
            steam.set_trainer(self.options, path)
        except steam.SteamError as e:
            self.status.setText(str(e))
            return
        self.trainer = path
        self.status.setText("Not saved yet. Press Apply.")
        self.refresh()

    def copy_options(self):
        QApplication.clipboard().setText(self.preview.toPlainText())
        self.status.setText("Copied. Paste into the game's Properties → Launch Options in Steam.")

    def save(self, trainer):
        if not steam.steam_running():
            self.write(trainer)
            return
        if self.write_live(trainer):
            return
        if steam.game_running():
            self.status.setText("A game is running. Close it first, or use Copy.")
            return
        answer = QMessageBox.question(
            self, "Restart Steam?",
            "Could not save while Steam is running, so it has to be closed first."
            "\n\nRestart Steam now?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.run_steam("-shutdown")
        except OSError as e:
            self.status.setText(f"Could not close Steam: {e}")
            return
        self.setEnabled(False)
        self.status.setText("Waiting for Steam to close…")
        self.wait_for_exit(trainer, time.monotonic() + SHUTDOWN_TIMEOUT)

    def wait_for_exit(self, trainer, deadline):
        if steam.steam_running():
            if time.monotonic() < deadline:
                QTimer.singleShot(500, lambda: self.wait_for_exit(trainer, deadline))
                return
            self.setEnabled(True)
            self.status.setText("Steam did not close. Nothing was changed.")
            return
        self.setEnabled(True)
        self.write(trainer)
        try:
            self.run_steam()
        except OSError as e:
            self.status.setText(f"{self.status.text()} Could not start Steam again: {e}")

    def write_live(self, trainer):
        """Save through the running Steam. False if that isn't possible."""
        appid = self.game.currentData()
        try:
            live.set_options(appid, steam.set_trainer(live.get_options(appid), trainer))
        except live.Unavailable:
            return False
        except steam.SteamError as e:
            self.status.setText(f"Not saved: {e}")
            return True
        self.saved(trainer)
        return True

    def write(self, trainer):
        appid = self.game.currentData()
        try:
            # Re-read: Steam may have saved newer options when it closed.
            options = steam.set_trainer(steam.get_options(appid), trainer)
            steam.save_options(appid, options)
        except (steam.SteamError, OSError) as e:
            self.status.setText(f"Not saved: {e}")
            return
        self.saved(trainer)

    def saved(self, trainer):
        self.load_game()
        name = self.game.currentText()
        self.status.setText(
            f"Saved. The trainer will start with {name}." if trainer
            else f"Trainer removed from {name}.")

    @staticmethod
    def run_steam(*args):
        subprocess.Popen(["steam", *args], start_new_session=True, cwd=Path.home(),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Trainer Launcher")
    app.setDesktopFileName("trainer-launcher")
    app.setWindowIcon(QIcon.fromTheme("applications-games"))
    try:
        window = Window()
    except (steam.SteamError, OSError) as e:
        QMessageBox.critical(None, "Trainer Launcher", str(e))
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
