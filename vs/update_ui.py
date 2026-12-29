"""Checks for updates at startup and every six hours, and installs one on request.

Everything a person asks about updates is answered in the update window. A check the app makes by itself only
changes the Help menu's item and the status bar's link.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices

from . import APP_VERSION, DISPLAY_NAME, updates
from .update_window import UpdateMessage, UpdateWindow

if TYPE_CHECKING:
    from .window import MainWindow

CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000
FIRST_CHECK_DELAY_MS = 5000
CHECKING_DELAY_MS = 500  # A quicker check goes straight to its result.
MB = 1048576
CHECK_TITLE, AVAILABLE_TITLE, READY_TITLE = "Check for Updates", "Update available", "Update ready"


def with_advice(reason: str) -> str:
    """The reason something failed, followed by what to do unless it already says."""
    if "try again" in reason.lower():
        return reason
    if reason.startswith("No connection"):
        return f"{reason} Check your internet connection, then try again."
    if "disk is full" in reason:
        return f"{reason} Free some space, then try again."
    return f"{reason} Try again later."


class UpdateController(QObject):
    # Emitted from worker threads; Qt delivers them on the UI thread.
    _checked = Signal(object)
    _check_failed = Signal(str)
    _progress = Signal(object, float)
    _downloaded = Signal(object, object)
    _download_failed = Signal(object, str)

    def __init__(self, window: MainWindow, action: QAction, automatic: bool):
        super().__init__(window)
        self.window = window
        self.action = action
        self.available: updates.AvailableUpdate | None = None
        self.pending_setup: Path | None = None
        self.dialog: UpdateWindow | None = None
        self._install_on_close = False  # A downloaded update is installed only after a yes.
        self._checking = False
        self._asked = False  # Someone is waiting for the running check's answer.
        self._downloading: float | None = None
        self._closing = False
        self._cancel = threading.Event()  # Stops the download.

        self._checked.connect(self._on_checked)
        self._check_failed.connect(self._on_check_failed)
        self._progress.connect(self._on_progress)
        self._downloaded.connect(self._on_downloaded)
        self._download_failed.connect(self._on_download_failed)
        action.triggered.connect(self.on_click)

        self._slow = QTimer(self)
        self._slow.setSingleShot(True)
        self._slow.setInterval(CHECKING_DELAY_MS)
        self._slow.timeout.connect(self._show_checking)
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_INTERVAL_MS)
        self._timer.timeout.connect(lambda: self.check(manual=False))
        if automatic:
            # Let the window open first; the check is one small request.
            QTimer.singleShot(FIRST_CHECK_DELAY_MS, self, lambda: self.check(manual=False))
            self._timer.start()
        self.show_state()

    # ---------------------------------------------------------------- state

    def show_state(self) -> None:
        """Bring the menu item and the status bar's link in step with what is going on."""
        text, news, tip = "Check for Updates…", True, f"{DISPLAY_NAME} {APP_VERSION}: check for updates"
        if self.pending_setup is not None:
            text, tip = "Install update", f"{DISPLAY_NAME} {self.available.version} is downloaded. Click to install it."
        elif self._downloading is not None:
            text = tip = f"Downloading update… {self._downloading:.0%}"
        elif self._checking and self._asked:
            text, news = "Checking…", False
        elif self.available is not None:
            text = f"Update to {self.available.version}"
            tip = f"{DISPLAY_NAME} {self.available.version} is available (you have {APP_VERSION})."
        else:
            news = False
        self.action.setText(text)
        self.action.setToolTip(tip)
        self.action.setEnabled(text != "Checking…")
        self.window.show_update(text if news else "")

    def report_last_result(self) -> None:
        """Say how the update that closed the previous session went."""
        result = updates.take_last_result()
        if not result:
            return
        if result.lower().startswith("failed"):
            self.window.notify(f"The last update didn't install. {updates.describe_failure(result)} Try Help → Check for Updates.", warning=True)
        elif result.lower().startswith("installed"):
            self.window.notify(f"Updated to {DISPLAY_NAME} {APP_VERSION}.")

    def _tell(self, message: UpdateMessage) -> None:
        """Show this in the update window, changing the one that is open. There is only ever one."""
        if self._closing:
            return
        if self.dialog is not None:
            self.dialog.show_message(message)
            return
        self.dialog = UpdateWindow(message, self.window)
        self.dialog.about_to_act.connect(self._forget_dialog)
        self.dialog.show()

    def _forget_dialog(self) -> None:
        # Before a button does its work, so that it can show the next message.
        self.dialog.deleteLater()
        self.dialog = None

    def shutdown(self) -> None:
        self._closing = True
        self._cancel.set()
        self._slow.stop()
        self._timer.stop()
        if self.dialog is not None:
            self.dialog.close()

    def _run(self, work) -> None:
        def guarded() -> None:
            try:
                work()
            except RuntimeError:
                pass  # The window closed while the thread ran.

        threading.Thread(target=guarded, name="Video Stacker update", daemon=True).start()

    # ---------------------------------------------------------------- checking

    def on_click(self) -> None:
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
        elif self.pending_setup is not None:
            self._offer_install()
        elif self._downloading is not None:
            self._show_download()
        elif self.available is not None:
            self.install()
        else:
            self.check(manual=True)

    def check(self, manual: bool) -> None:
        if self._downloading is not None or self.pending_setup is not None:
            return
        if manual:
            self._asked = True  # A check already running then answers in the window too.
            self._slow.start()
        if not self._checking:
            self._checking = True

            def work() -> None:
                try:
                    found = updates.check()
                except updates.UpdateError as error:
                    self._check_failed.emit(str(error))
                else:
                    self._checked.emit(found)

            self._run(work)
        self.show_state()

    def _show_checking(self) -> None:
        if self._checking and self._asked:
            self._tell(UpdateMessage(CHECK_TITLE, "Checking for updates…", dismiss="Cancel", on_dismiss=self._cancel_check, progress=-1))

    def _cancel_check(self) -> None:
        """Stop waiting. The small request ends by itself, as quietly as an automatic check."""
        self._asked = False
        self.show_state()

    def _check_done(self) -> bool:
        asked, self._asked, self._checking = self._asked, False, False
        self._slow.stop()
        return asked

    def _on_checked(self, found: updates.AvailableUpdate | None) -> None:
        asked = self._check_done()
        self.available = found
        self.show_state()
        if asked and found is not None:
            self.install()
        elif asked:
            self._tell(UpdateMessage(CHECK_TITLE, f"{DISPLAY_NAME} is up to date", f"You have {DISPLAY_NAME} {APP_VERSION}.", notes_url=updates.RELEASES_URL))

    def _on_check_failed(self, message: str) -> None:
        # Automatic checks fail quietly when offline and try again later.
        asked = self._check_done()
        self.show_state()
        if asked:
            self._tell(UpdateMessage(CHECK_TITLE, f"{DISPLAY_NAME} couldn't check for updates", with_advice(message)))

    # ---------------------------------------------------------------- installing

    def install(self) -> None:
        """Offer the update that was found."""
        update = self.available
        if update is None or self._downloading is not None:
            return
        versions = f"{DISPLAY_NAME} {update.version} is available. You have {APP_VERSION}."
        if updates.is_installed():
            size = f" ({update.size / MB:,.0f} MB)" if update.size else ""
            how = f"Download the installer{size} while you keep working. {DISPLAY_NAME} will ask before closing to install it and reopen."
            action, act = "Download and install", lambda: self._download(update)
        else:
            how = "This copy is portable, so it can't update itself. You can get the new version from its download page."
            action, act = "Open download page", lambda: QDesktopServices.openUrl(QUrl(update.release_url))
        self._tell(UpdateMessage(
            AVAILABLE_TITLE, "A new version is available", f"{versions}\n\n{how}",
            dismiss="Later", action=action, on_action=act, notes_url=update.release_url,
        ))

    def _download(self, update: updates.AvailableUpdate) -> None:
        self.available = update  # A check in the meantime may have found something else.
        self._downloading = 0.0
        self._cancel = cancel = threading.Event()
        self.show_state()

        def work() -> None:
            try:
                path = updates.download(update, lambda done: self._progress.emit(cancel, done), cancel)
            except updates.UpdateError as error:
                self._download_failed.emit(cancel, str(error))
            else:
                self._downloaded.emit(cancel, path)

        self._run(work)

    def _download_message(self) -> UpdateMessage:
        done, size = self._downloading or 0.0, self.available.size / MB
        amount = f"{done * size:,.0f} MB of {size:,.0f} MB" if size else f"{done:.0%}"
        return UpdateMessage(
            AVAILABLE_TITLE, "Downloading the update", f"{amount}\n\nYou can keep working.",
            other="Cancel download", on_other=self._cancel_download, progress=done,
        )

    def _show_download(self) -> None:
        self._tell(self._download_message())

    def _cancel_download(self) -> None:
        self._cancel.set()
        self._downloading = None
        self.show_state()

    # A canceled download may still report once more; `cancel` tells it from a later one.

    def _on_progress(self, cancel: threading.Event, fraction: float) -> None:
        if cancel.is_set() or self._downloading is None:
            return
        self._downloading = fraction
        self.show_state()
        if self.dialog is not None and self.dialog.bar is not None:
            self.dialog.set_progress(fraction, self._download_message().body)

    def _on_download_failed(self, cancel: threading.Event, message: str) -> None:
        if cancel.is_set():
            return
        self._downloading = None
        self.show_state()
        self._tell(UpdateMessage(AVAILABLE_TITLE, "The update couldn't be downloaded", with_advice(message)))

    def _on_downloaded(self, cancel: threading.Event, path: Path) -> None:
        if cancel.is_set():
            return
        self._downloading = None
        self.pending_setup = path
        self.show_state()
        self._offer_install(unasked=True)  # A stray Enter while typing must not close the app.

    def _offer_install(self, unasked: bool = False) -> None:
        body = f"{DISPLAY_NAME} will close, install {self.available.version} and reopen."
        if self.window.is_running:
            body += " A video is still being made. Choose Later to let it finish, then Help → Install update."
        elif self.window.has_videos:
            body += " The chosen videos are not kept."
        self._tell(UpdateMessage(
            READY_TITLE, "The update is ready", f"{body}\n\nWindows will ask for permission.",
            dismiss="Later", action="Install now", on_action=self._install_now, unasked=unasked,
        ))

    def _install_now(self) -> None:
        # The window's closeEvent hands the installer to the helper. It asks about a video being made
        # and unsaved Preferences changes first, and stays open if the answer is Cancel.
        self._install_on_close = True
        if not self.window.close():
            self._install_on_close = False

    def launch_pending(self) -> None:
        """Called as the window closes: start the helper that installs a downloaded update."""
        if not self._install_on_close or self.pending_setup is None or self.available is None:
            return
        try:
            updates.launch_installer_after_exit(self.pending_setup, self.available.version)
        except OSError as error:
            UpdateWindow(UpdateMessage(READY_TITLE, "The update couldn't be started", f"{updates.describe(error)}\n\nRun {self.pending_setup} to install it."), self.window).exec()
