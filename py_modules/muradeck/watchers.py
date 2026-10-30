import os
import re
import asyncio
from decky import emit
from .constants import *
from .utils import journalctl_watcher, run_shell_cmd

class Watchers:
    async def on_focus_change(self, appid: int):
        if not self._enabled:
            return

        if appid is None or appid == self._last_focused_appid:
            return

        if self.current_appid is not None and self.profile is not None:
            try:
                prev_appid = int(self.current_appid)
                self._app_profile_cache[prev_appid] = self.profile
                self.log(f"[MuraDeck] Saved profile '{self.profile}' for AppID={prev_appid}")
            except Exception as e:
                self.log(f"[MuraDeck] Save profile cache error: {e}", level="warning")

        self._last_focused_appid = appid
        self.current_appid = str(appid)
        self.log(f"[MuraDeck] Focus changed to AppID={appid}")

        wants_hdr = await self.check_gamescope_hdr()
        
        if not wants_hdr:
            self.log(f"[MuraDeck] Focused AppID={appid} does not want HDR → Enforcing SDR")
            self._app_profile_cache[appid] = "SDR"
            await self._set_profile("SDR")
        else:
            saved_profile = self._app_profile_cache.get(appid)
            if saved_profile and saved_profile != "SDR":
                self.log(f"[MuraDeck] Restoring profile '{saved_profile}' for AppID={appid}")
                await self._set_profile(saved_profile)
            else:
                self.log(f"[MuraDeck] AppID={appid} wants HDR, applying HDR10PQ default")
                await self._set_profile("HDR10PQ")

        self._current_cas = await self.get_cas(appid)
        self._current_sharpness = await self.get_sharpness(appid)
        
        await self._apply_reshade(self.current_effect)
        await emit("profile_changed", self.profile)
        
    async def on_game_state_update(self, appid: int, running: bool):
        if not self._enabled and not self._use_cas_only:
            return

        last_state = self._last_game_state.get(appid)
        if last_state == running:
            return
        self._last_game_state[appid] = running

        if running:
            self.current_appid = str(appid)
            self.log(f"[MuraDeck] Game started: {appid}")
            wants_hdr = await self.check_gamescope_hdr()
            if not wants_hdr:
                self.log(f"[MuraDeck] Gamescope isn't HDR → SDR profile")
                self._app_profile_cache[appid] = "SDR"
                await self._set_profile("SDR")

            sharp = await self.get_sharpness(appid)
            cas = await self.get_cas(appid)
            self._current_sharpness = sharp
            self._current_cas = cas

            if self._use_cas_only:
                await self._update_reshade(FX_CAS)
                await self._set_reshade(FX_CAS)
            else:
                await self._apply_current_profile()
                await self._update_reshade(self.current_effect)
                await self._set_reshade(self.current_effect)
        else:
            if appid in self._app_profile_cache:
                del self._app_profile_cache[appid]
            self.log(f"[MuraDeck] Game closed: {appid}")
            self.current_appid = None
            self._current_sharpness = 0.0
            self._current_cas = False
            await self._set_profile("SDR")
            await self._update_reshade(self.current_effect)
            await self._set_reshade(self.current_effect)

        await emit("profile_changed", self.profile)

    async def _profile_watcher(self):
        self.log("[MuraDeck] Starting journal watcher...")
        re_hdr10 = re.compile(r"VK_COLOR_SPACE_HDR10_ST2084_EXT|mode=hdr10-pq", re.IGNORECASE)
        re_scrgb = re.compile(r"VK_COLOR_SPACE_EXTENDED_SRGB_LINEAR_EXT|mode=linear-scrgb", re.IGNORECASE)
        re_sdr = re.compile(r"VK_COLOR_SPACE_SRGB_NONLINEAR_KHR|mode=sdr-8-bit", re.IGNORECASE)

        proc = None
        try:
            proc = await journalctl_watcher()
            self.log(f"[MuraDeck] journalctl started (PID: {proc.pid})")

            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                
                if not self._enabled:
                    await asyncio.sleep(0.5)
                    continue

                text = line.decode("utf-8", "ignore").strip()
                if "[MuraDeck] Journal event:" in text:
                    continue

                profile = None
                if re_hdr10.search(text): profile = "HDR10PQ"
                elif re_scrgb.search(text): profile = "HDRscRGB"
                elif re_sdr.search(text): profile = "SDR"

                if profile is None or profile == self.profile:
                    continue

                if profile in ("HDR10PQ", "HDRscRGB"):
                    wants_hdr = await self.check_gamescope_hdr()
                    if not wants_hdr:
                        self.log(f"[MuraDeck] Ignored HDR log event ({profile}) because focused app doesn't want HDR")
                        continue

                self.log(f"[MuraDeck] Colourspace event: {profile} | {text[:300]}")
                try:
                    await self._set_profile(profile)
                    if self.current_appid and self.current_appid.isdigit():
                        self._app_profile_cache[int(self.current_appid)] = profile
                    await emit("profile_changed", profile)
                except Exception as e:
                    self.log(f"[MuraDeck] Failed to apply profile: {profile} | {e}", level="error")

        except asyncio.CancelledError:
            self.log("[MuraDeck] Watcher cancelled")
            raise
        finally:
            if proc is not None and proc.returncode is None:
                proc.terminate()
                await proc.wait()

    async def check_gamescope_hdr(self) -> bool:
        code, out, err = await run_shell_cmd('export DISPLAY=:0 && xprop -root GAMESCOPE_COLOR_APP_WANTS_HDR_FEEDBACK')
        if code == 0:
            match = re.search(r"GAMESCOPE_COLOR_APP_WANTS_HDR_FEEDBACK\(CARDINAL\) = (\d+)", out)
            if match:
                return int(match.group(1)) == 1
        return False

    async def _ext_monitor_watcher(self):
        self.log("[MuraDeck] Starting external monitor journal watcher...")
        re_connector = re.compile(r"selecting connector\s+([A-Za-z0-9._-]+)", re.IGNORECASE)

        proc = None
        try:
            proc = await journalctl_watcher()
            self.log(f"[MuraDeck] External monitor journal started (PID: {proc.pid})")

            while True:
                line = await proc.stdout.readline()
                if not line:
                    break

                if not self._enabled:
                    await asyncio.sleep(0.5)
                    continue

                text = line.decode("utf-8", "ignore").strip()

                match = re_connector.search(text)
                if not match:
                    continue

                connector = match.group(1)
                external = connector.lower() != "edp-1"

                if external == self._is_external_display:
                    continue

                try:
                    self._is_external_display = external
                    await emit("monitor_changed", external)

                    if external:
                        if self._last_focused_appid:
                            self._current_cas = await self.get_cas(self._last_focused_appid)
                            self._current_sharpness = await self.get_sharpness(self._last_focused_appid)
                        
                        if self._monitor_watch_enabled:
                            self._use_cas_only = True
                            if self._watch_task is None or self._watch_task.done():
                                self._watch_task = asyncio.create_task(self._profile_watcher())
                            await self._update_reshade(FX_CAS)
                            await self._set_reshade(FX_CAS)
                        else:
                            self._use_cas_only = False
                            await self.toggle_enabled(True)
                    else:
                        self._use_cas_only = False
                        if self._last_focused_appid:
                            self._current_cas = await self.get_cas(self._last_focused_appid)
                            self._current_sharpness = await self.get_sharpness(self._last_focused_appid)
                        
                        if self._monitor_watch_enabled:
                            if self._watch_task is None or self._watch_task.done():
                                self._watch_task = asyncio.create_task(self._profile_watcher())
                            await self._apply_current_profile()
                            await self._update_reshade(self.current_effect)
                            await self._set_reshade(self.current_effect)
                        else:
                            await self.toggle_enabled(True)
                except Exception as e:
                    self.log(f"[Monitor] Failed to apply monitor state for {connector}: {e}", level="error")

        except asyncio.CancelledError:
            pass
        finally:
            if proc is not None and proc.returncode is None:
                proc.terminate()
                await proc.wait()