# Tổng quan dự án

Trạng thái: **DRAFT** · Nhãn trạng thái theo [README](../README.md#quy-ước-trạng-thái-quyết-định).

## 1. Bối cảnh

Cán bộ, giảng viên Trường Đại học Cần Thơ thường xuyên cần tra cứu quy định trong nhiều lĩnh vực: giảng dạy, tiền lương, nghiên cứu khoa học, thanh toán, nghỉ phép, thủ tục hành chính và nhiều hoạt động khác. Các quy định này nằm rải rác trong văn bản của Nhà nước và văn bản nội bộ của trường, của từng đơn vị. Văn bản thường được sửa đổi, bổ sung, thay thế; có điều khoản chuyển tiếp; áp dụng cho đối tượng và đơn vị khác nhau.

Tra cứu thủ công tốn thời gian và dễ áp dụng nhầm văn bản đã hết hiệu lực. Chatbot dùng RAG thông thường thì khó xác định đúng phiên bản theo thời điểm, khó lần theo căn cứ và dễ đưa ra kết luận khi thiếu căn cứ.

## 2. Mục tiêu

| ID | Mục tiêu | Trạng thái |
|---|---|---|
| G1 | Xây dựng trợ lý AI hỏi đáp văn bản pháp luật, quy định, quy chế và quy trình nghiệp vụ cho cán bộ, giảng viên CTU. | CONFIRMED |
| G2 | Dùng Agentic Knowledge Graph kết hợp local LLM làm hướng tiếp cận chính. | CONFIRMED |
| G3 | Trả lời có trích dẫn kiểm chứng được, xét hiệu lực theo thời điểm, xét đối tượng và đơn vị áp dụng. | CONFIRMED |
| G4 | Chủ động hỏi lại khi thiếu dữ kiện; không kết luận khi thiếu căn cứ; hướng dẫn liên hệ đơn vị có thẩm quyền. | CONFIRMED |
| G5 | Vận hành chính thức hoàn toàn bằng mô hình local trên hạ tầng do trường quản lý; API model chỉ để test luồng ([ADR-0001](adr/0001-hai-che-do-mo-hinh.md)). | CONFIRMED |
| G6 | Đánh giá thực nghiệm so sánh RAG cơ bản, KAG và Agentic Knowledge Graph. | CONFIRMED (phương pháp chi tiết: PROPOSED trong [EVALUATION.md](EVALUATION.md)) |

## 3. Câu hỏi nghiên cứu đề xuất

Trạng thái: PROPOSED.

- **RQ1.** Temporal Legal Knowledge Graph có cải thiện độ chính xác truy xuất căn cứ và xác định hiệu lực so với RAG trên văn bản phẳng không?
- **RQ2.** Điều phối agentic (router, planner, tìm bổ sung, hỏi làm rõ) có cải thiện độ chính xác và hành vi (trả lời, hỏi lại, không kết luận) với câu hỏi nhiều vế so với pipeline cố định không, và đổi lại độ trễ bao nhiêu?
- **RQ3.** Với tài nguyên phần cứng của trường, mô hình local nào cân bằng tốt giữa chất lượng, độ trễ và tài nguyên?
- **RQ4.** Cơ chế kiểm chứng (legal rules, citation verification, final answer verification) giảm được bao nhiêu nhận định không có căn cứ?

## 4. Đóng góp dự kiến

PROPOSED.

1. Mô hình dữ liệu Temporal Legal Knowledge Graph cho văn bản của một trường đại học công lập, gồm năm nhóm tri thức: văn bản, hiệu lực và thời gian, cơ cấu tổ chức, đối tượng và điều kiện áp dụng, quy trình nghiệp vụ.
2. Kiến trúc Hybrid Agent trên LangGraph với Decision Policy xác định và kiểm chứng câu trả lời trước khi hiển thị, chạy bằng mô hình local.
3. Native Knowledge Graph Builder do dự án tự xây dựng (Schema Manager, GraphPlan, Native Writer, Verification, Graph Release), có kiểm chứng và quản lý release.
4. Bộ phương pháp đánh giá gồm truy xuất, trích dẫn, hiệu lực, phạm vi áp dụng, hành vi và hiệu năng.

## 5. Ý tưởng tham khảo

Dự án tham khảo là **LuậtGT-KAG** ([repository](https://github.com/human6004/luatgt-kag)), hệ thống hỏi đáp pháp luật giao thông đường bộ dùng Knowledge Augmented Generation và Neo4j. Tài liệu tham khảo chính là báo cáo *"Tra cứu pháp luật giao thông đường bộ Việt Nam bằng Agentic Knowledge Graph – Phân tích kiến trúc V6"* và gói thiết kế kiến trúc v2.1 của dự án đó (gọi là **TARGET V2**), xem [REFERENCES.md](REFERENCES.md).

Hệ thống mới chỉ kế thừa **ý tưởng thiết kế**, không kế thừa framework hay thành phần cụ thể. Chi tiết ở [ARCHITECTURE.md §2](ARCHITECTURE.md#2-ý-tưởng-kế-thừa-và-điểm-mới). Tóm tắt:

- **Ý tưởng kế thừa:** tách luồng hỏi đáp với luồng xây dựng đồ thị; Graph Release bất biến; GraphPlan, ghi node trước quan hệ, readback; Hybrid Retrieval với RRF; Legal Rules và kiểm chứng trích dẫn; điều phối bằng đồ thị trạng thái; Hybrid Agent có đường trực tiếp.
- **Điểm mới của hệ thống:** mô hình hóa văn bản của trường đại học theo thời gian (phiên bản theo FRBR, tác động pháp lý dạng sự kiện, điều khoản chuyển tiếp); cơ cấu tổ chức, chức năng nhiệm vụ, đối tượng và điều kiện áp dụng; quy trình nghiệp vụ; Short-term và Long-term Memory; kiểm chứng trước khi hiển thị; hướng dẫn liên hệ đơn vị có thẩm quyền; web và mobile; ba vai trò người dùng; vận hành hoàn toàn bằng mô hình local.

## 6. Hạn chế khi tham khảo tài liệu

- File V6 `.docx` được đọc cả phần văn bản và hình vẽ (hình phân tích ngày 11/12/2026, A-05).
- Repository `luatgt-kag` được khảo sát qua cấu trúc thư mục, tài liệu `docs/architecture.md` và một số migration. Không đọc toàn bộ source code và không sao chép mã.

## 7. Định vị hệ thống

Hệ thống là **công cụ hỗ trợ tra cứu**, không phải hệ thống ra quyết định pháp lý:

- Mọi câu trả lời hiển thị căn cứ và mốc hiệu lực đã xét.
- Câu trả lời mang khuyến cáo phù hợp khi kết luận phụ thuộc thẩm quyền hoặc diễn giải của đơn vị chuyên môn.
- Hệ thống không giải quyết mâu thuẫn giữa các văn bản theo hướng tự quyết. Khi phát hiện mâu thuẫn, hệ thống nêu rõ và hướng người dùng liên hệ đơn vị có thẩm quyền.
