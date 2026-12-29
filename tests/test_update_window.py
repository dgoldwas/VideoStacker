"""The update window, the same in every Warm Butter app. The update source here is made up: nothing is downloaded or installed."""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from vs import APP_VERSION, updates
from tests.test_ui import wait, window  # noqa: F401

NEW = updates.AvailableUpdate("2099.1.2.3", "", "https://github.com/x/notes", "Setup.exe", "", 74 * 1048576, None)
CHECK, AVAILABLE, READY = "Check for Updates", "Update available", "Update ready"


class Source:
    """Stands in for GitHub, the browser, and the installer."""

    def __init__(self, monkeypatch, tmp_path):
        self.found, self.download_error, self.installed = None, None, True
        self.checks, self.downloads, self.opened, self.launched, self.notices = 0, 0, [], [], []
        self.answer, self.finish = threading.Event(), threading.Event()
        self.answer.set()
        self.finish.set()
        self.path = tmp_path / "Setup.exe"
        monkeypatch.setattr(updates, "check", self.check)
        monkeypatch.setattr(updates, "download", self.download)
        monkeypatch.setattr(updates, "is_installed", lambda: self.installed)
        monkeypatch.setattr(updates, "launch_installer_after_exit", lambda *args: self.launched.append(args))
        monkeypatch.setattr("PySide6.QtGui.QDesktopServices.openUrl", lambda url: self.opened.append(url.toString()) or True)
        monkeypatch.setattr(QMessageBox, "exec", lambda *_a: pytest.fail("a system message box"))

    def check(self):
        self.checks += 1
        self.answer.wait(10)
        if isinstance(self.found, Exception):
            raise self.found
        return self.found

    def download(self, _update, progress, _cancel):
        self.downloads += 1
        progress(0.45)
        self.finish.wait(10)
        if self.download_error:
            raise self.download_error
        return self.path


@pytest.fixture
def source(window, monkeypatch, tmp_path):  # noqa: F811
    result = Source(monkeypatch, tmp_path)
    monkeypatch.setattr(window, "notify", lambda text, **_k: result.notices.append(text))
    yield result
    result.answer.set()
    result.finish.set()
    assert result.notices == []  # Never a toast.


def look(dialog):
    return dialog.windowTitle(), dialog.heading.accessibleName(), dialog.body.accessibleName(), [item.text() for item in dialog.buttons]


def press(name):
    return lambda dialog: next(item for item in dialog.buttons if item.text() == name).click()


def use(window, start, *steps):  # noqa: F811
    """Run `start`, then answer each message of the update window with a step. Returns what each message said."""
    seen, said = [], []
    start()
    for step in steps:
        wait(lambda: window.updater.dialog is not None and window.updater.dialog.message not in seen, 5)
        dialog = window.updater.dialog
        QApplication.processEvents()
        seen.append(dialog.message)
        said.append(look(dialog))
        step(dialog)
    wait(lambda: window.updater.dialog is None, 5)
    return said


def primary(dialog):
    return [item.text() for item in dialog.buttons if item.property("kind") == "primary"]


def test_up_to_date(window, source):  # noqa: F811
    def act(dialog):
        assert primary(dialog) == [] and dialog.isModal() and dialog.parentWidget() is window
        press("Release notes")(dialog)
        assert dialog.isVisible() and source.opened == [updates.RELEASES_URL]
        press("Close")(dialog)

    said = use(window, window.menu_update.trigger, act)
    assert said == [(CHECK, "Video Stacker is up to date", f"You have Video Stacker {APP_VERSION}.", ["Release notes", "Close"])]
    assert window.menu_update.text() == "Check for Updates…" and window.menu_update.isEnabled() and window.update_link.isHidden()


def test_available_then_later(window, source):  # noqa: F811
    source.found = NEW

    def act(dialog):
        assert primary(dialog) == ["Download and install"]
        press("Release notes")(dialog)
        assert source.opened == [NEW.release_url]
        press("Later")(dialog)

    said = use(window, window.menu_update.trigger, act)
    assert said == [(
        AVAILABLE, "A new version is available",
        f"Video Stacker 2099.1.2.3 is available. You have {APP_VERSION}.\n\n"
        "Download the installer (74 MB) while you keep working. Video Stacker will ask before closing to install it and reopen.",
        ["Release notes", "Later", "Download and install"],
    )]
    assert source.downloads == 0 and window.update_link.text() == "Update to 2099.1.2.3"
    assert use(window, window.update_link.click, press("Later")) == said and source.checks == 1


def test_an_unknown_size_is_left_out(window, source):  # noqa: F811
    source.found = replace(NEW, size=0)
    (_title, _heading, body, _buttons), = use(window, window.menu_update.trigger, press("Later"))
    assert "Download the installer while you keep working." in body


def test_a_portable_copy_is_sent_to_the_download_page(window, source):  # noqa: F811
    source.found, source.installed = NEW, False
    (_title, heading, body, buttons), = use(window, window.menu_update.trigger, press("Open download page"))
    assert heading == "A new version is available" and "portable" in body and "Download the installer" not in body
    assert buttons == ["Release notes", "Later", "Open download page"] and source.opened == [NEW.release_url] and source.downloads == 0


