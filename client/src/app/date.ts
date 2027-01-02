export const formatDate = (value: string) => value.split("-").reverse().join("/");

export function writtenDate(value: string) {
  const [year,month,day] = value.split("-");
  return `ngày ${day} tháng ${month} năm ${year}`;
}

const vietnamTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh", day: "2-digit", month: "2-digit", year: "numeric",
  hour: "2-digit", minute: "2-digit",
});
export const when = (value: string) => vietnamTime.format(new Date(value));
