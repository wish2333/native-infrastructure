#!/usr/bin/env python3
"""Host platform detection shared by transcribe.py, route.py and env.py.

Set EXTRACT_SOURCE_PLATFORM (for example darwin-arm64 or linux-x86_64) to
override detection, which also makes the other branch testable on one host.
"""
from __future__ import annotations

import os
import platform

MAC_ARM64 = "darwin-arm64"


def platform_id(system: str, machine: str) -> str:
    """Pure mapping from uname-style system/machine names to a platform id."""
    s = system.strip().lower()
    m = machine.strip().lower()
    if s == "darwin":
        s = "darwin"
    elif s.startswith("win"):
        s = "windows"
    elif s == "linux":
        s = "linux"
    if m in ("arm64", "aarch64"):
        m = "arm64"
    elif m in ("x86_64", "amd64"):
        m = "x86_64"
    return f"{s}-{m}"


def current_platform(override: str | None = None, env: dict[str, str] | None = None) -> str:
    """Platform id for this host; EXTRACT_SOURCE_PLATFORM wins over detection."""
    if override is None:
        override = (env if env is not None else os.environ).get("EXTRACT_SOURCE_PLATFORM", "")
    if override and override.strip():
        return override.strip().lower()
    return platform_id(platform.system(), platform.machine())


def is_mac_arm64(platform_name: str | None = None) -> bool:
    return (platform_name if platform_name is not None else current_platform()) == MAC_ARM64


def default_engine(platform_name: str | None = None, fluid_available: bool = True) -> str:
    """SenseVoice CoreML/ANE on macOS arm64 with fluidaudiocli, else bcut."""
    return "sensevoice" if is_mac_arm64(platform_name) and fluid_available else "bcut"