def test_a_failed_check(window, source):  # noqa: F811
    source.found = updates.UpdateError("No connection to GitHub.")
    said = use(window, window.menu_update.trigger, press("Close"))
    assert said == [(CHECK, "Video Stacker couldn't check for updates", "No connection to GitHub. Check your internet connection, then try again.", ["Close"])]
    assert window.menu_update.isEnabled() and window.menu_update.text() == "Check for Updates…"


def test_download_asks_before_closing_and_later_never_installs(window, source):  # noqa: F811
    source.found = NEW
    said = use(window, window.menu_update.trigger, press("Download and install"), press("Later"))
    assert said[1] == (
        READY, "The update is ready",
        "Video Stacker will close, install 2099.1.2.3 and reopen.\n\nWindows will ask for permission.",
        ["Later", "Install now"],
    )
    assert window.isVisible() and window.menu_update.text() == window.update_link.text() == "Install update"
    window.close()
    assert source.launched == []


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Space])
@pytest.mark.parametrize("watched", [False, True])
def test_a_stray_key_cannot_install_when_ready_opens_by_itself(window, source, key, watched):  # noqa: F811
    start_download(window, source)

    def stray(dialog):
        assert primary(dialog) == ["Install now"] and dialog.focusWidget().text() == "Later"
        assert [item.text() for item in dialog.buttons if item.isDefault()] == ["Later"]
        QTest.keyClick(dialog.focusWidget(), key)

    if watched:  # The download window turns into Ready.
        use(window, window.menu_update.trigger, lambda _dialog: source.finish.set(), stray)
    else:
        use(window, source.finish.set, stray)
    assert window.isVisible() and source.launched == []

    def asked_for(dialog):
        assert dialog.focusWidget().text() == "Install now"
        dialog.reject()

    use(window, window.menu_update.trigger, asked_for)


def test_ready_ends_with_the_permission_prompt(window, source, monkeypatch):  # noqa: F811
    monkeypatch.setattr(type(window), "has_videos", True)
    source.found = NEW
    said = use(window, window.menu_update.trigger, press("Download and install"), press("Later"))
    assert said[1][2].endswith("reopen. The chosen videos are not kept.\n\nWindows will ask for permission.")


def test_install_now_hands_over_the_installer(window, source):  # noqa: F811
    source.found = NEW
    use(window, window.menu_update.trigger, press("Download and install"), press("Install now"))
    assert not window.isVisible() and source.launched == [(source.path, "2099.1.2.3")]


def test_a_failed_download_can_be_tried_again(window, source):  # noqa: F811
    source.found, source.download_error = NEW, updates.UpdateError("The disk is full.")
    said = use(window, window.menu_update.trigger, press("Download and install"), press("Close"))
    assert said[1] == (AVAILABLE, "The update couldn't be downloaded", "The disk is full. Free some space, then try again.", ["Close"])
    assert window.menu_update.text() == "Update to 2099.1.2.3" and window.menu_update.isEnabled()


def start_download(window, source):  # noqa: F811
    source.found = NEW
    source.finish.clear()
    use(window, window.menu_update.trigger, press("Download and install"))
    wait(lambda: window.update_link.text() == "Downloading update… 45%", 5)


def test_a_download_can_be_watched_until_it_is_ready(window, source):  # noqa: F811
    start_download(window, source)
    opened = []

    def watch(dialog):
        opened.append(dialog)
        assert dialog.bar.value() == 45 and primary(dialog) == []
        source.finish.set()

    said = use(window, window.menu_update.trigger, watch, lambda dialog: (opened.append(dialog), press("Later")(dialog)))
    assert said[0] == (AVAILABLE, "Downloading the update", "33 MB of 74 MB\n\nYou can keep working.", ["Cancel download", "Close"])
    assert said[1][0] == READY and opened[0] is opened[1]  # The same window went on to the result.
    assert source.downloads == 1 and source.checks == 1


def test_closing_the_download_window_keeps_downloading(window, source):  # noqa: F811
    start_download(window, source)
    use(window, window.update_link.click, lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape))
    assert window.update_link.text() == "Downloading update… 45%"
    assert use(window, source.finish.set, press("Later"))[0][0] == READY


def test_cancel_download(window, source):  # noqa: F811
    start_download(window, source)
    use(window, window.menu_update.trigger, press("Cancel download"))
    assert window.menu_update.text() == "Update to 2099.1.2.3" and window.menu_update.isEnabled()
    source.finish.set()
    QTest.qWait(300)
    assert window.updater.dialog is None and window.updater.pending_setup is None
    assert use(window, window.menu_update.trigger, press("Later"))[0][1] == "A new version is available"


