"""Real-server lifecycle assertions, shared by pytest and Rust conformance."""
import asyncio
import subprocess
import sys

from webmon.sizing import StreamSizes


def check_lifecycle(tmux, socket, initial_zoom, exit_path):
    def command(*args):
        return subprocess.check_output([tmux, "-S", socket, *args], text=True).strip()

    name = f"zoom-{initial_zoom}-{exit_path}"
    watched = command("new-session", "-d", "-s", name, "-x", "120", "-y", "40",
                      "-P", "-F", "#{pane_id}", "sleep 300")
    other = command("split-window", "-h", "-t", watched, "-P", "-F", "#{pane_id}", "sleep 300")
    session, window = command("display-message", "-p", "-t", watched,
                              "#{session_id} #{window_id}").split()
    original = {"none": None, "watched": watched, "other": other}[initial_zoom]
    if original:
        command("resize-pane", "-Z", "-t", original)

    def state():
        return command("display-message", "-p", "-t", window,
                       "#{window_zoomed_flag} #{pane_id}")

    async def view():
        sizes = StreamSizes(tmux, socket, 100)
        first, second = object(), object()
        try:
            await sizes.resize(first, watched, session, window, 100, 40)
            await sizes.resize(second, watched, session, window, 90, 40)
            assert state() == f"1 {watched}", state()
            await sizes.release(first, watched)
            assert state() == f"1 {watched}", "another browser still owns the zoom"
            if exit_path == "stop":
                await sizes.stop()
            elif exit_path == "switch":
                replacement, replacement_pane = command(
                    "new-window", "-d", "-t", session, "-P", "-F",
                    "#{window_id} #{pane_id}", "sleep 300").split()
                await sizes.release(second, watched)
                await sizes.resize(second, replacement_pane, session, replacement, 90, 40)
            else:
                if exit_path in ("manual", "manual-other"):
                    command("resize-pane", "-Z", "-t", watched)
                    if exit_path == "manual-other":
                        command("resize-pane", "-Z", "-t", other)
                await sizes.release(second, watched)
            if exit_path == "manual-other":
                assert state() == f"1 {other}", state()
            elif exit_path == "manual" or original is None:
                assert state().startswith("0 "), state()
            else:
                assert state() == f"1 {original}", state()
            await sizes.release(first, watched)  # Repeated cleanup is harmless.
        finally:
            await sizes.stop()
            subprocess.run([tmux, "-S", socket, "kill-session", "-t", session],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    asyncio.run(view())


if __name__ == "__main__":
    for initial in ("none", "watched", "other"):
        for exit_path in ("release", "stop", "switch", "manual", "manual-other"):
            check_lifecycle("tmux", sys.argv[1], initial, exit_path)
    print("zoom lifecycle conforms")
