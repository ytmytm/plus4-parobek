#!/usr/bin/env python3
"""Exercise BASIC after leaving Directory Browser with and without fastload."""
import importlib.util
import re
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VICE_DIR = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("headless", VICE_DIR / "run-hackjunk-headless.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
cfg = runner.load_rom_env(VICE_DIR / "roms.env")

# Jump to the body of the browser's Q handler. VICE's keybuf sends characters
# to KERNAL, whereas the browser reads the keyboard matrix itself.
browser = (ROOT / "src/db12b.prg").read_bytes()
signature = bytes((0xC9, 0x0D, 0xD0))
matches = [i for i in range(len(browser) - 7)
           if browser[i:i + 3] == signature and browser[i + 4:i + 7] == b"\x8d\x3e\xff"]
assert len(matches) == 1, "browser Q handler not uniquely identified"
quit_body = (browser[0] | browser[1] << 8) + matches[0] - 2 + 4


def screen(port: int) -> str:
    return runner.monitor_query(port, ["screen"], timeout=10)


for option in (1, 2, 3):
    port = runner.free_port()
    command = [
        str(ROOT / "vice/build-hackjunk/src/xplus4"), "-default",
        "+hackjunk6510", "+sound", "-warp", "-console",
        "-kernal", cfg["HOST_KERNAL_STOCK"],
        "-basic", cfg["HOST_BASIC_STOCK"],
        "-dos1551", cfg["DRIVE_1551_STOCK"],
        "-drive8type", "1551", "-drive8truedrive", "-drive9type", "0",
        "-burstcart", "0", "-c1", str(ROOT / "src/bin/parobek-via.bin"),
        "-8", str(VICE_DIR / "smoke-test.d64"), "-keybuf", str(option),
        "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{port}",
    ]
    with (Path("/tmp") / f"parobek-browser-exit-option{option}.log").open("wb") as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    try:
        time.sleep(1)
        if option != 2:
            runner.monitor_query(port, [r"keybuf sys1578\x0d", "x"], timeout=10)
            time.sleep(1)
        assert '"hello"' in screen(port).lower(), f"option {option}: browser did not start"
        runner.monitor_query(port, [f"g ${quit_body:04x}"], timeout=10)
        time.sleep(0.2)

        runner.monitor_query(port, [r"keybuf list\x0d", "x"], timeout=10)
        time.sleep(0.3)
        listed = screen(port).lower()
        assert "10 sys4109" in listed and "ready." in listed, (
            option, "LIST failed", listed)

        runner.monitor_query(port, [r"keybuf print 1+1\x0d", "x"], timeout=10)
        time.sleep(0.3)
        printed = screen(port).lower()
        assert re.search(r"^\*c:[0-9a-f]+\s+2\s*$", printed, re.MULTILINE), (
            option, "PRINT failed", printed)
        assert printed.count("ready.") >= 2, (option, "BASIC did not return", printed)

        if option == 3:
            runner.monitor_query(port, [r'keybuf load"hello",8\x0d', "x"], timeout=10)
            time.sleep(0.4)
            runner.monitor_query(port, [r"keybuf run\x0d", "x"], timeout=10)
            time.sleep(0.4)
            loaded = screen(port).lower()
            assert "hello from parobek sjl test" in loaded, (
                "fastloader stopped working after browser exit", loaded)
        print(f"option {option}: LIST and PRINT after browser exit OK")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