def test_a_slow_check_shows_its_progress_and_then_the_result(window, source):  # noqa: F811
    source.answer.clear()
    opened = []

    def checking(dialog):
        opened.append(dialog)
        assert dialog.bar.maximum() == 0 and primary(dialog) == []  # No known end.
        source.answer.set()

    said = use(window, window.menu_update.trigger, checking, lambda dialog: (opened.append(dialog), press("Close")(dialog)))
    assert said[0] == (CHECK, "Checking for updates…", "", ["Cancel"])
    assert said[1][1] == "Video Stacker is up to date" and opened[0] is opened[1]


def test_cancel_a_slow_check(window, source):  # noqa: F811
    source.answer.clear()
    use(window, window.menu_update.trigger, press("Cancel"))
    assert window.menu_update.text() == "Check for Updates…" and window.menu_update.isEnabled()
    source.answer.set()
    wait(lambda: not window.updater._checking, 5)
    assert window.updater.dialog is None
    assert use(window, window.menu_update.trigger, press("Close"))[0][1] == "Video Stacker is up to date"


def test_a_video_being_made_is_not_stopped_without_asking(window, source, monkeypatch):  # noqa: F811
    source.found, window.is_running, asked = NEW, True, []
    monkeypatch.setattr("vs.window.ask", lambda _parent, title, *_a, **_k: asked.append(title) or "Cancel")
    said = use(window, window.menu_update.trigger, press("Download and install"), press("Install now"))
    window.is_running = False
    assert "A video is still being made." in said[1][2] and asked == ["Stop and close?"]
    assert window.isVisible() and source.launched == []
    window.close()
    assert source.launched == []  # That answer does not count for a later close.


def test_an_installer_that_cannot_start(window, source, monkeypatch):  # noqa: F811
    shown = []
    monkeypatch.setattr(updates, "launch_installer_after_exit", lambda *_a: (_ for _ in ()).throw(PermissionError()))
    monkeypatch.setattr("vs.update_ui.UpdateWindow.exec", lambda dialog: shown.append(look(dialog)))
    source.found = NEW
    use(window, window.menu_update.trigger, press("Download and install"), press("Install now"))
    assert shown == [(READY, "The update couldn't be started", f"Windows didn't allow it.\n\nRun {source.path} to install it.", ["Close"])]


@pytest.mark.parametrize("found", [None, NEW, updates.UpdateError("No connection to GitHub.")])
def test_an_automatic_check_stays_quiet(window, source, monkeypatch, found):  # noqa: F811
    source.found = found
    monkeypatch.setattr(window.updater, "_tell", lambda _message: pytest.fail("a window opened by itself"))
    window.updater.check(manual=False)
    wait(lambda: not window.updater._checking, 5)
    assert window.update_link.text() == ("Update to 2099.1.2.3" if found is NEW else "")
    assert window.toasts.toasts == []


def test_asking_during_an_automatic_check_still_gets_an_answer(window, source):  # noqa: F811
    source.answer.clear()
    window.updater.check(manual=False)
    window.menu_update.trigger()
    assert window.menu_update.text() == "Checking…" and not window.menu_update.isEnabled()
    assert use(window, source.answer.set, press("Close"))[0][1] == "Video Stacker is up to date" and source.checks == 1


def test_a_second_check_brings_the_open_window_forward(window, source):  # noqa: F811
    raised = []

    def act(dialog):
        dialog.raise_ = lambda: raised.append(True)
        window.updater.on_click()
        assert raised == [True] and window.updater.dialog is dialog and source.checks == 1
        dialog.reject()

    use(window, window.menu_update.trigger, act)


@pytest.mark.parametrize("found", [None, NEW])
@pytest.mark.parametrize("way", ["Esc", "close button"])
def test_esc_and_the_close_button_do_nothing_more(window, source, found, way):  # noqa: F811
    source.found = found
    use(window, window.menu_update.trigger, lambda dialog: QTest.keyClick(dialog, Qt.Key.Key_Escape) if way == "Esc" else dialog.close())
    assert source.downloads == 0 and window.isVisible()


def test_keyboard_screen_reader_and_place(window, source):  # noqa: F811
    source.found = NEW

    def act(dialog):
        QApplication.processEvents()
        notes, later, download = dialog.buttons
        assert download.isDefault() and dialog.focusWidget() is download and all(item.height() == 32 for item in dialog.buttons)
        QTest.keyClick(download, Qt.Key.Key_Tab)
        assert dialog.focusWidget() is notes
        spoken = QAccessible.queryAccessibleInterface(dialog)
        assert spoken.text(QAccessible.Text.Description) == dialog.message.body
        offset = dialog.frameGeometry().center() - window.frameGeometry().center()
        work = window.screen().availableGeometry()
        assert abs(offset.x()) <= 1 or dialog.frameGeometry().right() == work.right()
        later.setFocus()
        QTest.keyClick(later, Qt.Key.Key_Return)

    use(window, window.menu_update.trigger, act)
    assert source.downloads == 0


def test_a_closing_app_is_not_held_open_by_an_answer(window, source):  # noqa: F811
    source.answer.clear()
    window.menu_update.trigger()
    window.close()
    source.answer.set()
    wait(lambda: not window.updater._checking, 5)
    assert window.updater.dialog is None
