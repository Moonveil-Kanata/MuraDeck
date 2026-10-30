import { SidebarNavigation } from "@decky/ui";
import { FaPollH, FaRocket, FaSlidersH } from "react-icons/fa";
import { StatusTab } from "./status";
import { InfoTab } from "./init";
import { AdvancedTab } from "./advanced";

export function Menu() {
  return (
    <div
      style={{
        height: "100%",
        marginBottom: "var(--gamepadui-current-footer-height)",
      }}
    >
      <SidebarNavigation
        pages={[
          {
            title: "Initialization",
            icon: <FaRocket />,
            route: "/mura-deck/menu/initialization",
            content: <InfoTab />,
          },
          {
            title: "Status",
            icon: <FaPollH />,
            route: "/mura-deck/menu/status",
            content: <StatusTab />,
          },
          {
            title: "Advanced",
            icon: <FaSlidersH />,
            route: "/mura-deck/menu/advanced",
            content: <AdvancedTab />,
          },
        ]}
      />
    </div>
  );
}