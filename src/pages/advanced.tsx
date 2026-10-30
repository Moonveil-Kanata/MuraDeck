import { useState, useEffect } from "react";
import { ToggleField } from "@decky/ui";
import { call } from "@decky/api";
import { ParallelPanelSection } from "../components/styles/parallelPanelSec";

export function AdvancedTab() {
  const [loggingEnabled, setLoggingEnabled] = useState<boolean>(false);

  useEffect(() => {
    const fetchLoggingStatus = async () => {
      try {
        const enabled = await call<[], boolean>("get_logging_enabled");
        setLoggingEnabled(enabled);
      } catch (err) {
        console.error("[MuraDeck] Failed to fetch logging status:", err);
      }
    };
    fetchLoggingStatus();
  }, []);

  const handleToggleLogging = async (value: boolean) => {
    setLoggingEnabled(value);
    await call<[boolean], void>("toggle_logging", value);
  };

  return (
    <>
      <ParallelPanelSection title="DEVELOPER">
        <ToggleField
          label="Debugging Mode"
          description="Disable logging to maximize CPU performance and reduce disk I/O overhead."
          checked={loggingEnabled}
          onChange={handleToggleLogging}
        />
      </ParallelPanelSection>
    </>
  );
}