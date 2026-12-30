#!/usr/bin/env python3
"""extract-source environment manager — single source of truth.

Machine-persistent env at $EXTRACT_SOURCE_HOME (default <skill>/.env — lives and dies
with the skill directory, so deleting the skill removes the env too).

Two flows, never mixed (picked automatically, or forced with --flow):
  uv     — `uv` on PATH: `uv venv` + `uv pip install`
  python — fallback: `python3 -m venv` + `pip install`

Speech installs by platform: macOS arm64 builds FluidAudio's CoreML CLI
(`fluidaudiocli`) for the Apple Neural Engine; other platforms install FunASR
(SenseVoice-Small, Paraformer-zh). Docs always install MinerU 4.x flash/basic
with ModelScope-first model downloads and Python 3.12.

Usage:
  python3 scripts/env.py status
  python3 scripts/env.py install [--stack speech|docs|all] [--flow uv|python] [--python VER] [--with-models]
  python3 scripts/env.py uninstall
  python3 scripts/env.py python   # prints managed interpreter path (empty if absent)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_info import current_platform, is_mac_arm64  # noqa: E402
from procenv import child_env  # noqa: E402

HOME = Path(os.environ.get("EXTRACT_SOURCE_HOME", Path(__file__).resolve().parent.parent / ".env")).expanduser()
VENV = HOME / "venv"
PY = VENV / "bin" / "python"

FUNASR_SPEECH_PKGS = ["funasr", "modelscope", "torch", "torchaudio"]
DOCS_PKGS = ["mineru>=4.0,<5"]
DOCS_PYTHON = "3.12"  # mineru requires >=3.11,<3.15; 3.12 is the recommended pin
MINERU_TIER = "basic"  # flash needs almost no model; basic carries the ~0.8GB OCR/formula/table bundle
MINERU_SOURCE = "modelscope"  # ModelScope first, Hugging Face only on failure
FLUID_REPO = "https://github.com/FluidInference/FluidAudio.git"
FLUID_DIR = HOME / "tools/FluidAudio"
FLUID_BIN = FLUID_DIR / ".build/release/fluidaudiocli"
FLUID_CACHE = Path.home() / "Library/Application Support/FluidAudio/Models"
FLUID_MODELS = ("sensevoice-small", "paraformer-large-zh")

# Written into the venv's site-packages by install: drops site-packages inherited
# from another interpreter (a parent shell exports PYTHONPATH pointing at its own
# venv, which makes this venv import a mismatched pydantic_core).
GUARD = '''"""extract-source guard — see scripts/procenv.py."""
import os
import sys

_VENV = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_keep = []
for _p in sys.path:
    if _p and os.path.isabs(_p) and ("site-packages" in _p or "dist-packages" in _p):
        if not os.path.abspath(_p).startswith(_VENV):
            continue
    _keep.append(_p)
sys.path[:] = _keep
'''
GUARD_BODY = GUARD.split("\n", 1)[1]  # logic after the one-line docstring


def venv_bin(name: str) -> str | None:
    """Prefer the managed venv's bin (scripts never rely on `source activate`)."""
    p = VENV / "bin" / name
    if p.exists():
        return str(p)
    return shutil.which(name)


def have(binary: str) -> bool:
    return venv_bin(binary) is not None


def venv_ok() -> bool:
    return PY.exists()


def guard_files() -> list[Path]:
    return sorted(VENV.glob("lib/python3.*/site-packages/sitecustomize.py"))


def guard_ok() -> bool:
    files = guard_files()
    return bool(files) and all(p.read_text(encoding="utf-8").endswith(GUARD_BODY) for p in files)


def ensure_guard() -> None:
    """Keep foreign site-packages out of this venv (see GUARD / procenv.py)."""
    if not venv_ok():
        return
    for sp in VENV.glob("lib/python3.*/site-packages"):
        target = sp / "sitecustomize.py"
        if not target.exists() or target.read_text(encoding="utf-8") != GUARD:
            target.write_text(GUARD, encoding="utf-8")


