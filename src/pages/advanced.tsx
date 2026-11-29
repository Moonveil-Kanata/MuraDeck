import { useState, useEffect } from "react";
import { SliderField, ButtonItem } from "@decky/ui";
import { call } from "@decky/api";
import { ParallelPanelSection } from "../components/styles/parallelPanelSec";

const LEVEL_DESCRIPTIONS: Record<number, string> = {
  0: "Level 0: Logging disabled for maximum CPU performance and minimal disk I/O.",
  1: "Level 1: Standard plugin logs written to Decky logger.",
  2: "Level 2: Verbose debug logs + export last 200 journalctl lines.",
  3: "Level 3: Verbose debug logs + export last 1,000 journalctl lines.",
  4: "Level 4: Verbose debug logs + export last 5,000 journalctl lines.",
};

export function AdvancedTab() {
  const [debugLevel, setDebugLevel] = useState<number>(0);
  const [savedStatus, setSavedStatus] = useState<string | null>(null);
  const [isExporting, setIsExporting] = useState<boolean>(false);

  useEffect(() => {
    const fetchDebugLevel = async () => {
      try {
        const level = await call<[], number>("get_debug_level");
        setDebugLevel(level);
      } catch (err) {
        console.error("[MuraDeck] Failed to fetch debug level:", err);
      }
    };
    fetchDebugLevel();
  }, []);

  const handleLevelChange = async (value: number) => {
    setDebugLevel(value);
    if (value < 2) {
      setSavedStatus(null);
    }

    try {
      await call<[number], void>("set_debug_level", value);
    } catch (err) {
      console.error("[MuraDeck] Failed to update debug level:", err);
    }
  };

  const handleManualExport = async () => {
    if (debugLevel < 2 || isExporting) return;

    try {
      setIsExporting(true);
      const path = await call<[], string>("export_debug_log");
      const time = new Date().toLocaleTimeString();
      setSavedStatus(`Saved to ${path} (${time})`);
    } catch (err) {
      console.error("[MuraDeck] Failed to export debug log:", err);
      setSavedStatus("Failed to save log file.");
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <>
      <ParallelPanelSection title="DEVELOPER">
        <SliderField
          label="Debugging Level"
          description={LEVEL_DESCRIPTIONS[debugLevel] ?? LEVEL_DESCRIPTIONS[0]}
          value={debugLevel}
          min={0}
          max={4}
          step={1}
          notchCount={5}
          notchLabels={[
            { notchIndex: 0, label: "Off" },
            { notchIndex: 1, label: "Basic" },
            { notchIndex: 2, label: "Detailed" },
            { notchIndex: 3, label: "Verbose" },
            { notchIndex: 4, label: "Full" },
          ]}
          onChange={handleLevelChange}
        />

        <ButtonItem
          layout="below"
          disabled={debugLevel < 2 || isExporting}
          onClick={handleManualExport}
        >
          {isExporting ? "Saving Journalctl..." : "Save Journalctl Log (.txt)"}
        </ButtonItem>

        {savedStatus && (
          <div style={{ fontSize: "12px", opacity: 0.85, padding: "4px 16px", wordBreak: "break-all" }}>
            {savedStatus}
          </div>
        )}
      </ParallelPanelSection>
    </>
  );
}