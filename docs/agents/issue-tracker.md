# Issue tracker: Local Markdown

Issue và spec của repo này được lưu dưới dạng file markdown trong `.scratch/`.

## Quy ước

- Mỗi feature một thư mục: `.scratch/<feature-slug>/`
- Spec nằm ở `.scratch/<feature-slug>/spec.md`
- Mỗi ticket triển khai là một file riêng tại `.scratch/<feature-slug>/issues/<NN>-<slug>.md`, đánh số từ `01`; không gộp nhiều ticket vào một file
- Trạng thái triage ghi bằng dòng `Status:` ở gần đầu mỗi file issue, nhận một trong các giá trị:
  - `needs-triage`: cần người phụ trách đánh giá
  - `needs-info`: đang chờ thêm thông tin
  - `ready-for-agent`: đã mô tả đầy đủ, agent có thể tự làm
  - `ready-for-human`: cần người thực hiện
  - `wontfix`: sẽ không xử lý
- Bình luận và lịch sử trao đổi ghi thêm vào cuối file, dưới mục `## Comments`

## Khi skill yêu cầu "publish to the issue tracker"

Tạo file mới trong `.scratch/<feature-slug>/` (tạo thư mục nếu chưa có).

## Khi skill yêu cầu "fetch the relevant ticket"

Đọc file theo đường dẫn được chỉ định. Người dùng thường đưa trực tiếp đường dẫn hoặc số issue.

## Wayfinding operations

Dùng cho `/wayfinder`. **Map** là một file, mỗi ticket là một file **child**.

- **Map**: `.scratch/<effort>/map.md` (phần thân gồm Notes / Decisions-so-far / Fog).
- **Child ticket**: `.scratch/<effort>/issues/NN-<slug>.md`, đánh số từ `01`, câu hỏi nằm trong phần thân. Dòng `Type:` ghi loại ticket (`research`/`prototype`/`grilling`/`task`); dòng `Status:` ghi `claimed`/`resolved`.
- **Blocking**: dòng `Blocked by: NN, NN` ở gần đầu file. Ticket được mở khóa khi mọi file nó liệt kê đều `resolved`.
- **Frontier**: quét `.scratch/<effort>/issues/` tìm các file đang mở, không bị chặn và chưa có ai nhận; file có số nhỏ nhất được chọn trước.
- **Claim**: đặt `Status: claimed` và lưu file trước khi bắt đầu làm.
- **Resolve**: ghi câu trả lời dưới mục `## Answer`, đặt `Status: resolved`, rồi thêm một con trỏ ngữ cảnh (tóm tắt + link) vào phần Decisions-so-far trong `map.md`.
