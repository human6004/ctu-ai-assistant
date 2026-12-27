# 21: Trả lời tình huống sau khi kiểm chứng toàn bộ nhận định

Status: done

Blocked by: 16, 18

Giai đoạn: P3

User story: 2, 3, 4, 5, 12, 13, 14, 21, 28, 29, 36, 113, 115

**Mục tiêu.** Cán bộ nhận kết luận ngắn gọn, có căn cứ cho từng nhận định, thấy rõ giả định và giới hạn khi chỉ một phần đủ căn cứ. Không thấy bản nháp kể cả khi một nhận định cuối cùng bị sai.

**Phạm vi.** FR-QA-08, FR-QA-10, FR-QA-14, FR-QA-20, F-04, F-05 và F-08. Mở rộng H1 của 11 cho câu tình huống có nhiều Claim. Phương pháp kiểm hỗ trợ ngữ nghĩa còn EXPERIMENTAL, chức năng Answer Verifier là bắt buộc. H2 ngoài phạm vi. Không yêu cầu H3 hoặc Evidence Judge.

**Chủ trì và giao diện.** `ai.answer` nhận quyết định và tập căn cứ, dùng `ChatModelPort` cho phần sinh, nhận kết quả kiểm quy tắc và đọc lại nguồn qua `runtime`. `conversations` lưu và phát kết quả cuối cho `chat`. Dùng tùy chọn xưng hô ở hồ sơ thử, kiểm giao diện lưu tùy chọn tại 29 và 39.

**Seam kiểm thử.** Seam 1 với Graph Release thử, adapter giả tạo Claim đúng, sai số, đúng số nhưng sai nghĩa và lỗi khi kiểm. Quan sát luồng SSE thật và tin nhắn sau tải lại. Seam 3 kiểm bảng đối chiếu số, tiền, định mức, ngày và thời hạn.

## Phân công và tích hợp

| Trách nhiệm | Phạm vi |
|---|---|
| UI Owner | 52 câu trả lời và cảnh báo |
| Backend/Domain Owner | 21 kiểm toàn bộ Claim, mẫu trả lời |
| Integration Owner | 21 nối Verifier với tin lưu, lịch sử và SSE |
| Acceptance Owner | 21 · S1+S3, sai số, đúng số sai nghĩa, không lộ nháp |
| Dữ liệu và điều kiện kiểm | **Thử** · adapter sinh lỗi, Verifier thật. 29 lưu cách xưng hô. |

