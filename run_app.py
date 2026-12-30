"""Cross-platform local launcher for CIQ Automate."""

from __future__ import annotations

import os
from pathlib import Path
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
import venv
import webbrowser


ROOT = Path(__file__).resolve().parent
ENV_DIR = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
APP_FILE = ROOT / "app.py"


def environment_python() -> Path:
    if os.name == "nt":
        return ENV_DIR / "Scripts" / "python.exe"
    return ENV_DIR / "bin" / "python"


def ensure_environment() -> Path:
    python = environment_python()
    if not python.exists():
        print("Creating the local Python environment…", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV_DIR)
        python = environment_python()

    check = subprocess.run(
        [
            str(python),
            "-c",
            "import openpyxl, pandas, pyxlsb, streamlit",
        ],
        cwd=ROOT,
        check=False,
    )
    if check.returncode != 0:
        print("Installing the app dependencies into .venv…", flush=True)
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "-r",
                str(REQUIREMENTS),
            ],
            cwd=ROOT,
            check=True,
        )
    return python


def choose_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def wait_for_app(process: subprocess.Popen[bytes], url: str) -> bool:
    health_url = url + "/_stcore/health"
    for _ in range(80):
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(health_url, timeout=0.5) as response:
                if response.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.25)
    return False


def main() -> int:
    if not APP_FILE.exists() or not REQUIREMENTS.exists():
        print("The app.py or requirements.txt file is missing from this project folder.")
        return 1

    try:
        python = ensure_environment()
        port = choose_local_port()
        command = [
            str(python),
            "-m",
            "streamlit",
            "run",
            str(APP_FILE),
            "--server.address",
            "127.0.0.1",
            "--server.port",
            str(port),
            "--server.headless",
            "true",
        ]
        process = subprocess.Popen(command, cwd=ROOT)
        url = f"http://127.0.0.1:{port}"
        try:
            if wait_for_app(process, url):
                print(f"CIQ Automate is running locally at {url}", flush=True)
                webbrowser.open(url)
            else:
                print("Streamlit did not become ready. Check the startup output above.")
                if process.poll() is None:
                    process.terminate()
                    process.wait()
                return process.returncode or 1
            return process.wait()
        except KeyboardInterrupt:
            if os.name == "nt":
                process.terminate()
            else:
                process.send_signal(signal.SIGINT)
            process.wait()
            print("\nCIQ Automate stopped.")
            return 0
    except KeyboardInterrupt:
        print("\nCIQ Automate stopped.")
        return 0
    except subprocess.CalledProcessError as exc:
        print(f"App startup failed with exit code {exc.returncode}.")
        return exc.returncode or 1
    except OSError as exc:
        print(f"Could not start the local app: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