def pkg_ok(mod: str) -> bool:
    if not venv_ok():
        return False
    r = subprocess.run([str(PY), "-c", f"import {mod}"], capture_output=True, env=child_env())
    return r.returncode == 0


def pick_flow(forced: str | None) -> str:
    if forced:
        if forced == "uv" and not have("uv"):
            print("MISSING_BACKEND uv", file=sys.stderr)
            raise SystemExit(3)
        return forced
    return "uv" if have("uv") else "python"


def run(cmd: list[str]) -> None:
    print("$", " ".join(cmd), file=sys.stderr)
    r = subprocess.run(cmd, env=child_env())
    if r.returncode != 0:
        raise SystemExit(r.returncode)


def flow_install(pkgs: list[str], flow: str, pyver: str | None) -> None:
    if flow == "uv":
        base = ["uv", "venv", str(VENV)]
        if pyver:
            base += ["--python", pyver]
        if not VENV.exists():
            run(base)
        run(["uv", "pip", "install", "-U", *pkgs, "--python", str(PY)])
    else:
        if not VENV.exists():
            run([sys.executable, "-m", "venv", str(VENV)])
        run([str(PY), "-m", "pip", "install", "--upgrade", "pip"])
        run([str(PY), "-m", "pip", "install", "-U", *pkgs])
    ensure_guard()


def mineru_models_ok() -> bool:
    if not venv_ok():
        return False
    kit = venv_bin("mineru-kit")
    if not kit:
        return False
    r = subprocess.run([kit, "models", "verify", "--tier", MINERU_TIER], capture_output=True, env=child_env())
    return r.returncode == 0


def coreml_models_ok() -> dict[str, bool]:
    return {m: (FLUID_CACHE / m).exists() for m in FLUID_MODELS}


def install_fluid() -> None:
    """Clone + release-build FluidAudio, the ANE ASR CLI."""
    if not FLUID_DIR.exists():
        FLUID_DIR.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--depth", "1", FLUID_REPO, str(FLUID_DIR)])
    if not FLUID_BIN.exists():
        run(["swift", "build", "-c", "release", "--package-path", str(FLUID_DIR)])


def warm_fluid_models() -> None:
    """First transcribe downloads + compiles the CoreML models; feed 1 s of silence."""
    if not FLUID_BIN.exists():
        print("MISSING_BACKEND fluidaudiocli — run: env.py install --stack speech", file=sys.stderr)
        return
    import tempfile

    tmp = Path(tempfile.mkdtemp()) / "silence.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "1", str(tmp)],
        capture_output=True,
        env=child_env(),
    )
    for sub in ("sensevoice-transcribe", "paraformer-transcribe"):
        print(f"$ fluidaudiocli {sub} (warming model cache)", file=sys.stderr)
        subprocess.run([str(FLUID_BIN), sub, str(tmp)], capture_output=True, env=child_env())


def install_mineru_models(tier: str = MINERU_TIER) -> None:
    kit = venv_bin("mineru-kit")
    if not kit:
        print("MISSING_BACKEND mineru-kit — run: env.py install --stack docs", file=sys.stderr)
        raise SystemExit(3)
    env = child_env(MINERU_MODEL_SOURCE=MINERU_SOURCE)
    print(f"$ MINERU_MODEL_SOURCE={MINERU_SOURCE} {kit} models download --tier {tier}", file=sys.stderr)
    r = subprocess.run([kit, "models", "download", "--tier", tier], env=env)
    if r.returncode != 0:
        print("modelscope download failed; retry from Hugging Face:", file=sys.stderr)
        env["MINERU_MODEL_SOURCE"] = "huggingface"
        r = subprocess.run([kit, "models", "download", "--tier", tier], env=env)
        if r.returncode != 0:
            raise SystemExit(r.returncode)
    subprocess.run([kit, "models", "verify", "--tier", tier], env=child_env())


