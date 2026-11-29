import os
import asyncio
import shutil
import glob
import decky

from .constants import *
from .state import settings
from .reshade_service import ReshadeService
from .brightness_state import BrightnessState
from .watchers import Watchers
from .configuration import Configuration
from .utils import clean_env

class Plugin(ReshadeService, Watchers, Configuration, BrightnessState):
    def __init__(self):
        self.profile = "SDR"
        self.current_effect = FX_SDR
        self.current_appid: str | None = None

        self.last_map_scale: float | None = None
        self.last_fade_near: float | None = None
        self.current_brightness: int | None = None

        self._enabled = settings.getSetting("enabled", False)
        self._debug_level: int = settings.getSetting("debug_level", 0)
        
        self._watch_task = None
        self._monitor_watch_enabled = settings.getSetting("watch_external_monitor", True)
        self._is_external_display = False
        self._monitor_watch_task = None
        self._use_cas_only = False

        self._grain_enabled_sdr = settings.getSetting("grain_enabled_sdr", True)
        self._lgg_enabled_sdr = settings.getSetting("lgg_enabled_sdr", True)
        self._grain_enabled_hdr = settings.getSetting("grain_enabled_hdr", True)
        self._lgg_enabled_hdr = settings.getSetting("lgg_enabled_hdr", True)

        self._last_game_state: dict[int, bool] = {}
        self._app_profile_cache: dict[int, str] = {}
        self._last_focused_appid: int | None = None

        self._grain_enabled = self._grain_enabled_sdr
        self._lgg_enabled = self._lgg_enabled_sdr

        if self._is_external_display:
            self._current_cas: bool = settings.getSetting("cas_enabled_global_external", True)
            self._current_sharpness: float = settings.getSetting("sharpness_global_external", 0.0)
        else:
            self._current_cas: bool = settings.getSetting("cas_enabled_global_internal", False)
            self._current_sharpness: float = settings.getSetting("sharpness_global_internal", 0.0)

        self._brightness_enabled = settings.getSetting("brightness_enabled", True)

    def log(self, message: str, level: str = "info"):
        if level == "error":
            decky.logger.error(message)
            return

        debug_level = getattr(self, "_debug_level", 0)
        if debug_level <= 0:
            return

        if level == "debug":
            if debug_level >= 2:
                decky.logger.info(f"[DEBUG] {message}")
            return

        if level == "warning":
            decky.logger.warning(message)
        else:
            decky.logger.info(message)

    async def _main(self):
        self.log("[MuraDeck] Started")
        if self._monitor_watch_enabled:
            self._monitor_watch_task = asyncio.create_task(self._ext_monitor_watcher())
        if self._enabled:
            self._watch_task = asyncio.create_task(self._profile_watcher())

    async def resume_from_suspend(self):
        if not self._enabled:
            self.log("[MuraDeck] [Resume] Plugin disabled, skipping resume handler")
            return
        self.log("[MuraDeck] [Resume] Re-applying last known effect after suspend...")
        await self._apply_reshade(self.current_effect)

    async def _set_profile(self, profile: str):
        self.profile = profile
        if profile in ("HDR10PQ", "HDRscRGB"):
            self.current_effect = FX_HDR10PQ if profile == "HDR10PQ" else FX_HDRscRGB
            self._grain_enabled = self._grain_enabled_hdr
            self._lgg_enabled = self._lgg_enabled_hdr
        else:
            self.current_effect = FX_SDR
            self._grain_enabled = self._grain_enabled_sdr
            self._lgg_enabled = self._lgg_enabled_sdr

        self.log(f"[MuraDeck] Profile → {profile}, effect={self.current_effect}")

        if not self._brightness_enabled:
            await self._apply_static()
        elif self.current_brightness is not None:
            await self.brightness_state(self.current_brightness)
        else:
            await self._apply_reshade(self.current_effect)

    async def _apply_current_profile(self):
        await self._set_profile(self.profile)

    async def check_shader_status(self) -> bool:
        shaders_exist = all(os.path.exists(os.path.join(SHADER_DIR, f)) for f in MURA_SHADER_FILES)
        textures_exist = all(os.path.exists(os.path.join(TEXTURE_DIR, f)) for f in MURA_TEXTURE_FILES)
        return shaders_exist and textures_exist

    async def reinstall_shaders(self) -> bool:
        try:
            await self._migration()
            return True
        except Exception as e:
            self.log(f"[MuraDeck] Reinstall failed: {e}", level="error")
            return False

    async def _unload(self):
        self.log("[MuraDeck] Unloading...")

    async def _uninstall(self):
        settings.setSetting("has_seen_welcome", False)
        settings.commit()
        self.log("[MuraDeck] Reset welcome flag on uninstall")

        all_shaders = MURA_SHADER_FILES + [
            "MuraDeck_SDR_temp.fx", "MuraDeck_HDR10PQ_temp.fx", "MuraDeck_HDRscRGB_temp.fx",
        ]
        for fn in all_shaders:
            try: os.remove(os.path.join(SHADER_DIR, fn))
            except Exception: pass

        for fn in MURA_TEXTURE_FILES:
            try: os.remove(os.path.join(TEXTURE_DIR, fn))
            except Exception: pass

        try:
            t = asyncio.create_task(self._clear_reshade())
            await asyncio.wait_for(t, timeout=2.0)
        except Exception as e:
            self.log(f"[MuraDeck] Clear effect failed: {e}", level="error")

    async def _migration(self):
        self.log("[MuraDeck] Migration step")

        active = settings.getSetting("enabled", None)
        if active is None:
            settings.setSetting("enabled", False)
            settings.commit()
            self._enabled = False
        else:
            self._enabled = active

        os.makedirs(SHADER_DIR, exist_ok=True)
        os.makedirs(TEXTURE_DIR, exist_ok=True)

        env = clean_env()
        env["DISPLAY"] = ":0"
        
        for cmd in ["galileo-mura-extractor", "galileo-mura-setup"]:
            try:
                proc = await asyncio.create_subprocess_exec(
                    cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env
                )
                out, err = await proc.communicate()
                if proc.returncode != 0:
                    self.log(f"[MuraDeck] {cmd} FAILED: {err.decode()}", level="error")
            except Exception as e:
                self.log(f"[MuraDeck] Run {cmd} error: {e}", level="error")
                    
        try:
            if green_tmp := glob.glob(os.path.join("/tmp/mura", "*green.png")): shutil.copy(green_tmp[0], os.path.join(TEXTURE_DIR, "green.png"))
            if red_tmp := glob.glob(os.path.join("/tmp/mura", "*red.png")): shutil.copy(red_tmp[0], os.path.join(TEXTURE_DIR, "red.png"))
        except Exception: pass

        try:
            mura_config_dir = os.path.expanduser("~/.config/gamescope/mura")
            for candidate in glob.glob(os.path.join(mura_config_dir, "*")):
                green = glob.glob(os.path.join(candidate, "*green.png"))
                red = glob.glob(os.path.join(candidate, "*red.png"))
                if green and red:
                    shutil.copy(green[0], os.path.join(TEXTURE_DIR, "green.png"))
                    shutil.copy(red[0], os.path.join(TEXTURE_DIR, "red.png"))
                    break
        except Exception: pass

        for fn in MURA_SHADER_FILES:
            src = os.path.join(PLUGIN_SHADERS_DIR, fn)
            dst = os.path.join(SHADER_DIR, fn)
            try:
                shutil.copy(src, dst)
                os.chmod(dst, 0o644)
            except Exception: pass

        if settings.getSetting("has_seen_welcome", None) is None:
            settings.setSetting("has_seen_welcome", False)
            settings.commit()