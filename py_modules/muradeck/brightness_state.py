from .constants import *
from .state import settings

class BrightnessState:
    async def brightness_state(self, brightness: int):
        self.current_brightness = brightness
        if not self._enabled:
            return
        if not self._brightness_enabled:
            self.log("[MuraDeck] [Brightness=OFF]")
            await self._apply_static()
            return

        self.log(f"[MuraDeck] [Brightness] {brightness}% (Profile={self.profile})")
        if self.profile == "HDR10PQ":
            for thr, map_s, fade_n in BRIGHTNESS_TABLE_HDR10PQ:
                if brightness > thr:
                    if self.last_map_scale != map_s or self.last_fade_near != fade_n:
                        self.log(f"[MuraDeck] Updating HDR10PQ → Scale={map_s}, Fade={fade_n}")
                        await self._apply_reshade(FX_HDR10PQ, map_scale=map_s, fade_near=fade_n)
                        self.last_map_scale = map_s
                        self.last_fade_near = fade_n
                    break
        elif self.profile == "HDRscRGB":
            for thr, map_s in BRIGHTNESS_TABLE_HDRscRGB:
                if brightness > thr:
                    if self.last_map_scale != map_s:
                        self.log(f"[MuraDeck] Updating HDRscRGB → Scale={map_s}")
                        await self._apply_reshade(FX_HDRscRGB, map_scale=map_s)
                        self.last_map_scale = map_s
                    break
        else:
            for thr, map_s in BRIGHTNESS_TABLE_SDR:
                if brightness > thr:
                    if self.last_map_scale != map_s:
                        self.log(f"[MuraDeck] Updating SDR → Scale={map_s}")
                        await self._apply_reshade(FX_SDR, map_scale=map_s)
                        self.last_map_scale = map_s
                    break

    async def toggle_brightness(self, enable: bool):
        settings.setSetting("brightness_enabled", enable)
        settings.commit()
        self._brightness_enabled = enable
        self.log(f"[MuraDeck] Brightness State {'enabled' if enable else 'disabled'}")
        self.last_map_scale = None
        self.last_fade_near = None
        if self._enabled and self.current_brightness is not None:
            await self.brightness_state(self.current_brightness)

    async def get_brightness_enabled(self) -> bool:
        return self._brightness_enabled