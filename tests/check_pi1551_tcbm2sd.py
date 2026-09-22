#!/usr/bin/env python3
"""Check assembled PI1551 UI-status classification for TCBM fast loading."""
import re
from pathlib import Path

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]

for variant in ("via", "cpld"):
    labels = {
        name: int(addr, 16)
        for name, addr in re.findall(
            r"^\s*(\w+)\s*=\s*\$([0-9a-f]+)",
            (ROOT / f"src/labels-{variant}.txt").read_text(),
            re.MULTILINE | re.IGNORECASE,
        )
    }
    rom = (ROOT / f"src/bin/parobek-{variant}.bin").read_bytes()

    def classify(status: bytes, stale: bytes = b"") -> tuple[int, int]:
        cpu = MPU()
        cpu.memory[0x8000:0x10000] = rom
        cpu.memory[0x200:0x200 + len(stale)] = stale
        cpu.memory[0xae] = 8  # RAM_FA
        cpu.sp = 0xff
        cpu.stPushWord(0x6fff)
        cpu.pc = labels["pi1551_detect"]
        index = 0

        def return_from_stub() -> None:
            low, high = cpu.stPop(), cpu.stPop()
            cpu.pc = ((high << 8) | low) + 1

        passive = {labels[name] for name in (
            "ROM_CLRCHN", "ROM_LISTEN", "ROM_SECOND", "ROM_CIOUT",
            "ROM_UNLISTEN", "ROM_TALK", "ROM_TKSA", "ROM_UNTLK",
        )}
        for _ in range(30000):
            if cpu.pc == 0x7000:
                return cpu.a, cpu.p & cpu.CARRY
            if cpu.pc in passive:
                return_from_stub()
            elif cpu.pc == labels["ROM_ACPTR"]:
                cpu.a = status[index]
                index += 1
                cpu.memory[0x90] = 0x40 if index == len(status) else 0
                return_from_stub()
            elif cpu.pc == labels["ROM_READST"]:
                cpu.a = cpu.memory[0x90]
                return_from_stub()
            else:
                cpu.step()
        raise AssertionError("PI1551 classification timed out")

    compat = b"73,PI1551 V01.25 (TCBM2SD COMPAT),00,00\r"
    old = b"73,PI1551 V01.24,00,00\r"
    stock = b"73,CBM DOS V2.6 1551,00,00\r"
    assert classify(compat) == (1, 0)
    assert classify(old) == (0, 0)
    assert classify(stock)[1] == 1
    assert classify(old, compat) == (0, 0), "old firmware matched stale status"

print("PI1551 TCBM2SD compatibility detection OK (VIA, CPLD)")
