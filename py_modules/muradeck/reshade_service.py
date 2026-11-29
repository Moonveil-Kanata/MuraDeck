import os
import shutil
from .constants import *
from .utils import run_shell_cmd

class ReshadeService:
    async def _update_reshade(self, fx_name: str, map_scale: float | None = None, fade_near: float | None = None):
        if self._use_cas_only:
            fx_name = FX_CAS
        
        path = os.path.join(FX_DIR, fx_name)
        if not os.path.isfile(path):
            self.log(f"[MuraDeck] FX file not found: {path}", level="error")
            return

        is_sdr = (fx_name == FX_SDR)
        is_hdrscrgb = (fx_name == FX_HDRscRGB)
        
        if is_hdrscrgb:
            grain_value = 0.1 if self._grain_enabled else 0.0
            lgg_lift_value = 0.99992 if self._lgg_enabled else 1.0
            lgg_gamma_value = 0.75 if self._lgg_enabled else 1.0
        elif is_sdr:
            grain_value = 0.01 if self._grain_enabled else 0.0
            lgg_lift_value = 0.95 if self._lgg_enabled else 1.0
            lgg_gamma_value = 0.98 if self._lgg_enabled else 1.0
        else:
            lgg_lift_value = "float3(1.0, 0.99, 1.0)" if self._lgg_enabled else 1.0
            lgg_gamma_value = 1.0
            grain_value = 0.01 if self._grain_enabled else 0.0

        cas_enabled = 1.0 if self._current_cas else 0.0
        sharpness = self._current_sharpness

        with open(path, "r") as f:
            lines = f.readlines()

        out = []
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            if cas_enabled is not None and "uniform float CAS_Enabled" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float CAS_Enabled <\n', '\tui_label = "Turn On/Off CAS";\n', '\tui_tooltip = "0 := disable, to 1 := enable.";\n', '\tui_min = 0.0; ui_max = 1.0;\n', '\tui_step = 1.0;\n', f'> = {cas_enabled};\n'])
                continue

            if sharpness is not None and "uniform float Sharpness" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float Sharpness <\n', '\tui_type = "drag";\n', '\tui_label = "Sharpening strength";\n', '\tui_tooltip = "0 := no sharpening, to 1 := full sharpening.";\n', '\tui_min = 0.0; ui_max = 1.0;\n', f'> = {sharpness};\n'])
                continue

            if map_scale is not None and "uniform float MuraMapScale" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float MuraMapScale < __UNIFORM_SLIDER_FLOAT1\n', '\tui_min = 0.0; ui_max = 5;\n', '\tui_label = "Mura Correction Strength";\n', '\tui_tooltip = "Controls how aggressive mura map.";\n', f'> = {map_scale};\n'])
                continue

            if fade_near is not None and "uniform float MuraFadeNearWhite" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float MuraFadeNearWhite < __UNIFORM_SLIDER_FLOAT1\n', '\tui_min = 0.1; ui_max = 20;\n', '\tui_label = "Mura Fade Near White";\n', '\tui_tooltip = "Controls how fast mura fix fades out to bright pixel.";\n', f'> = {fade_near};\n'])
                continue

            if "uniform float Intensity" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float Intensity < __UNIFORM_SLIDER_FLOAT1\n', '\tui_min = 0.0; ui_max = 1.0;\n', '\tui_label = "Grain Intensity";\n', '\tui_tooltip = "How visible the grain is.";\n', f'> = {grain_value};\n'])
                continue

            if "uniform float3 RGB_Lift" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float3 RGB_Lift < __UNIFORM_SLIDER_FLOAT3\n', '\tui_min = 0.0; ui_max = 2.0;\n', '\tui_label = "RGB Lift";\n', '\tui_tooltip = "Adjust shadows.";\n', f'> = {lgg_lift_value};\n'])
                continue

            if "uniform float3 RGB_Gamma" in stripped:
                while i < len(lines) and ">" not in lines[i]: i += 1
                i += 1
                out.extend(['uniform float3 RGB_Gamma < __UNIFORM_SLIDER_FLOAT3\n', '\tui_min = 0.1; ui_max = 3.0;\n', '\tui_label = "RGB Gamma";\n', '\tui_tooltip = "Adjust midtones.";\n', f'> = {lgg_gamma_value};\n'])
                continue

            out.append(line)
            i += 1

        with open(path, "w") as f:
            f.writelines(out)

        temp_path = path.replace(".fx", "_temp.fx")
        try: shutil.copy(path, temp_path)
        except Exception as e: self.log(f"[MuraDeck] Temp effect failed: {e}", level="error")

    async def _clear_reshade(self):
        cmd = 'export DISPLAY=:1 && xprop -root -f GAMESCOPE_RESHADE_EFFECT 8u -set GAMESCOPE_RESHADE_EFFECT None'
        code, out, err = await run_shell_cmd(cmd)
        if code != 0:
            self.log(f"[MuraDeck] Clear effect failed: {err}", level="error")

    async def direct_reshade(self):
        effect_name = self.current_effect or FX_SDR
        cmd = f'export DISPLAY=:1 && xprop -root -f GAMESCOPE_RESHADE_EFFECT 8u -set GAMESCOPE_RESHADE_EFFECT {effect_name}'
        code, out, err = await run_shell_cmd(cmd)
        if code != 0:
            self.log(f"[MuraDeck] DirectFX error: {err}", level="error")

    async def _set_reshade(self, effect_name: str):
        if self._use_cas_only:
            effect_name = FX_CAS

        temp = effect_name.replace(".fx", "_temp.fx")
        cmd = (
            f'export DISPLAY=:1 && '
            f'xprop -root -f GAMESCOPE_RESHADE_EFFECT 8u -set GAMESCOPE_RESHADE_EFFECT {temp} && '
            'sleep 0.5 && '
            f'xprop -root -f GAMESCOPE_RESHADE_EFFECT 8u -set GAMESCOPE_RESHADE_EFFECT {effect_name}'
        )
        code, out, err = await run_shell_cmd(cmd)
        if code != 0:
            self.log(f"[MuraDeck] Set effect failed: {err}", level="error")
        else:
            self.log(f"[MuraDeck] Set effect OK → {effect_name} (temp={temp})", level="debug")

    async def _apply_static(self):
        if self.profile == "HDR10PQ":
            map_s, fade_n = STATIC_HDR10PQ
            await self._apply_reshade(FX_HDR10PQ, map_scale=map_s, fade_near=fade_n)
        elif self.profile == "HDRscRGB":
            await self._apply_reshade(FX_HDRscRGB, map_scale=STATIC_HDRscRGB)
        else:
            await self._apply_reshade(FX_SDR, map_scale=STATIC_SDR)

    async def _apply_reshade(self, effect_file: str, map_scale: float | None = None, fade_near: float | None = None):
        await self._update_reshade(effect_file, map_scale=map_scale, fade_near=fade_near)
        await self._set_reshade(effect_file)