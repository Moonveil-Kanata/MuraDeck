import os
from settings import SettingsManager

settings = SettingsManager(
    name="settings",
    settings_directory=os.environ["DECKY_PLUGIN_SETTINGS_DIR"],
)
settings.read()