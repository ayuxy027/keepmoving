"""Run a repo command on a Modal CPU container and bring chosen files back.

    uv run --python 3.11 --with modal python learn/cloud.py [--cpu 32] [--get learn/head-memory.json,...]
        [--mount /local/dir] -- python3 bench.py kit

The repo is copied into the container (no .git, .env or caches). --mount adds a local folder at /root/mount.
--get lists repo-relative files to copy back after the command. MODAL_PROFILE picks the account.
"""
import sys
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent.parent


def main():
    args, cpu, get, mount = sys.argv[1:], 16, [], None
    while args and args[0] != "--":
        flag, value, args = args[0], args[1], args[2:]
        if flag == "--cpu":
            cpu = int(value)
        elif flag == "--get":
            get = value.split(",")
        elif flag == "--mount":
            mount = value
    command = args[1:]
    image = modal.Image.debian_slim(python_version="3.11").pip_install("numpy").add_local_dir(
        ROOT, "/root/agentx", ignore=["**/.git", "**/__pycache__", ".env", ".cache", "learn/cases.tmp", "learn/functionBeluga"])
    if mount:
        image = image.add_local_dir(mount, "/root/mount")
    app = modal.App("beluga-cloud")

    @app.function(image=image, cpu=float(cpu), memory=4096 + 512 * cpu, timeout=6 * 3600, serialized=True)
    def run(command, get):
        import subprocess
        done = subprocess.run(command, cwd="/root/agentx", capture_output=True, text=True,
                              env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/local/bin:/usr/bin:/bin"})
        files = {p: (Path("/root/agentx") / p).read_bytes() for p in get if (Path("/root/agentx") / p).exists()}
        return done.returncode, done.stdout + done.stderr, files

    with app.run():
        code, output, files = run.remote(command, get)
    print(output, end="")
    for path, data in files.items():
        (ROOT / path).write_bytes(data)
        print(f"copied back: {path}")
    sys.exit(code)


if __name__ == "__main__":
    main()
