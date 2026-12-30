// Keep the dynamic import inside the build-time condition so Vite also omits the asset.
export const uiPreview = import.meta.env.MODE !== "android" &&
  (import.meta.env.DEV || import.meta.env.VITE_UI_PREVIEW === "1")
  ? {
      documents: () => import("../documents/documents.sample.json?url&no-inline"),
      legal: () => import("../legal/Legal"),
      admin: () => import("../admin/Admin"),
    }
  : undefined;

export const conversationTitle = "Đăng ký sử dụng phòng hội thảo";

export const profile = {
  office: "Khoa Kỹ thuật (mẫu)",
  position: "Giảng viên",
  formOfAddress: "Anh/Chị",
};
