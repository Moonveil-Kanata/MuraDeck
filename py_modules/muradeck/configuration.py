import os
import base64
import asyncio
from .constants import *
from .state import settings
from .utils import dump_journalctl_txt

DEBUG_LINE_MAP = {
    2: 200,
    3: 1000,
    4: 5000,
}

class Configuration:
    async def toggle_logging(self, enable: bool):
        settings.setSetting("logging_enabled", enable)
        settings.commit()
        self._logging_enabled = enable
        self.log(f"[MuraDeck] Logging {'enabled' if enable else 'disabled'}")

    async def get_logging_enabled(self) -> bool:
        return settings.getSetting("logging_enabled", False)

    async def set_debug_level(self, level: int):
        level = max(0, min(4, int(level)))
        settings.setSetting("debug_level", level)
        settings.commit()
        self._debug_level = level

        if level > 0:
            self.log(f"[MuraDeck] Debug level set to {level}")

    async def get_debug_level(self) -> int:
        return settings.getSetting("debug_level", 0)

    async def export_debug_log(self) -> str:
        level = getattr(self, "_debug_level", 2)
        lines = DEBUG_LINE_MAP.get(level, 200)
        try:
            saved_path = await dump_journalctl_txt(lines=lines, debug_level=level)
            self.log(f"[MuraDeck] Exported {lines} journalctl lines to {saved_path}")
            return saved_path
        except Exception as e:
            self.log(f"[MuraDeck] Failed to export debug log: {e}", level="error")
            raise

    async def toggle_enabled(self, enable: bool):
        self.log(f"[MuraDeck] Toggling plugin to {'enabled' if enable else 'disabled'}")
        settings.setSetting("enabled", enable)
        settings.commit()
        self._enabled = enable

        if enable:
            self.profile = "SDR"
            self.current_effect = FX_SDR
            self.last_map_scale = None
            self.last_fade_near = None
            self._last_focused_appid = None

            if self._watch_task is None or self._watch_task.done():
                self._watch_task = asyncio.create_task(self._profile_watcher())
                
            if self._monitor_watch_enabled and (self._monitor_watch_task is None or self._monitor_watch_task.done()):
                self._monitor_watch_task = asyncio.create_task(self._ext_monitor_watcher())

            await self._apply_current_profile()
            if self.current_brightness is not None and self._brightness_enabled:
                await self.brightness_state(self.current_brightness)
        else:
            if self._watch_task and not self._watch_task.done():
                self._watch_task.cancel()
                try:
                    await self._watch_task
                except asyncio.CancelledError:
                    self.log("[MuraDeck] Log watcher cancelled")
                self._watch_task = None

            if self._monitor_watch_task and not self._monitor_watch_task.done():
                self._monitor_watch_task.cancel()
                try:
                    await self._monitor_watch_task
                except asyncio.CancelledError:
                    self.log("[MuraDeck] Monitor watcher cancelled")
                self._monitor_watch_task = None

            self.profile = "SDR"
            self.current_effect = FX_SDR
            self._last_focused_appid = None
            self.current_appid = None
            await self._clear_reshade()

    async def get_enabled(self) -> bool:
        return self._enabled

    async def get_display_mode(self) -> str:
        if not self._enabled:
            return "Disabled"
        if self.profile == "SDR": return "SDR"
        elif self.profile == "HDR10PQ": return "HDR10 PQ"
        else: return "HDR scRGB"
    
    async def get_steam_icon(self, appid: int, icon_hash: str) -> str | None:
        try:
            path = os.path.join(STEAM_ICON_PATH, str(appid), f"{icon_hash}.jpg")
            if not os.path.exists(path):
                return None
            with open(path, "rb") as f:
                encoded = base64.b64encode(f.read()).decode("utf-8")
                return encoded
        except Exception as e:
            print(f"[get_steam_icon] Error: {e}")
            return None

    async def toggle_grain(self, enable: bool):
        if self.profile == "SDR":
            settings.setSetting("grain_enabled_sdr", enable)
            self._grain_enabled_sdr = enable
        else:
            settings.setSetting("grain_enabled_hdr", enable)
            self._grain_enabled_hdr = enable
        settings.commit()
        self._grain_enabled = enable
        self.log(f"[MuraDeck] Grain={'ON' if enable else 'OFF'} in {self.profile}")
        if self._enabled:
            await self._apply_reshade(self.current_effect)

    async def get_grain(self) -> bool:
        return self._grain_enabled

    async def toggle_lgg(self, enable: bool):
        if self.profile == "SDR":
            settings.setSetting("lgg_enabled_sdr", enable)
            self._lgg_enabled_sdr = enable
        else:
            settings.setSetting("lgg_enabled_hdr", enable)
            self._lgg_enabled_hdr = enable
        settings.commit()
        self._lgg_enabled = enable
        self.log(f"[MuraDeck] LGG={'ON' if enable else 'OFF'} in {self.profile}")
        if self._enabled:
            await self._apply_reshade(self.current_effect)

    async def get_lgg(self) -> bool:
        return self._lgg_enabled

    async def set_global_sharpness(self, value: float):
        key = "sharpness_global_external" if self._is_external_display else "sharpness_global_internal"
        settings.setSetting(key, value)
        settings.commit()

    async def get_global_sharpness(self) -> float:
        key = "sharpness_global_external" if self._is_external_display else "sharpness_global_internal"
        return settings.getSetting(key, 0.0)

    async def set_app_sharpness(self, appid: int, value: float):
        key = f"sharpness_app_{appid}_external" if self._is_external_display else f"sharpness_app_{appid}_internal"
        settings.setSetting(key, value)
        settings.commit()

    async def get_app_sharpness(self, appid: int) -> float | None:
        key = f"sharpness_app_{appid}_external" if self._is_external_display else f"sharpness_app_{appid}_internal"
        return settings.getSetting(key, None)
    
    async def set_per_app_enabled(self, appid: int, enabled: bool):
        settings.setSetting(f"sharpness_perapp_enabled_{appid}", enabled)
        settings.commit()

    async def get_per_app_enabled(self, appid: int) -> bool:
        return settings.getSetting(f"sharpness_perapp_enabled_{appid}", False)
    
    async def set_global_cas(self, value: bool):
        key = "cas_enabled_global_external" if self._is_external_display else "cas_enabled_global_internal"
        settings.setSetting(key, value)
        settings.commit()

    async def get_global_cas(self) -> bool:
        key = "cas_enabled_global_external" if self._is_external_display else "cas_enabled_global_internal"
        return settings.getSetting(key, False)
    
    async def set_app_cas(self, appid: int, value: bool):
        key = f"cas_enabled_app_{appid}_external" if self._is_external_display else f"cas_enabled_app_{appid}_internal"
        settings.setSetting(key, value)
        settings.commit()

    async def get_app_cas(self, appid: int) -> float | None:
        key = f"cas_enabled_app_{appid}_external" if self._is_external_display else f"cas_enabled_app_{appid}_internal"
        return settings.getSetting(key, None)

    async def set_cas_perapp_enabled(self, appid: int, enabled: bool):
        settings.setSetting(f"cas_perapp_enabled_{appid}", enabled)
        settings.commit()

    async def get_cas_perapp_enabled(self, appid: int) -> bool:
        return settings.getSetting(f"cas_perapp_enabled_{appid}", False)
    
    async def set_cas(self, value: bool, appid: int | None, per_app: bool):
        if per_app and appid is not None:
            await self.set_app_cas(appid, value)
        else:
            await self.set_global_cas(value)
        self._current_cas = value
        if self._enabled:
            await self._apply_reshade(self.current_effect)

    async def get_cas(self, appid: int | None = None) -> bool:
        if appid is not None and await self.get_cas_perapp_enabled(appid):
            val = await self.get_app_cas(appid)
            if val is not None:
                return val
        return await self.get_global_cas()

    async def toggle_cas_perapp(self, appid: int, enable: bool):
        await self.set_cas_perapp_enabled(appid, enable)
        val = await self.get_cas(appid)
        self._current_cas = val
        if self._enabled:
            await self._apply_reshade(self.current_effect)
    
    async def set_sharpness(self, value: float, appid: int | None, per_app: bool):
        if per_app and appid is not None:
            await self.set_app_sharpness(appid, value)
        else:
            await self.set_global_sharpness(value)
        self._current_sharpness = value
        if self._enabled:
            await self._apply_reshade(self.current_effect)

    async def get_sharpness(self, appid: int | None = None) -> float:
        if appid is not None and await self.get_per_app_enabled(appid):
            v = await self.get_app_sharpness(appid)
            if v is not None:
                return v
        return await self.get_global_sharpness()
    
    async def toggle_sharpness_perapp(self, appid: int, enable: bool):
        await self.set_per_app_enabled(appid, enable)
        value = await self.get_sharpness(appid)
        self._current_sharpness = value
        if self._enabled:
            await self._apply_reshade(self.current_effect)

    async def get_sharpness_perapp_enabled(self, appid: int) -> bool:
        return await self.get_per_app_enabled(appid)

    async def is_external_display(self) -> bool:
        return self._is_external_display

    async def toggle_ext_monitor_watcher(self, enable: bool):
        settings.setSetting("watch_external_monitor", enable)
        settings.commit()
        self._monitor_watch_enabled = enable
        if enable and self._enabled:
            if self._monitor_watch_task is None or self._monitor_watch_task.done():
                self._monitor_watch_task = asyncio.create_task(self._ext_monitor_watcher())
        else:
            if self._monitor_watch_task and not self._monitor_watch_task.done():
                self._monitor_watch_task.cancel()
                try:
                    await self._monitor_watch_task
                except asyncio.CancelledError:
                    self.log("[MuraDeck] External monitor watcher cancelled")
                self._monitor_watch_task = None

    async def get_ext_monitor_watcher(self) -> bool:
        return self._monitor_watch_enabled

    async def get_has_seen_welcome(self) -> bool:
        return settings.getSetting("has_seen_welcome", False)

    async def set_has_seen_welcome(self, seen: bool):
        settings.setSetting("has_seen_welcome", seen)
        settings.commit()