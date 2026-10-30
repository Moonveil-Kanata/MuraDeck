import os
import asyncio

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