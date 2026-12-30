const reference = "Xem quy trình tiếp nhận tại 05/QĐ-M.";
const unclassified = "Nội dung liên quan tới quy chế 01/QĐ-M.";
const charterEffects = [
  "Điều 3 · Thay thế Điều 2 của 05/QĐ-M.",
  "Điều 4 · Bãi bỏ Điều 3 của 05/QĐ-M.",
  "Điều 5 · " + reference,
];

export const documents = [
  {
    key: "quy-che", number: "01/QĐ-M", title: "Quy chế sử dụng phòng hội thảo",
    issuer: "Hội đồng mẫu", issued: "2025-08-01", effective: "2025-09-01",
    status: "Đã sửa, chưa phát hành", file: "quy-che-mau.pdf",
    versions: [
      { from: "2026-06-01", until: "", basis: "Điều 1 của 02/QĐ-M", clauses: [
        "Điều 1 · Đơn vị tổ chức hội thảo đăng ký tại Ban hội trường.",
        "Điều 2 · Khoản 1 · Gửi phiếu trước 3 ngày.",
        ...charterEffects,
      ] },
      { from: "2025-09-01", until: "2026-05-31", basis: "Bản ban hành", clauses: [
        "Điều 1 · Đơn vị tổ chức hội thảo đăng ký tại Ban hội trường.",
        "Điều 2 · Khoản 1 · Gửi phiếu trước 5 ngày.",
        ...charterEffects,
      ] },
    ],
    transition: "Điều 2 của 02/QĐ-M giữ quy định cũ cho hồ sơ nhận trước 01/06/2026.",
    history: ["12/12/2026 · Chỉnh trích yếu trong bản khai báo.", "02/08/2025 · Loại bản nhập lặp. Lý do xóa mềm là trùng số hiệu."],
  },
  {
    key: "sua-doi", number: "02/QĐ-M", title: "Sửa đổi quy chế sử dụng phòng hội thảo",
    issuer: "Hội đồng mẫu", issued: "2026-05-10", effective: "2026-06-01",
    status: "Đang phục vụ", file: "sua-doi-mau.pdf", history: ["01/06/2026 · Bổ sung căn cứ sửa đổi."],
    versions: [{ from: "2026-06-01", until: "", basis: "Bản ban hành", clauses: [
      "Điều 1 · Sửa khoản 1 Điều 2 của 01/QĐ-M thành gửi phiếu trước 3 ngày.",
      "Điều 2 · Giữ quy định cũ cho hồ sơ nhận trước 01/06/2026.",
      "Điều 3 · Thay thế mẫu phiếu kèm theo quy định cũ.",
    ] }],
    transition: "Điều 2 áp dụng cho hồ sơ nhận trước 01/06/2026.",
  },
  {
    key: "huong-dan", number: "03/HD-M", title: "Hướng dẫn bàn giao thiết bị",
    issuer: "Ban thiết bị mẫu", issued: "2026-08-01", effective: "2026-09-01",
    status: "Có lỗi", file: "", history: ["02/08/2026 · Thiếu tệp gốc để đối chiếu."],
    versions: [{ from: "2026-09-01", until: "", basis: "Bản khai báo", clauses: ["Điều 1 · Chưa có nguyên văn nguồn."] }],
  },
  {
    key: "to-chuc", number: "04/QĐ-M", title: "Đổi tên đơn vị quản lý hội trường",
    issuer: "Hội đồng mẫu", issued: "2026-11-12", effective: "2027-01-01",
    status: "Có kết quả mẫu", file: "don-vi-mau.pdf", history: ["12/11/2026 · Nhận đề xuất thay đổi cơ cấu."],
    versions: [{ from: "2027-01-01", until: "", basis: "Đề xuất", clauses: [
      "Điều 1 · Đổi tên Ban hội trường thành Ban sự kiện.", "Điều 2 · " + unclassified,
    ] }],
  },
  {
    key: "dang-ky", number: "05/QĐ-M", title: "Quy định đăng ký phòng họp",
    issuer: "Ban hội trường mẫu", issued: "2024-12-01", effective: "2025-01-01",
    status: "Chờ bàn giao", file: "dang-ky-mau.pdf", history: ["01/12/2026 · Tiếp nhận khai báo bổ sung."],
    versions: [{ from: "2025-01-01", until: "", basis: "Bản khai báo", clauses: [
      "Điều 1 · Đăng ký phòng họp tại quầy.", "Điều 2 · Phiếu đăng ký.", "Điều 3 · Sổ tiếp nhận.",
    ] }],
  },
];
export type LegalDocument = typeof documents[number];

