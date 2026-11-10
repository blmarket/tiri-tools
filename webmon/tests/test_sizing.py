import asyncio
import shutil
import subprocess

import pytest

from webmon.sizing import StreamSizes, dimensions


@pytest.mark.parametrize("value", [None, 0, -1, 1001, True, "40", 1.5])
def test_reject_invalid_dimensions(value):
    assert dimensions({"cols": 100, "rows": value}) is None
    assert dimensions({"cols": value, "rows": 40}) is None


@pytest.mark.parametrize("initial_zoom", [None, "watched", "other"])
def test_split_pane_fills_browser_grid(tmp_path, initial_zoom):
    tmux = shutil.which("tmux")
    if tmux is None:
        pytest.skip("tmux is required")
    socket = str(tmp_path / "tmux.sock")

    def command(*args):
        return subprocess.check_output(
            [tmux, "-S", socket, *args], text=True
        ).strip()

    async def view():
        sizes = StreamSizes(tmux, socket, 100)
        watcher = object()
        try:
            await sizes.resize(watcher, watched, session, window, 100, 40)
            assert command("display-message", "-p", "-t", watched,
                           "#{window_zoomed_flag} #{pane_active} #{pane_width}") == "1 1 100"
            await sizes.resize(watcher, watched, session, window, 90, 40)
            assert command("display-message", "-p", "-t", watched,
                           "#{window_zoomed_flag} #{pane_width}") == "1 90"
            # A second browser must not toggle the watched pane back out.
            await sizes.resize(object(), watched, session, window, 90, 40)
            assert command("display-message", "-p", "-t", watched,
                           "#{window_zoomed_flag} #{pane_width}") == "1 90"
        finally:
            await sizes.stop()

    try:
        watched = command("-f", "/dev/null", "new-session", "-d", "-s", "test",
                          "-x", "120", "-y", "40", "-P", "-F", "#{pane_id}")
        other = command("split-window", "-h", "-t", watched, "-P", "-F", "#{pane_id}")
        session, window = command("display-message", "-p", "-t", watched,
                                  "#{session_id} #{window_id}").split()
        if initial_zoom:
            command("resize-pane", "-Z", "-t", watched if initial_zoom == "watched" else other)
        asyncio.run(view())
    finally:
        subprocess.run([tmux, "-S", socket, "kill-server"], capture_output=True)


@pytest.mark.parametrize("initial_zoom", ["none", "watched", "other"])
@pytest.mark.parametrize("exit_path", ["release", "stop", "switch", "manual", "manual-other"])
def test_zoom_lifecycle_conformance(tmp_path, initial_zoom, exit_path):
    from sizing_lifecycle import check_lifecycle

    tmux = shutil.which("tmux")
    if tmux is None:
        pytest.skip("tmux is required")
    socket = str(tmp_path / "tmux.sock")
    subprocess.check_call([tmux, "-S", socket, "-f", "/dev/null", "new-session",
                           "-d", "-s", "fixture", "sleep 300"])
    try:
        check_lifecycle(tmux, socket, initial_zoom, exit_path)
    finally:
        subprocess.run([tmux, "-S", socket, "kill-server"], capture_output=True)
