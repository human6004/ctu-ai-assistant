# Phương án OCR & Bóc tách Tài liệu Local (CTU AI Assistant)

Tài liệu này mô tả pipeline **offline, chạy local/Colab Pro** để bóc tách toàn văn từ kho văn bản CTU (gồm **PDF text gốc**, **PDF scan**, **PDF pha trộn trang ký đóng dấu đỏ + trang text**, **PDF lỗi font cũ TCVN3/VNI**, và **DOCX/DOC/XLS biểu mẫu**) ra Markdown sạch có cấu trúc, giữ nguyên `#page=N` và `sha256` để nạp vào Builder / Neo4j.

> **Lưu ý kiến trúc:** OCR **chỉ chạy offline theo lô (batch)** lúc chuẩn bị dữ liệu đầu vào — tuyệt đối không chạy trong lúc người dùng chat. Tách biệt hai khái niệm:
> - **VLM (`Qwen2.5-VL-7B-Instruct`)**: mô hình AI nhìn được ảnh, đọc chữ + bảng biểu + xuyên dấu mộc đỏ và xuất thẳng Markdown.
> - **`vLLM`**: engine suy luận trên GPU (dùng chung stack Colab Pro), hỗ trợ **Continuous Batching** để xử lý song song **16–32 trang ảnh cùng lúc**.

---

## 1. Nguyên tắc cốt lõi: Phân loại theo TỪNG TRANG (Page-level Router)

Không phân loại cả file PDF là "text" hay "scan". Thực tế nhiều văn bản CTU có **trang 1–2 là ảnh scan bản ký đóng dấu đỏ**, còn **trang 3–50 là text gốc** (hoặc xen kẽ phụ lục bảng chụp ảnh). Do đó cần quét **từng trang** bằng `PyMuPDF (fitz)` để:

1. **Giữ 100% độ chính xác tuyệt đối** cho trang Unicode sạch (không cho OCR đụng vào).
2. **Bắt lỗi font cũ hành chính VN** (`.VnTime`, TCVN3, VNI): text layer vẫn có ký tự nhưng copy ra bị rác (vd. `Ð¹i h÷c CÇn Th¬`) → tự động ép sang nhánh OCR.
3. **Cắt ~50% khối lượng GPU** nhờ chỉ đẩy đúng những trang cần OCR vào VLM.

---

## 2. Sơ đồ luồng Pipeline 3 bước

```mermaid
flowchart TD
    IN["Tệp gốc trong kho CTU\n(PDF text · PDF scan · PDF pha trộn · DOCX/DOC/XLS)"] --> RT{"Bước 1: Page-level Router\n(PyMuPDF trên Laptop CPU)"}

    RT -->|"Trang PDF Text Unicode sạch\n(tỷ lệ ký tự VN hợp lệ cao)"| P1["Nhánh A: Text Extractor\nDocling hoặc PyMuPDF4LLM + pdfplumber\n(~10–20 ms/trang · 0 GPU)"]
    RT -->|"DOCX / DOC / XLS biểu mẫu"| P2["Nhánh B: Office Converter\npython-docx / LibreOffice headless -> Docling\n(Laptop CPU)"]
    RT -->|"Trang Scan / Ảnh / Lỗi font TCVN3-VNI\nhoặc có bảng dạng ảnh"| P3["Nhánh C: Image Prep\nRender PNG 150–200 DPI (max_pixels ~1280x1800)\nTùy chọn OpenCV lọc kênh màu đỏ (dấu mộc)"]

    P3 --> OCR["Bước 2: Local Batch OCR\nChính: Qwen2.5-VL-7B-Instruct qua vLLM (batch 16–32)\nDự phòng CPU / 0% ảo giác: Docling/MinerU + PaddleOCR(det) + VietOCR"]

    P1 --> QC["Bước 3: Hậu kiểm QC & Provenance\nGắn cứng sha256 + #page=N · Kiểm tra lặp dòng / hụt chữ\nĐánh cờ needs_review nếu bất thường"]
    P2 --> QC
    OCR --> QC

    QC --> OUT["Đầu ra Markdown / JSON sạch\n(giữ Chương · Điều · Khoản · Điểm · Bảng | ... |)\nLưu checkpoint từng file ra Google Drive -> Sẵn sàng cho Builder"]
```

---

## 3. So sánh mô hình OCR & Ngân sách tốc độ thực tế

### 3.1. So sánh 2 phương án mô hình

| Tiêu chí | Phương án A (Khuyên dùng): **VLM `Qwen2.5-VL-7B-Instruct` qua `vLLM`** | Phương án B (Dự phòng CPU): **`Docling`/`MinerU` + `PaddleOCR (det)` + `VietOCR`** |
|---|---|---|
| **Nơi chạy** | Colab Pro GPU (`A100` / `L4` / `T4`) theo lô offline | Laptop CPU (nhẹ `< 500 MB`) |
| **Bảng biểu gộp ô & Phụ lục định mức** | Xuất thẳng bảng Markdown chuẩn, ít gãy cột | Text rời rạc, bảng phức tạp dễ lệch cột — tốn công viết code ghép lại |
| **Dấu mộc đỏ & chữ ký đè chữ** | Đọc xuyên rất tốt nhờ hiểu ngữ cảnh | Dễ sót ký tự hoặc dính rác khi mộc đè đậm |
| **Dấu tiếng Việt & số hiệu (`QĐ`, `l`/`1`)** | Rất ổn định khi kèm prompt nghiêm ngặt | `VietOCR (vgg_transformer)` tốt cho chữ mờ/nghiêng nhưng không hiểu ngữ cảnh bảng |
| **Rủi ro tự bịa / tự sửa chữ** | Có rủi ro nhỏ (cần prompt cứng + bước QC kiểm độ dài/lặp dòng) | Gần như **0%** |