const [charter, amendment, guide, organization, rules] = documents;
export const organizationProposal = {
  id: "CC-04", unit: "Ban hội trường", proposed: "Ban sự kiện", basis: "Điều 1 của 04/QĐ-M",
  history: ["12/11/2026 · ADMIN gửi đề xuất đổi tên.", "13/11/2026 · Chuyển Pháp chế xem xét."],
};

export type ProposalDraft = Pick<typeof organizationProposal, "proposed" | "basis">;

export const checks = [
  {
    key: "lech", document: charter, location: "Điều 2, khoản 1", status: "Nguyên văn không khớp",
    source: "Gửi phiếu trước 5 ngày.", proposal: ["Gửi phiếu trước 3 ngày."],
    blocked: "Bản nhập không khớp tệp gốc năm 2025. Kiểm tra phiên bản sửa đổi trước khi xác minh.",
  },
  {
    key: "nguon", document: guide, location: "Điều 1", status: "Thiếu nguồn",
    source: null, proposal: ["Hướng dẫn việc bàn giao thiết bị theo 01/QĐ-M."],
    blocked: "Không có tệp gốc để kiểm tra nguyên văn.",
  },
  {
    key: "dich", document: amendment, location: "Điều 3", status: "Thiếu đích quan hệ",
    source: "Thay thế mẫu phiếu kèm theo quy định cũ.", proposal: ["Quan hệ thay thế · Chưa xác định văn bản đích."],
    blocked: "Thiếu đích nên chưa xác minh được quan hệ.",
  },
  {
    key: "de-xuat", document: charter, location: "Điều 1", status: "Chưa xác minh",
    source: "Đơn vị tổ chức hội thảo đăng ký tại Ban hội trường.",
    proposal: ["Đối tượng · Đơn vị tổ chức.", "Điều kiện · Có tổ chức hội thảo.", "Bước 1 · Gửi đăng ký tại Ban hội trường."],
  },
  {
    key: "co-cau", document: organization, location: "Cơ cấu tổ chức", status: "Đề xuất chờ xác minh",
    source: "Đổi tên Ban hội trường thành Ban sự kiện.", proposal: ["Đổi tên thành " + organizationProposal.proposed + "."],
    organization: organizationProposal,
  },
  {
    key: "dan-chieu", document: charter, location: "Điều 5", status: "Dẫn chiếu chưa xác minh",
    source: reference, proposal: ["Dẫn chiếu từ 01/QĐ-M tới 05/QĐ-M."],
  },
  {
    key: "chua-phan-loai", document: organization, location: "Điều 2", status: "Cạnh nguồn chưa phân loại",
    source: unclassified, proposal: ["Nhãn nguồn “liên quan tới” · 04/QĐ-M → 01/QĐ-M."],
    blocked: "Chưa xác định loại quan hệ. Không suy ra tác động từ nhãn nguồn.",
  },
  {
    key: "da-kiem", document: amendment, location: "Điều 1", status: "Đã xác minh",
    source: "Sửa khoản 1 Điều 2 của 01/QĐ-M thành gửi phiếu trước 3 ngày.",
    proposal: ["Sửa đổi 01/QĐ-M từ 01/06/2026."],
  },
];
export function isVerified(check?: typeof checks[number]) {
  return check?.status === "Đã xác minh";
}
export const pendingChecks = checks.filter(check => !isVerified(check));

