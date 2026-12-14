"""Start the local, disposable XunHeng demo using Python and Docker Compose."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def compose(*args, capture=False):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        check=True,
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def main():
    compose("version")
    if not (ROOT / ".env").exists():
        subprocess.run(
            [sys.executable, "scripts/init_env.py", "--demo"], cwd=ROOT, check=True
        )

    # Never print the resolved config. It contains the per-installation secrets.
    services = json.loads(compose("config", "--format", "json", capture=True))["services"]
    if str(services["backend"]["environment"]["POWER_DEMO"]) != "1":
        raise SystemExit("Demo mode is off. Use a separate checkout for the demo.")
    ports = services["frontend"]["ports"]
    if len(ports) != 1 or ports[0].get("host_ip") != "127.0.0.1":
        raise SystemExit("The demo must bind to 127.0.0.1. Check POWER_HTTP_BIND.")
    port = int(ports[0]["published"])
    compose("up", "-d", "--build", "--wait", "--wait-timeout", "240")
    compose("exec", "-T", "backend", "python", "manage.py", "seed_demo")
    print(f"Open http://127.0.0.1:{port}/ and select a demo role.")
    print("To stop the demo, run docker compose stop in this folder.")


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError:
        sys.exit("Docker was not found. Install Docker with Compose and start it first.")
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