*(Các ứng viên VLM gọn nhẹ hơn nếu cần chạy nhanh hơn trên T4: `PaddleOCR-VL`, `Nanonets-OCR-s`, `olmOCR-2`; tuy nhiên với tiếng Việt có dấu hành chính, `Qwen2.5-VL-7B-Instruct` vẫn là lựa chọn ổn định nhất.)*

### 3.2. Thời gian ước tính cho ~3.000 trang scan (sau khi đã lọc bỏ trang text)

Kho CTU ước tính ~50% là PDF text sạch (bóc trên Laptop chỉ vài chục giây), còn khoảng **2.500 – 4.000 trang scan** chạy qua `vLLM` (Continuous Batching `16–32` trang/lô):

| GPU Colab Pro | Tốc độ trung bình (Batch 16–32) | Thời gian chạy sạch 3.000 trang scan |
|---|---:|---:|
| **A100 (40GB)** | ~5 – 8 trang / giây | **~8 – 12 phút** |
| **L4 (24GB)** | ~2 – 3 trang / giây | **~20 – 30 phút** |
| **T4 (16GB)** | ~0,5 – 1 trang / giây | **~1 – 1,5 tiếng** |

> Sau khi chạy xong 1 lần, toàn bộ file `.md` / `.json` được lưu cố định. Khi Phòng Pháp chế bổ sung một văn bản mới 10 trang scan, thời gian xử lý bổ sung chỉ tốn vài giây.

---

## 4. Prompt mẫu chuẩn pháp lý cho `Qwen2.5-VL-7B-Instruct`

Dùng `temperature = 0` và ép chỉ chép nguyên văn (không tóm tắt, không sửa chính tả):

```text
Bạn là công cụ OCR nguyên văn cho văn bản hành chính và pháp luật tiếng Việt.
Hãy trích xuất TOÀN BỘ nội dung trong ảnh sang định dạng Markdown theo đúng quy tắc:
1. Chép nguyên văn 100%, giữ nguyên dấu tiếng Việt, số ký hiệu, ngày tháng, viết hoa/viết thường.
2. Tuyệt đối KHÔNG tóm tắt, KHÔNG giải thích, KHÔNG tự sửa lỗi chính tả, KHÔNG bịa thêm chữ bị mờ (nếu không đọc được ghi [KHÔNG RÕ]).
3. Giữ đúng cấu trúc phân cấp: Chương, Mục, Điều, Khoản, Điểm.
4. Với bảng biểu, xuất đúng bảng Markdown (| cột 1 | cột 2 | ... |); không bỏ sót dòng tổng cộng hay ghi chú cuối bảng.
5. Bỏ qua chữ ký tay và dấu mộc đỏ đè lên chữ; cố gắng đọc phần chữ in bên dưới.
6. Chỉ xuất nội dung Markdown, không thêm lời mở đầu hay kết thúc.
```

---

## 5. Quy tắc hậu kiểm QC & Provenance (Bước 3)

Để đảm bảo dữ liệu đầu vào đạt chuẩn trước khi nạp vào Builder / Neo4j:

1. **Giữ cứng Provenance theo từng trang:** Gắn `sha256` của tệp gốc, `page_number` (`#page=N`) và `ocr_method` (`native_text` | `office_convert` | `vlm_qwen25vl` | `vietocr_fallback`).
2. **Phát hiện VLM bỏ sót hoặc lặp dòng tự động:**
   - So sánh độ dài văn bản đầu ra với mật độ pixel chữ (ink density) của ảnh trang scan; nếu trang dày chữ mà output quá ngắn → gắn cờ `needs_review`.
   - Quét các dòng/đoạn lặp liên tiếp (`> 3` lần) → gắn cờ `needs_review` và tự chạy lại riêng trang đó bằng `VietOCR` hoặc kiểm tra tay.
3. **Kiểm tra regex lỗi font cũ (dành cho Bước 1):** Đo tỷ lệ ký tự Unicode tiếng Việt hợp lệ trên text layer; trang nào có chữ nhưng chứa chuỗi ký tự rác kiểu TCVN3/VNI thì bắt buộc đẩy sang Nhánh C (OCR).
4. **Không tự động chuẩn hóa số hiệu/tên đơn vị trong text gốc:** Giữ nguyên văn khi OCR; việc đối chiếu tên cũ/mới (`TC` → `KHTC`, `formerNames`) xử lý ở tầng metadata/Builder (`formReview` và `3 trục đơn vị`).

---

## 6. Ba mẹo thực chiến khi chạy trên Colab Pro

1. **Lọc trang text sạch bằng `PyMuPDF` trên Laptop trước** — chỉ nén & đẩy lên Drive những trang ảnh/scan/lỗi font (giảm ~50% dung lượng upload và thời gian GPU).
2. **Render ảnh `150 – 200 DPI` (`max_pixels` khoảng `1280×1800`)**, **không render `600 DPI`** — chữ hành chính vẫn rõ nét mà giảm tới **3 lần** số image token, tăng tốc độ suy luận tương ứng.
3. **Lưu checkpoint theo từng tệp (`.md` + trạng thái JSON) thẳng ra Google Drive** — xong PDF nào ghi ngay file đó để lỡ Colab hết phiên thì chạy tiếp từ tệp dở dang, không mất công chạy lại từ đầu.
