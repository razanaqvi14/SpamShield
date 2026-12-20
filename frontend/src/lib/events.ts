/** Fired on window after a prediction or feedback write so the usage panel can refresh. */
export const TELEMETRY_CHANGED_EVENT = "spamshield:telemetry-changed";

export function announceTelemetryChange(): void {
  window.dispatchEvent(new Event(TELEMETRY_CHANGED_EVENT));
}
