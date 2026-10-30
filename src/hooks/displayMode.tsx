import { useEffect, useState } from "react";
import { call, addEventListener, removeEventListener } from "@decky/api";

export function DisplayMode(): string | null {
  const [mode, setMode] = useState<string | null>(null);

  const formatMode = (rawMode: string) => {
    if (rawMode === "SDR") return "SDR";
    if (rawMode === "HDR10PQ") return "HDR10 PQ";
    if (rawMode === "HDRscRGB") return "HDR scRGB";
    return rawMode;
  };

  useEffect(() => {
    const fetchMode = async () => {
      try {
        const result = await call<[], string>("get_display_mode");
        setMode(result);
      } catch (err) {
        console.error("[MuraDeck] Failed to fetch display mode:", err);
      }
    };

    const handleProfileChange = (_: any, newProfile: string) => {
      console.log("[MuraDeck] Profile changed event received:", newProfile);
      setMode(formatMode(newProfile));
    };

    fetchMode();

    addEventListener("profile_changed", handleProfileChange);
    return () => {
      removeEventListener("profile_changed", handleProfileChange);
    };
  }, []);

  return mode;
}