const previous = {
  documents: ["01/QĐ-M", "05/QĐ-M"], versions: ["Điều 2 · 01/QĐ-M · v1"],
  effects: ["01/QĐ-M thay thế Điều 2 của 05/QĐ-M"], links: ["01/QĐ-M dẫn chiếu 05/QĐ-M"],
};
const serving = {
  ...previous, documents: [...previous.documents, "02/QĐ-M"],
  versions: [...previous.versions, "Điều 2 · 01/QĐ-M · v2"],
  effects: [...previous.effects, "02/QĐ-M sửa đổi khoản 1 Điều 2 của 01/QĐ-M"],
};
const candidate = {
  documents: [...serving.documents, "04/QĐ-M"], versions: [...serving.versions, "Điều 1 · 04/QĐ-M · v1"],
  effects: [...serving.effects, "01/QĐ-M bãi bỏ Điều 3 của 05/QĐ-M"], links: [],
};
export const releases = [
  { id: "GR-08", state: "Writing", date: "12/12/2026", report: null, reason: "Đang dựng, chưa có báo cáo." },
  { id: "GR-07", state: "Verified", date: "11/12/2026", report: candidate },
  { id: "GR-06", state: "Active", date: "10/12/2026", report: serving, reason: "Bản này đang phục vụ." },
  { id: "GR-05", state: "Failed", date: "09/12/2026", report: null, reason: "Thiếu đích quan hệ tại Điều 3 của 02/QĐ-M." },
  { id: "GR-04", state: "Retired", date: "04/12/2026", report: previous, reason: "Bản này đã ngừng phục vụ." },
  { id: "GR-03", state: "Approved", date: "01/12/2026", report: previous, reason: "Nội dung đã được xác nhận trong mẫu." },
  { id: "GR-02", state: "Retired", date: "22/11/2026", report: previous, reason: "Bản này đã ngừng phục vụ." },
] as const;
export type Release = typeof releases[number];
export const active = releases.filter(release => release.state === "Active");

export const feedbackGroups = ["Lỗi dữ liệu", "Lỗi truy xuất", "Lỗi diễn giải", "Ngoài phạm vi"];
export const feedback = [
  {
    id: "PH-103", status: "Chờ xử lý", group: "Lỗi dữ liệu", time: "09:20 · 12/12/2026",
    team: "Pháp chế", owner: "Pháp chế 01", history: ["09:21 · Giao Pháp chế 01 kiểm tra phiên bản."],
    shared: {
      original: "Cần gửi phiếu trước bao lâu?", rewritten: "Thời hạn gửi phiếu đăng ký phòng hội thảo là bao lâu?",
      answer: "Gửi phiếu trước 5 ngày.", citation: "01/QĐ-M · Điều 2, khoản 1 · v1",
      release_id: "GR-06", note: "Xin kiểm tra mốc sửa đổi tháng 6.",
    },
  },
  {
    id: "PH-102", status: "Chờ xử lý", group: "Lỗi truy xuất", time: "08:45 · 12/12/2026",
    team: "Pháp chế", owner: "Pháp chế 02", history: ["08:50 · Giao Pháp chế 02 kiểm tra căn cứ."],
    shared: {
      original: "Đăng ký ở đâu?", rewritten: "Đơn vị tổ chức hội thảo đăng ký phòng ở đâu?",
      answer: "Đăng ký tại quầy.", citation: "05/QĐ-M · Điều 1",
      release_id: "GR-06", note: "Căn cứ đề cập phòng họp, chưa nói rõ phòng hội thảo.",
    },
  },
  {
    id: "PH-101", status: "Đang xử lý", group: "Lỗi diễn giải", time: "15:30 · 11/12/2026",
    team: "ADMIN", owner: "Quản trị 01", history: ["15:35 · Pháp chế chuyển ADMIN.", "15:45 · Quản trị 01 tiếp nhận."],
    shared: {
      original: "Hồ sơ cũ thì sao?", rewritten: "Hồ sơ đăng ký phòng nhận trước ngày 01/06/2026 áp dụng quy định nào?",
      answer: "Áp dụng thời hạn mới.", citation: "02/QĐ-M · Điều 2",
      release_id: "GR-06", note: "Cần đối chiếu lại điều khoản chuyển tiếp.",
    },
  },
];
export const waiting = feedback.filter(item => item.status === "Chờ xử lý");

export const relations = [
  { from: amendment, to: charter, type: "Sửa đổi", basis: "Điều 1 sửa khoản 1 Điều 2", check: "da-kiem" },
  { from: guide, to: charter, type: "Hướng dẫn", basis: "Điều 1", check: "nguon" },
  { from: organization, to: charter, type: "Chưa phân loại", basis: "Điều 2 · liên quan tới", check: "chua-phan-loai" },
  { from: charter, to: rules, type: "Căn cứ", basis: "Lời mở đầu", verified: true },
  { from: charter, to: rules, type: "Dẫn chiếu", basis: "Điều 5", check: "dan-chieu" },
  { from: charter, to: rules, type: "Thay thế", basis: "Điều 3 thay thế Điều 2", verified: true },
  { from: charter, to: rules, type: "Bãi bỏ", basis: "Điều 4 bãi bỏ Điều 3", verified: true },
  { from: amendment, to: null, type: "Thay thế", basis: "Điều 3", check: "dich" },
];