[Bản đồ phân công](../README.md#ownership-map) · [Story](../spec.md#user-stories) · [Phụ thuộc](../README.md#dag)

- Chờ [16](16-tim-bo-sung-bon-kenh.md), [18](18-doi-tuong-va-xung-dot.md).
- Ticket phụ thuộc trực tiếp gồm [23](23-hoi-noi-tiep-va-tom-tat.md), [24](24-ghi-nho-va-xoa-giua-hoi-thoai.md), [26](26-cau-hoi-nhieu-ve.md), [27](27-quy-trinh-ho-so-bieu-mau.md), [28](28-phan-hoi-va-tim-lai-can-cu.md).
- Đối chiếu UI và chức năng theo [§4](../reviews/ticket-ownership-audit.md#cap) với [52](52-ui-user.md).

Mở rộng cùng Verifier. Đối chiếu bản đã lưu và thẻ, cảnh báo, xưng hô, F-08. Không phát nháp.

## Tiêu chí nghiệm thu

- [x] Đầu ra có cấu trúc gắn từng câu pháp lý với Claim và `evidence_refs`. Bác câu thừa không có căn cứ, tham chiếu lạ, sai phiên bản, số, ngày, hiệu lực, đối tượng, đơn vị, điều kiện hoặc ngoại lệ. Đối chiếu cả nghĩa từng Claim dù số liệu khớp. Kiểm kết quả qua các phần kết luận, điểm chính, phần thiếu và liên hệ khi có. Cấu trúc `blocks` kèm `claim_ids` theo API_DESIGN §5 là PROPOSED.
- [x] Giữ một Claim đúng làm đối chứng, thử riêng sai số và sai nghĩa. Trong hạn mức, sửa hoặc bỏ phần lỗi, sinh và kiểm lại toàn bộ. Nếu không thể bổ sung nữa, chỉ trả `PARTIAL` kèm giới hạn khi còn phần đạt, hết phần đạt thì `ABSTAINED` với lý do phù hợp.
- [x] Kiểm bắt buộc không chạy được thì không mặc định đạt. Lỗi công cụ bắt buộc trả `UNAVAILABLE`. Nếu đã có Evidence Judge, tắt hoặc lỗi vẫn dùng quy tắc, không cho Judge nâng quyết định. Không cờ nào bỏ qua Answer Verifier.
- [x] Trước khi toàn bộ đạt, chỉ báo tiến trình thực tế cùng sự kiện điều khiển. Sau đó mới phát `answer.delta` có `segment_id`, `claim_ids` và `citations`. Quyết định `ANSWER` lưu và phát `ANSWERED`, `ABSTAIN` thành `ABSTAINED`. Không thu hồi, không để nội dung lỗi lọt qua lịch sử, log hoặc SSE.
- [x] Tự xưng “Trợ lý”, mặc định “Anh/Chị” hoặc trung tính, tôn trọng tùy chỉnh, không hỏi giới tính. Khi đủ căn cứ ưu tiên kết luận trước. Hiển thị an toàn và nêu giả định ảnh hưởng kết quả.
- [x] Với `ANSWER` và `PARTIAL` có kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng, hệ thống gắn khuyến cáo cố định, không để LLM tự viết. Dùng mẫu thử cho kiểm thử, câu chữ chính thức TBD. Kiểm đối chứng câu chỉ tra nguyên văn.

## Comments

### 27/12/2026 · Nghiệm thu S1 và S3

Nhánh `feat/21-verified-scenario` từ `origin/master` tại `ae07128` đã gồm Ticket 20. [Bằng chứng, ca kiểm, lệnh chạy và giới hạn](../evidence/21/README.md).

1. **AC1 đạt.** Answer Verifier đọc lại căn cứ, kiểm phiên bản, hiệu lực, số và đơn vị, đối tượng, điều kiện, ngoại lệ, liên hệ và hỗ trợ ngữ nghĩa từng Claim. Loại câu thừa và Claim phụ thuộc khi thiếu căn cứ đi kèm. Giữ API hiện có, `blocks` vẫn PROPOSED.
2. **AC2 đạt.** Đối chứng đúng, sai số, đúng số sai nghĩa và các bản sửa. Kiểm lại toàn bộ bản sửa. Khi hết lượt, chỉ trả phần độc lập đã đạt kèm giới hạn hoặc `ABSTAINED` nếu hết phần đạt.
3. **AC3 đạt.** Lỗi nguồn, lỗi kiểm và báo cáo ngữ nghĩa thiếu, thừa, trùng mã đều trả `UNAVAILABLE`. Không dùng lại phần cũ để che lỗi kiểm bắt buộc.
4. **AC4 đạt.** Đã đối chiếu tiến trình, `answer.delta`, `claim_ids`, `segment_id`, `citations` và trạng thái kết thúc với lịch sử. Không thấy nội dung nháp trong SSE, lịch sử và log kiểm thử. Chromium tải lại đúng [trả đủ](../evidence/21/answered.png), [trả một phần](../evidence/21/partial.png) và [nguyên văn](../evidence/21/quote.png).
5. **AC5 đạt.** Kết luận đứng trước điểm chính, nêu giả định ảnh hưởng kết quả. Kiểm xưng Trợ lý, mặc định Anh/Chị, trung tính và Thầy/Cô theo hồ sơ.
6. **AC6 đạt.** Hệ thống gắn mẫu F-08 cho kết luận thuộc diện khuyến cáo trên `ANSWERED` và `PARTIAL`. Tra nguyên văn không gắn mẫu. Câu chữ chính thức vẫn TBD.

Pytest đạt 513/515 ở lượt toàn bộ. Đã sửa hai lỗi và kiểm lại các nhóm ảnh hưởng. Đối chiếu từng mã ca có 533/533 ca hiện tại đạt qua các lượt. Playwright 229/229, Node 21/21, kiểm tĩnh và build đạt. Đã xử lý phát hiện từ rà soát độc lập. Chỉ dùng fixture, adapter giả và Verifier thật. Kiểm ngữ nghĩa vẫn EXPERIMENTAL. Không dùng dataset thật hay Local LLM.

### 27/12/2026 · Review độc lập trước PR

- **Standards Review.** Đã sửa mất dấu Claim cần sửa, trùng nội dung khác mã hoặc dấu câu, phát lại Claim vừa bị bác, mất phần độc lập và báo thiếu phần đã phục hồi. Verifier trả sai mã ở lần gọi cuối dẫn đến `UNAVAILABLE`.
- **Spec Compliance Review.** Đã kiểm lại AC1–AC6 sau khi siết đối tượng, điều kiện, chu kỳ định mức, căn cứ ưu tiên và khuyến cáo F-08 cho quyền nghỉ, tiền thưởng. Hai phần review lại không còn phát hiện chặn nghiệm thu.
- [Bằng chứng và kết quả chọn lọc](../evidence/21/README.md#review-độc-lập-trước-pr-ngày-27122026) gồm S1 qua SSE và lịch sử, S3 và kiểm tĩnh. Bản gửi PR thu thập 554 ca pytest. Mốc 533 ca ở trên thuộc giai đoạn triển khai. Dùng GitHub Actions để xác nhận toàn bộ trên PR và sau squash merge.
