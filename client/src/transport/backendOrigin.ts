export function backendOrigin(raw: string): string | undefined {
  try {
    const input = raw.trim().toLowerCase().replace(/\/$/, "");
    const parsed = new URL(input);
    if (parsed.protocol !== "https:" || parsed.hostname === "ctu.localhost" || parsed.port === "0") return;
    // Reject silent URL repairs, including paths, empty userinfo and abbreviated IPv4.
    if (input !== parsed.origin && !(parsed.port === "" && input === parsed.origin + ":443")) return;
    return parsed.origin;
  } catch {
    return;
  }
}