def do_status() -> int:
    platform_name = current_platform()
    mac = is_mac_arm64(platform_name)
    st = {
        "platform": platform_name,
        "home": str(HOME),
        "venv": venv_ok(),
        "managed_python": str(PY) if venv_ok() else None,
        "venv_guard": guard_ok(),
        "ffmpeg": have("ffmpeg"),
        "uv": have("uv"),
        "mineru": pkg_ok("mineru"),
        "mineru_kit": have("mineru-kit"),
        "mineru_models": mineru_models_ok(),
    }
    if mac:
        st.update(
            {
                "speech_backend": "fluidaudiocli",
                "fluidaudiocli": FLUID_BIN.exists() or shutil.which("fluidaudiocli") is not None,
                "fluid_models": coreml_models_ok(),
                "fluid_models_dir": str(FLUID_CACHE),
            }
        )
    else:
        st.update(
            {
                "speech_backend": "funasr",
                "funasr": pkg_ok("funasr"),
            }
        )
    print(json.dumps(st, ensure_ascii=False, indent=2))
    if not st["ffmpeg"]:
        print("MISSING_BACKEND ffmpeg — brew install ffmpeg", file=sys.stderr)
    if not st["uv"]:
        print("MISSING_BACKEND uv — brew install uv", file=sys.stderr)
    if mac and not st["fluidaudiocli"]:
        print("MISSING_BACKEND fluidaudiocli — python3 scripts/env.py install --stack speech", file=sys.stderr)
    if not mac and not st["funasr"]:
        print("MISSING_BACKEND funasr — python3 scripts/env.py install --stack speech", file=sys.stderr)
    return 0


def do_install(stack: str, flow: str | None, pyver: str | None, with_models: bool) -> int:
    platform_name = current_platform()
    mac = is_mac_arm64(platform_name)
    pkgs: list[str] = []
    if stack in ("speech", "all") and not mac:
        pkgs += FUNASR_SPEECH_PKGS
    if stack in ("docs", "all"):
        pkgs += DOCS_PKGS
        # mineru needs >=3.11,<3.15 — pin 3.12 unless the caller overrode it
        pyver = pyver or DOCS_PYTHON
    print(f"platform: {platform_name}, stack: {stack}, venv: {VENV}", file=sys.stderr)
    HOME.mkdir(parents=True, exist_ok=True)
    if pkgs:
        flow = pick_flow(flow)
        print(f"flow: {flow}", file=sys.stderr)
        flow_install(pkgs, flow, pyver)
    else:
        print("macOS arm64 speech uses FluidAudio (swift build); no venv packages to install", file=sys.stderr)
    if stack in ("docs", "all"):
        install_mineru_models()
    if stack in ("speech", "all") and mac:
        install_fluid()
        if with_models:
            warm_fluid_models()
        else:
            print(
                "FluidAudio downloads its CoreML models on first transcribe (~450MB each).\n"
                "Warm them now with: python3 scripts/env.py install --stack speech --with-models",
                file=sys.stderr,
            )
    elif with_models:
        print("--with-models only applies to macOS arm64 speech (FluidAudio)", file=sys.stderr)
    print(
        json.dumps(
            {"ok": True, "platform": platform_name, "python": str(PY) if venv_ok() else None},
            ensure_ascii=False,
        )
    )
    return 0


def do_uninstall() -> int:
    if HOME.exists():
        shutil.rmtree(HOME)
        print(f"removed {HOME}")
    else:
        print(f"nothing at {HOME}")
    return 0


def do_python() -> int:
    if venv_ok():
        print(PY)
    return 0


def main() -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    ip = sub.add_parser("install")
    ip.add_argument("--stack", choices=("speech", "docs", "all"), default="all")
    ip.add_argument("--flow", choices=("uv", "python"))
    ip.add_argument("--python")
    ip.add_argument("--with-models", action="store_true", help="warm FluidAudio CoreML model cache (macOS arm64 speech only)")
    sub.add_parser("uninstall")
    sub.add_parser("python")
    a = p.parse_args()
    return {
        "status": do_status,
        "install": lambda: do_install(a.stack, a.flow, a.python, a.with_models),
        "uninstall": do_uninstall,
        "python": do_python,
    }[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
