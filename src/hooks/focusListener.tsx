import { call } from "@decky/api";

let focusListenerRegistered = false;

const IGNORED_APPIDS = [0, 760, 769];

export function registerFocusChangeListener() {
  if (focusListenerRegistered) return;
  focusListenerRegistered = true;

  // @ts-ignore
  const focusReg = SteamClient?.System?.UI?.RegisterForFocusChangeEvents?.(
    (e: any) => {
      const appid = e?.focusedApp?.appid ?? e?.appid;
      
      if (appid !== undefined && appid !== null) {
        const numAppId = Number(appid);

        if (IGNORED_APPIDS.includes(numAppId)) {
          console.log(`[MuraDeck] Ignoring UI focus change for AppID: ${numAppId}`);
          return;
        }

        console.log("[MuraDeck] Focus change detected to AppID:", numAppId);
        call<[number], void>("on_focus_change", numAppId).catch((err) =>
          console.error("[MuraDeck] Failed to notify focus change:", err)
        );
      }
    }
  );

  console.log("[MuraDeck] Focus change listener registered.");

  return () => {
    focusReg?.unregister?.();
    focusListenerRegistered = false;
  };
}