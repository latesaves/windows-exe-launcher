#!/usr/bin/env python3
"""Pick a Steam game, pick a Windows .exe, and both start together."""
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
        self.setWindowTitle("Windows EXE Launcher")
        self.resize(680, 300)
        self.options = ""   # launch options currently saved for the game
        self.program = ""   # program currently selected

        self.game = QComboBox()
        for name, appid in steam.games():
            self.game.addItem(name, appid)
        self.game.setCurrentIndex(-1)
        self.game.setPlaceholderText("Choose a game…")

        self.path = QLineEdit(readOnly=True, placeholderText="No program")
        self.browse = QPushButton("Choose…")
        row = QHBoxLayout()
        row.addWidget(self.path)
        row.addWidget(self.browse)

        self.preview = QPlainTextEdit(readOnly=True)
        self.status = QLabel(wordWrap=True)

        form = QFormLayout()
        form.addRow("Game:", self.game)
        form.addRow("Program:", row)
        form.addRow("Launch options:", self.preview)

        self.remove = QPushButton("Remove program")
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
        self.apply.clicked.connect(lambda: self.save(self.program))
        self.remove.clicked.connect(lambda: self.save(""))
        self.refresh()

    def load_game(self):
        self.status.clear()
        try:
            self.options = self.read_options(self.game.currentData())
        except (steam.SteamError, OSError) as e:
            self.options = ""
            self.status.setText(str(e))
        self.program = steam.get_program(self.options)
        if self.program and not os.path.isfile(self.program):
            self.status.setText("The saved program file no longer exists. Choose another one.")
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
        self.path.setText(self.program)
        self.path.setToolTip(self.program)
        self.preview.setPlainText(
            steam.set_program(self.options, self.program) if self.program else self.options)
        self.browse.setEnabled(has_game)
        self.copy.setEnabled(has_game and bool(self.program))
        self.apply.setEnabled(has_game and bool(self.program))
        self.remove.setEnabled(bool(steam.get_program(self.options)))

    def choose(self):
        start = os.path.dirname(self.program)
        if not os.path.isdir(start):
            start = str(Path.home() / "Downloads")
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a program", start, "Windows programs (*.exe *.EXE)")
        if path:
            self.select(path)

    def select(self, path):
        try:
            steam.set_program(self.options, path)
        except steam.SteamError as e:
            self.status.setText(str(e))
            return
        self.program = path
        self.status.setText("Not saved yet. Press Apply.")
        self.refresh()

    def copy_options(self):
        QApplication.clipboard().setText(self.preview.toPlainText())
        self.status.setText("Copied. Paste into the game's Properties → Launch Options in Steam.")

    def save(self, program):
        if not steam.steam_running():
            self.write(program)
            return
        if self.write_live(program):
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
        self.wait_for_exit(program, time.monotonic() + SHUTDOWN_TIMEOUT)

    def wait_for_exit(self, program, deadline):
        if steam.steam_running():
            if time.monotonic() < deadline:
                QTimer.singleShot(500, lambda: self.wait_for_exit(program, deadline))
                return
            self.setEnabled(True)
            self.status.setText("Steam did not close. Nothing was changed.")
            return
        self.setEnabled(True)
        self.write(program)
        try:
            self.run_steam()
        except OSError as e:
            self.status.setText(f"{self.status.text()} Could not start Steam again: {e}")

    def write_live(self, program):
        """Save through the running Steam. False if that isn't possible."""
        appid = self.game.currentData()
        try:
            live.set_options(appid, steam.set_program(live.get_options(appid), program))
        except live.Unavailable:
            return False
        except steam.SteamError as e:
            self.status.setText(f"Not saved: {e}")
            return True
        self.saved(program)
        return True

    def write(self, program):
        appid = self.game.currentData()
        try:
            # Re-read: Steam may have saved newer options when it closed.
            options = steam.set_program(steam.get_options(appid), program)
            steam.save_options(appid, options)
        except (steam.SteamError, OSError) as e:
            self.status.setText(f"Not saved: {e}")
            return
        self.saved(program)

    def saved(self, program):
        self.load_game()
        name = self.game.currentText()
        self.status.setText(
            f"Saved. The program will start with {name}." if program
            else f"Program removed from {name}.")

    @staticmethod
    def run_steam(*args):
        subprocess.Popen(["steam", *args], start_new_session=True, cwd=Path.home(),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Windows EXE Launcher")
    app.setDesktopFileName("windows-exe-launcher")
    app.setWindowIcon(QIcon.fromTheme("applications-games"))
    try:
        window = Window()
    except (steam.SteamError, OSError) as e:
        QMessageBox.critical(None, "Windows EXE Launcher", str(e))
        return 1
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
