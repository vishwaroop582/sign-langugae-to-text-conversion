import { Wifi, WifiOff, Loader2 } from "lucide-react";

/**
 * Connection status indicator component
 */
function ConnectionStatus({ status, error }) {
  const getStatusConfig = () => {
    switch (status) {
      case "connected":
        return {
          color: "bg-green-500",
          textColor: "text-green-500",
          label: "Connected",
          icon: Wifi,
          pulse: true,
        };
      case "connecting":
        return {
          color: "bg-yellow-500",
          textColor: "text-yellow-500",
          label: "Connecting...",
          icon: Loader2,
          pulse: false,
          spin: true,
        };
      case "error":
        return {
          color: "bg-red-500",
          textColor: "text-red-500",
          label: error || "Error",
          icon: WifiOff,
          pulse: false,
        };
      default:
        return {
          color: "bg-gray-500",
          textColor: "text-gray-500",
          label: "Disconnected",
          icon: WifiOff,
          pulse: false,
        };
    }
  };

  const config = getStatusConfig();
  const Icon = config.icon;

  return (
    <div className="badge badge-outline gap-2">
      <span
        className={`inline-block w-2 h-2 rounded-full ${config.color} ${config.pulse ? "animate-pulse" : ""}`}
        aria-hidden="true"
      />
      <Icon
        className={`w-4 h-4 ${config.textColor} ${config.spin ? "animate-spin" : ""}`}
      />
      <span className={`text-sm ${config.textColor}`}>{config.label}</span>
    </div>
  );
}

export default ConnectionStatus;
