import os

RESHADE_DIR = os.path.expanduser("~/.local/share/gamescope/reshade")
SHADER_DIR = os.path.join(RESHADE_DIR, "Shaders")
TEXTURE_DIR = os.path.join(RESHADE_DIR, "Textures")
MURA_TMP_DIR = "/tmp/mura"

PLUGIN_SHADERS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "shaders"
)

MURA_SHADER_FILES = [
    "CAS.fx",
    "MuraDeck_SDR.fx",
    "MuraDeck_HDR10PQ.fx",
    "MuraDeck_HDRscRGB.fx",
    "ReShade.fxh",
    "ReShadeUI.fxh",
]

MURA_TEXTURE_FILES = [
    "green.png",
    "red.png",
]

STEAM_ICON_PATH = os.path.expanduser("~/.steam/steam/appcache/librarycache")

FX_DIR = os.path.expanduser("~/.local/share/gamescope/reshade/Shaders")
FX_CAS = "CAS.fx"
FX_SDR = "MuraDeck_SDR.fx"
FX_HDR10PQ = "MuraDeck_HDR10PQ.fx"
FX_HDRscRGB = "MuraDeck_HDRscRGB.fx"

STATIC_SDR = 0.0625
STATIC_HDR10PQ = (0.125, 2.5)
STATIC_HDRscRGB = 0.0125

BRIGHTNESS_TABLE_SDR = [
    (45, 0.0625),
    (40, 0.125),
    (0,  0.15),
]

BRIGHTNESS_TABLE_HDR10PQ = [
    (75, 0.125, 2.5),
    (70, 0.15,  3.0),
    (65, 0.175, 3.5),
    (60, 0.2,   4.0),
    (55, 0.25,  4.5),
    (50, 0.3,   4.75),
    (45, 0.3,   4.75),
    (40, 0.3,   4.75),
    (35, 0.35,  4.5),
    (30, 0.4,   4.0),
    (25, 0.45,  3.5),
    (20, 0.5,   3.0),
    (0,  0.525, 2.5),
]

BRIGHTNESS_TABLE_HDRscRGB = [
    (45, 0.0125),
    (40, 0.0150),
    (0,  0.0175),
]