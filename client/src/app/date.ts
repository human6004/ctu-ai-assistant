export const formatDate = (value: string) => value.split("-").reverse().join("/");
export const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Ho_Chi_Minh" });

export function isCalendarDate(value: string) {
  const parsed = new Date(value);
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && parsed.getUTCFullYear() > 0 &&
    parsed.toISOString().slice(0, 10) === value;
}
