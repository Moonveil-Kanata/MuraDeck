import os
import asyncio
from datetime import datetime

def clean_env(shell=False):
    env = os.environ.copy()
    if shell:
        env["LD_LIBRARY_PATH"] = ""
    else:
        env.pop("LD_PRELOAD", None)
        env.pop("LD_LIBRARY_PATH", None)
        env.pop("LD_LIBRARY_PATH_ORIG", None)
    return env

async def journalctl_watcher():
    return await asyncio.create_subprocess_exec(
        "/usr/bin/journalctl", "--user", "--follow", "--lines=0", "--output=cat",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env=clean_env(shell=False)
    )

async def run_shell_cmd(cmd: str):
    proc = await asyncio.create_subprocess_shell(
        cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=clean_env(shell=True)
    )
    stdout, stderr = await proc.communicate()
    return proc.returncode, stdout.decode().strip(), stderr.decode().strip()

async def dump_journalctl_txt(lines: int, debug_level: int) -> str:
    out_dir = os.path.expanduser("~/Desktop")
    os.makedirs(out_dir, exist_ok=True)

    file_path = os.path.join(out_dir, "muradeck_debug.txt")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    env = clean_env(shell=False)

    proc_user = await asyncio.create_subprocess_exec(
        "/usr/bin/journalctl", "--user", f"--lines={lines}", "--no-pager", "--output=short-iso",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env
    )
    user_out, user_err = await proc_user.communicate()

    proc_decky = await asyncio.create_subprocess_exec(
        "/usr/bin/journalctl", "-u", "plugin_loader.service", f"--lines={lines}", "--no-pager", "--output=short-iso",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env
    )
    decky_out, _ = await proc_decky.communicate()

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(f"=== MuraDeck Debug Dump | Level {debug_level} ({lines} lines) | {timestamp} ===\n\n")
        f.write("--- [DECKY PLUGIN LOADER LOGS] ---\n")
        f.write(decky_out.decode("utf-8", "ignore") or "(No plugin_loader logs available)\n")
        f.write("\n--- [USER SESSION / GAMESCOPE LOGS] ---\n")
        f.write(user_out.decode("utf-8", "ignore") or user_err.decode("utf-8", "ignore"))

    return file_path