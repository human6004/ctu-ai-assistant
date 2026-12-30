# Spec: CTU AI Assistant — MVP (P1–P6)

Status: ready-for-agent

Nguồn chuẩn: `AGENTS.md`, `README.md`, `GLOSSARY.md`, toàn bộ `docs/` (gồm ADR-0001 đến ADR-0005, ROADMAP, OPEN_QUESTIONS) sau phiên grill-me kết thúc 12/12/2026. Spec này tổng hợp, không thay thế tài liệu. Khi spec và tài liệu khác nhau, ADR và tài liệu chuyên đề thắng; điểm khác nhau đã phát hiện được ghi ở mục "Further Notes".

Nhãn trạng thái giữ nguyên theo tài liệu: `CONFIRMED`, `PROPOSED`, `TBD`, `EXPERIMENTAL`, `DEFERRED`. Mục không ghi nhãn trong spec mang nhãn của tài liệu nguồn được dẫn bên cạnh.

## Problem Statement

Cán bộ, giảng viên Trường Đại học Cần Thơ cần tra cứu quy định về giảng dạy, tiền lương, nghiên cứu khoa học, thanh toán, nghỉ phép, thủ tục hành chính và nhiều hoạt động khác. Quy định nằm rải rác trong văn bản Nhà nước, văn bản chung của CTU và văn bản riêng của từng đơn vị. Văn bản thường bị sửa đổi, bổ sung, thay thế; có điều khoản chuyển tiếp; áp dụng cho đối tượng và đơn vị khác nhau.

Từ phía người dùng:

- Cán bộ không rành tên văn bản, hỏi theo tình huống ("đi hội thảo 3 ngày được thanh toán những khoản nào?") và cần biết: căn cứ ở đâu, có áp dụng cho mình không, nộp hồ sơ gì, cho đơn vị nào, thời hạn bao lâu.
- Tra cứu thủ công tốn thời gian và dễ dùng nhầm văn bản đã hết hiệu lực.
- Chatbot RAG thông thường khó chọn đúng phiên bản theo thời điểm, khó lần theo căn cứ, và dễ kết luận khi thiếu căn cứ. Với trợ lý pháp lý, trả lời sai một cách tự tin nguy hiểm hơn từ chối.
- Cán bộ lo câu trả lời dùng văn bản cũ và lo dữ liệu cá nhân bị lưu ngoài ý muốn.
- Cán bộ pháp chế cần kiểm tra văn bản nào sửa đổi văn bản nào, từ ngày nào, dữ liệu trên hệ thống có khớp bản gốc không, và cần xem câu hỏi bị người dùng báo sai mà không đọc toàn bộ hội thoại cá nhân.
- Quản trị viên cần hệ thống chạy ổn định, quản lý tài khoản, cấu hình mô hình, phát hành và rollback đồ thị tri thức.

## Solution

Một nguyên mẫu chatbot (CONFIRMED, A-02) hỏi đáp văn bản pháp luật, quy định, quy chế và quy trình nghiệp vụ của CTU, dựa trên Agentic Knowledge Graph kết hợp local LLM (CONFIRMED, G2). Hệ thống là công cụ hỗ trợ tra cứu, không thay thế thẩm quyền quyết định của phòng pháp chế (CONFIRMED, C-07). Câu trả lời là thông tin tham khảo có căn cứ.

Từ phía người dùng:

- Hỏi bằng tiếng Việt tự nhiên trên Web và ứng dụng Android, hai kênh tương đương, dùng chung tài khoản, lịch sử hội thoại và memory (CONFIRMED, J-02, C-12).
- Trong lúc xử lý, người dùng chỉ thấy tiến trình. Câu trả lời chỉ hiển thị sau khi toàn bộ đã qua kiểm chứng; không có kết luận hiển thị rồi sửa lại (CONFIRMED, P9, F-04 H1).
- Mỗi nhận định có trích dẫn do hệ thống gắn, trỏ tới đơn vị pháp luật, phiên bản và nguyên văn cụ thể; câu trả lời xét hiệu lực tại một mốc thời gian và xét đối tượng, đơn vị áp dụng (CONFIRMED, G3).
- Thiếu dữ kiện thì hỏi lại đúng dữ kiện đó; thiếu căn cứ thì trả lời một phần hoặc không kết luận, kèm hướng dẫn liên hệ đơn vị có thẩm quyền (CONFIRMED, G4).
- Hệ thống nhớ ngữ cảnh trong hội thoại và tự ghi một số loại thông tin được phép giữa các hội thoại; người dùng xem, xuất, xóa dữ liệu của mình trong Cài đặt tài khoản (CONFIRMED, G-01, G-03).
- LEGAL_OFFICER và ADMIN quản lý văn bản, kiểm tra dữ liệu, chạy Builder, xác nhận nội dung Graph Release; ADMIN kích hoạt và rollback release, quản lý tài khoản, cấu hình mô hình, giám sát (CONFIRMED, C-01, C-06).
- Chạy chính bằng local model; API model chỉ để test luồng trên bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, không tự động fallback sang cloud (CONFIRMED, ADR-0001).

## User Stories

### Hỏi đáp (mọi vai trò, Web và Mobile)

1. Là cán bộ, giảng viên (USER), tôi muốn đăng nhập bằng tài khoản do ADMIN cấp, để dùng hệ thống mà không phải tự đăng ký.
2. Là USER, tôi muốn hỏi bằng tiếng Việt tự nhiên theo tình huống của mình, để không cần biết tên hay số hiệu văn bản.
3. Là USER, tôi muốn thấy hệ thống đang ở giai đoạn nào (hiểu câu hỏi, tìm căn cứ, kiểm tra hiệu lực, sinh câu trả lời, kiểm chứng), để biết hệ thống vẫn đang làm việc trong lúc chờ.
4. Là USER, tôi muốn chỉ thấy nội dung đã qua kiểm chứng, để không đọc phải kết luận bị thu hồi hay sửa lại sau đó.
5. Là USER, tôi muốn mỗi nhận định trong câu trả lời có trích dẫn tới điều khoản, phiên bản và nguyên văn, để tự kiểm tra được căn cứ.
6. Là USER, tôi muốn câu trả lời nêu mốc thời gian đã dùng để xét hiệu lực (FR-QA-17, PROPOSED), để biết kết luận đúng tại ngày nào.
7. Là USER, tôi muốn hỏi về một sự việc đã xảy ra trong quá khứ và được trả lời theo phiên bản có hiệu lực tại thời điểm sự việc (`event_date`), để không bị áp quy định mới cho việc cũ.
8. Là USER, tôi muốn hệ thống xét điều khoản chuyển tiếp liên quan và nói rõ khi cần thêm dữ kiện thời điểm, để biết quy định cũ hay mới áp dụng cho trường hợp của mình.
9. Là USER, tôi muốn được hỏi lại đúng dữ kiện còn thiếu xuất phát từ điều kiện trong căn cứ (ví dụ thâm niên), để không bị hỏi những câu thừa.
10. Là USER, tôi muốn trả lời câu hỏi làm rõ và để lượt xử lý tiếp tục từ chỗ đã dừng, để không phải hỏi lại từ đầu.
11. Là USER, tôi muốn hệ thống không hỏi lại dữ kiện tôi đã nêu trong hội thoại, để cuộc trao đổi không lặp.
12. Là USER, tôi muốn nhận câu trả lời một phần (`PARTIAL`) nêu rõ phần nào chưa đủ căn cứ, để dùng được phần đã chắc chắn.
13. Là USER, tôi muốn hệ thống không kết luận (`ABSTAIN`) và nói lý do khi thiếu căn cứ, ngoài phạm vi hoặc có mâu thuẫn chưa giải quyết, thay vì đoán.
14. Là USER, tôi muốn phân biệt được "hệ thống đang lỗi" (`UNAVAILABLE`) với "không tìm thấy quy định", để không hiểu nhầm rằng không có quy định.
15. Là USER, tôi muốn được hướng dẫn liên hệ đơn vị có thẩm quyền khi câu trả lời chưa đủ căn cứ, có mâu thuẫn hoặc cần diễn giải chuyên môn, để biết hỏi tiếp ở đâu.
16. Là USER, tôi muốn biết đơn vị được nêu là đơn vị được văn bản giao hay chỉ là đầu mối gợi ý, để đánh giá đúng mức tin cậy.
17. Là USER, tôi muốn thấy điện thoại, email, địa chỉ của đơn vị khi dữ liệu có, và chỉ thấy tên đơn vị khi dữ liệu không có, để liên hệ được ngay mà không nhận thông tin bịa.
18. Là USER, tôi muốn hỏi nối tiếp ("Thế còn giảng viên tập sự thì sao?") và được hiểu đúng, để trao đổi tự nhiên.
19. Là USER, tôi muốn hỏi một câu nhiều vế và được trả lời từng vế, kể cả khi chỉ một vế đủ căn cứ, để không phải tách câu hỏi thủ công.
20. Là USER, tôi muốn câu trả lời phân biệt quy định chung của CTU với quy định riêng của đơn vị tôi, để biết quy định nào thuộc cấp nào.
21. Là USER, tôi muốn các giả định lấy từ hồ sơ tài khoản hoặc memory được nêu rõ trong câu trả lời, để sửa ngay nếu sai.
22. Là USER, khi hỏi thay đồng nghiệp, tôi muốn đối tượng tôi nêu trong câu hỏi được ưu tiên hơn hồ sơ của tôi, để câu trả lời đúng người.
23. Là USER, khi các văn bản quy định khác nhau, tôi muốn hệ thống chỉ xác định quy định áp dụng khi có đủ căn cứ và quy tắc suy luận đã xác minh, còn không thì trình bày các quy định, cảnh báo xung đột và hướng dẫn liên hệ (FR-QA-18).
24. Là USER, tôi muốn hỏi về thủ tục, hồ sơ, biểu mẫu và nhận các bước có căn cứ kèm đơn vị thực hiện nếu căn cứ có, để chuẩn bị hồ sơ đúng.
25. Là USER, tôi muốn hệ thống ghi rõ khi danh sách bước hoặc thành phần hồ sơ chưa đầy đủ, để không bỏ sót một bước do hệ thống lặng lẽ lược đi.
26. Là USER, tôi muốn hỏi "việc này do đơn vị nào phụ trách" và nhận các đơn vị có chức năng, nhiệm vụ tương ứng kèm căn cứ, để gửi hồ sơ đúng nơi.
27. Là USER, khi câu hỏi cần văn bản được dẫn chiếu nhưng chưa có trong dữ liệu, tôi muốn thấy dẫn chiếu đã xác minh và lời khuyên tra bản chính thức, để không nhận nội dung suy diễn.
28. Là USER, tôi muốn câu khuyến cáo pháp lý cố định do hệ thống gắn vào câu trả lời có kết luận về quyền lợi, nghĩa vụ hoặc điều kiện hưởng, để nhớ đây là thông tin tham khảo.
29. Là USER, tôi muốn Trợ lý xưng hô lịch sự ("Anh/Chị" hoặc trung tính) và tùy chỉnh được cách xưng hô, mà không bị hỏi giới tính.
30. Là USER, tôi muốn tra theo số ký hiệu hoặc "Điều n" và nhận nguyên văn nhanh, để không chờ qua các bước suy luận không cần thiết.
31. Là USER, tôi muốn câu hỏi đơn giản được trả lời qua đường xử lý trực tiếp, để độ trễ thấp.
32. Là USER, tôi muốn dừng một lượt đang chạy, để không chờ khi đã hỏi nhầm.
33. Là USER, khi mất kết nối, tôi muốn kết nối lại và xem tiếp các sự kiện của lượt đang chạy mà lượt đó không bị chạy lại; nếu lượt đã xong, tôi muốn thấy kết quả đã lưu.
34. Là USER, khi mạng chập chờn làm tôi gửi lại cùng câu hỏi, tôi muốn hệ thống không tạo hai lượt hỏi.
35. Là USER, tôi muốn lời chào hỏi và câu ngoài phạm vi được phản hồi phù hợp, để biết hệ thống hỗ trợ được gì.
36. Là USER, tôi muốn hệ thống không dùng kiến thức sẵn có của LLM hay tìm Internet làm căn cứ, để mọi kết luận đều truy nguyên được về văn bản đã phát hành.
37. Là USER, tôi muốn biểu mẫu chưa xác định nguồn hoặc hiệu lực được hiển thị kèm cảnh báo, để không dùng nhầm mẫu cũ.
38. Là USER, khi nội dung sửa đổi do hệ thống ghép chưa được xác minh, tôi muốn thấy cả điều khoản gốc và điều khoản sửa đổi, để tự đọc nguyên văn.
39. Là USER, khi từ ngữ tôi dùng khớp với một phiên bản cũ, tôi muốn được ghi chú rằng phiên bản áp dụng tại mốc đã xét là phiên bản khác.
40. Là USER, tôi muốn hệ thống không đổi kết luận chỉ vì tôi phản bác, mà nêu lại căn cứ nếu tìm lại vẫn ra cùng căn cứ (PROPOSED).

### Xem căn cứ và tra cứu văn bản

41. Là USER, tôi muốn chạm vào trích dẫn để xem nguyên văn điều khoản, tên văn bản, số hiệu, ngày ban hành, tình trạng hiệu lực tại mốc đã xét và các văn bản sửa đổi liên quan.
42. Là USER, tôi muốn mở tệp gốc của văn bản từ màn hình căn cứ khi tệp được phép hiển thị.
43. Là USER, trên Web tôi muốn xem chi tiết căn cứ ở khung bên cạnh hội thoại (PROPOSED), để đọc căn cứ mà không rời câu trả lời.
44. Là USER, tôi muốn tìm văn bản đã phát hành theo từ khóa, số hiệu, lĩnh vực và lọc theo hiệu lực.
45. Là USER, tôi muốn xem nội dung một điều khoản tại một ngày cụ thể, để đối chiếu quy định ở các thời điểm khác nhau.

### Lịch sử hội thoại và đồng bộ kênh

46. Là USER, tôi muốn xem, tìm, đổi tên và xóa hội thoại của mình.
47. Là USER, khi xóa một hội thoại, tôi muốn toàn bộ tin nhắn và trạng thái nội bộ của agent cho hội thoại đó bị xóa ngay.
48. Là USER, tôi muốn xuất lịch sử hội thoại của mình (toàn bộ hoặc theo hội thoại).
49. Là USER, tôi muốn bắt đầu hỏi trên điện thoại rồi mở Web và thấy cùng danh sách hội thoại, nội dung và memory sau khi mở hoặc tải lại.
50. Là USER, khi một lượt đang chạy trên kênh khác, tôi muốn thấy trạng thái "đang xử lý" và theo dõi tiếp tiến trình của lượt đó.
51. Là USER, khi mở lại hội thoại cũ, tôi muốn thấy câu trả lời cũ dựa trên dữ liệu ngày nào và được cảnh báo nếu dữ liệu đã thay đổi.
52. Là USER, tôi muốn mọi câu hỏi nối tiếp được truy xuất và kiểm chứng lại trên release hiện hành, để không bị dùng lại câu trả lời cũ làm căn cứ.

### Memory và dữ liệu cá nhân

53. Là USER, tôi muốn hệ thống tự ghi nhớ vai trò công tác, đơn vị, sở thích trình bày và chủ đề tôi đang theo dõi mà không hỏi xác nhận từng lần, để không phải nhắc lại ở hội thoại mới.
54. Là USER, tôi muốn xem danh sách mục Long-term Memory đang lưu trong Cài đặt tài khoản.
55. Là USER, tôi muốn xóa từng mục hoặc toàn bộ Long-term Memory, và việc xóa có hiệu lực ngay.
56. Là USER, tôi muốn hệ thống không bao giờ ghi CCCD, số điện thoại, email cá nhân, địa chỉ nhà, số tài khoản, mức lương cá nhân, thông tin sức khỏe, kỷ luật, khiếu nại, mật khẩu hay OTP vào Long-term Memory.
57. Là USER, tôi muốn memory chỉ được dùng như giả định về người hỏi, không bao giờ làm căn cứ pháp lý.
58. Là USER, tôi muốn không tài khoản nào khác đọc được hội thoại, trạng thái agent hay memory của tôi, kể cả ADMIN theo mặc định.
59. Là USER, tôi muốn được thông báo về việc xử lý dữ liệu (mục đích, loại dữ liệu, thời hạn, quyền xem/xuất/xóa) khi đăng nhập lần đầu.
60. Là USER, tôi muốn dữ liệu của mình tự bị xóa khi hết thời hạn lưu (mặc định 180 ngày cho hội thoại, 365 ngày cho Long-term Memory).
61. Là USER, tôi muốn hội thoại và memory của tôi không bị dùng làm dữ liệu đánh giá hay huấn luyện mô hình.

### Tài khoản và kênh Mobile

62. Là USER, tôi muốn tự sửa đơn vị và chức danh trong hồ sơ, biết rằng đây chỉ là gợi ý ngữ cảnh, không cấp quyền.
63. Là USER, tôi muốn đổi mật khẩu và đăng xuất.
64. Là USER, tôi muốn tài khoản được bảo vệ bằng giới hạn số lần đăng nhập sai và khóa tạm thời.
65. Là USER, tôi muốn cài ứng dụng Android từ tệp APK và trỏ ứng dụng tới địa chỉ Backend được cấu hình, không gắn cứng trong gói.
66. Là USER, tôi muốn phiên đăng nhập trên điện thoại được lưu trong kho bảo mật của hệ điều hành.

### Phản hồi câu trả lời

67. Là USER, tôi muốn đánh dấu một câu trả lời là sai và để agent tự tìm lại căn cứ, rồi trả lời lại nếu đủ căn cứ hoặc nói trung thực là không đủ căn cứ.
68. Là USER, trước khi gửi phản hồi, tôi muốn được báo rằng lượt được phản hồi sẽ được LEGAL_OFFICER hoặc ADMIN xem, và chỉ lượt đó, không phải các lượt khác của hội thoại.
69. Là USER, tôi muốn gửi kèm ghi chú (đúng/sai, thiếu căn cứ, góp ý) với phản hồi.

### Cán bộ pháp chế (LEGAL_OFFICER), trên Web

70. Là LEGAL_OFFICER, tôi muốn hỏi đáp như USER trên cả Web và Mobile.
71. Là LEGAL_OFFICER, tôi muốn xem trang tổng quan: số văn bản, release đang hoạt động, phản hồi chờ xử lý, cảnh báo.
72. Là LEGAL_OFFICER, tôi muốn xem danh sách văn bản có bộ lọc, upload tệp gốc và nhập hoặc sửa metadata (loại, số ký hiệu, trích yếu, cơ quan ban hành, người ký, các ngày, tình trạng hiệu lực, lĩnh vực, phạm vi áp dụng).
73. Là LEGAL_OFFICER, tôi muốn khai báo và kiểm tra tác động pháp lý (văn bản hoặc điều khoản gây tác động, đích, loại, ngày áp dụng), để bổ sung dữ liệu khi dataset thiếu.
74. Là LEGAL_OFFICER, tôi muốn xem chi tiết văn bản: cấu trúc điều khoản, dòng thời gian phiên bản, tác động vào và ra, điều khoản chuyển tiếp.
75. Là LEGAL_OFFICER, tôi muốn kiểm tra quan hệ pháp lý (căn cứ, dẫn chiếu, hướng dẫn, sửa đổi, thay thế, bãi bỏ) và thấy cảnh báo cho quan hệ chưa kiểm tra hoặc cạnh nguồn chưa phân loại.
76. Là LEGAL_OFFICER, tôi muốn đối chiếu nguyên văn trên hệ thống với tệp gốc và xem danh sách lỗi kiểm tra.
77. Là LEGAL_OFFICER, tôi muốn thấy dấu "đã sửa, chưa phát hành" khi metadata đã đổi nhưng release đang phục vụ còn giá trị cũ.
78. Là LEGAL_OFFICER, tôi muốn xác minh đối tượng, điều kiện áp dụng và bước quy trình do Local LLM đề xuất trước khi chúng được dùng để kết luận.
79. Là LEGAL_OFFICER, tôi muốn xem hàng đợi phản hồi chỉ gồm lượt được phản hồi (câu hỏi gốc, câu hỏi đã viết lại, câu trả lời, căn cứ đã dùng, `release_id`, ghi chú).
80. Là LEGAL_OFFICER, tôi muốn phân loại phản hồi (lỗi dữ liệu, lỗi truy xuất, lỗi diễn giải, ngoài phạm vi) và ghi chú xử lý, để lỗi dữ liệu được sửa trong release kế tiếp và lỗi hệ thống được chuyển cho quản trị.
81. Là LEGAL_OFFICER, tôi muốn chạy Builder để dựng release staging.
82. Là LEGAL_OFFICER, tôi muốn xem báo cáo xác minh và báo cáo khác biệt (văn bản mới, phiên bản mới, tác động mới, quan hệ bị mất) giữa release mới và release đang phục vụ.
83. Là LEGAL_OFFICER, tôi muốn xác nhận nội dung một release đã `Verified`, chuyển sang `Approved`.
84. Là LEGAL_OFFICER, tôi không được kích hoạt hay rollback release, để thao tác vận hành nằm ở ADMIN.
85. Là LEGAL_OFFICER, tôi muốn xem audit log liên quan văn bản (PROPOSED).
86. Là LEGAL_OFFICER, tôi muốn xem tóm tắt và thống kê văn bản theo lĩnh vực và hiệu lực (FR-LO-06, Could-have).

### Quản trị viên (ADMIN), trên Web

87. Là ADMIN, tôi muốn dùng toàn bộ chức năng nghiệp vụ pháp chế của LEGAL_OFFICER.
88. Là ADMIN, tôi muốn tài khoản ADMIN đầu tiên được tạo sẵn khi cài đặt.
89. Là ADMIN, tôi muốn tạo tài khoản USER và LEGAL_OFFICER (email, mật khẩu ban đầu, vai trò, đơn vị, chức danh), đổi vai trò, khóa và mở tài khoản.
90. Là ADMIN, tôi muốn chuyển sang chế độ USER để xem giao diện như người dùng thường và chuyển lại được; chế độ này chỉ đổi giao diện, không đổi quyền.
91. Là ADMIN, tôi muốn kích hoạt release `Approved`, và các lượt đang chạy vẫn dùng release cũ cho tới khi xong.
92. Là ADMIN, tôi muốn rollback về release trước đó trong vài giây khi phát hiện sự cố.
93. Là ADMIN, tôi muốn tự làm cả bước xác nhận và bước kích hoạt ở giai đoạn luận văn, với người và thời điểm mỗi bước được ghi vào descriptor và audit log.
94. Là ADMIN, tôi muốn xem cây đơn vị theo thời điểm (từ release, chỉ đọc), sửa thông tin vận hành (tên hiển thị, liên hệ) và gán đơn vị liên hệ mặc định theo chủ đề từ danh sách có sẵn.
95. Là ADMIN, tôi muốn tạo đề xuất thay đổi cơ cấu tổ chức kèm căn cứ, đi qua xác minh và Graph Release, để cơ cấu pháp lý không bị sửa tay.
96. Là ADMIN, tôi muốn cấu hình model profile theo vai trò (router, planner, generator, judge, embedding, reranker), endpoint và kiểm tra kết nối, chọn API model hoặc local model.
97. Là ADMIN, tôi muốn hệ thống không tự chuyển sang API model khi local model lỗi.
98. Là ADMIN, tôi muốn trang giám sát cơ bản: sức khỏe dịch vụ, độ trễ p50/p95 từ vết run, GPU và KV cache khi model server đang bật, hàng đợi.
99. Là ADMIN, tôi muốn xem tác vụ Builder và embedding với tiến độ và log.
100. Là ADMIN, tôi muốn tra cứu audit log.
101. Là ADMIN, tôi muốn sao lưu và khôi phục bằng script, bản sao lưu được mã hóa và lưu ngoài volume đang chạy. Khi khôi phục bản cũ, dữ liệu người dùng đã yêu cầu xóa vẫn phải được loại bỏ trước khi mở lại hệ thống.
102. Là ADMIN, tôi muốn job dọn dữ liệu hết hạn và bản lưu snapshot không còn hội thoại tham chiếu chạy tự động.
103. Là ADMIN, tôi muốn chỉ thấy số liệu tổng hợp, log kỹ thuật đã che và lượt người dùng chủ động gửi kèm phản hồi, không thấy nội dung hội thoại hay memory khác của người khác.
104. Là ADMIN, tôi muốn thông báo trong ứng dụng khi có release mới (số văn bản mới, được sửa đổi, lấy từ diff release; C-10, Could-have).

### Tác giả luận văn (vận hành, phát triển, thực nghiệm)

105. Là tác giả, tôi muốn cung cấp snapshot dữ liệu đã chuẩn bị (manifest, hash) và nhận báo cáo lỗi theo từng bản ghi, để sửa dữ liệu phía dataset mà hệ thống không tự sửa.
106. Là tác giả, tôi muốn tài liệu bị hạn chế hoặc chưa xác định quyền sử dụng bị loại khỏi release và vector index, chỉ giữ metadata nếu metadata được phép công bố.
107. Là tác giả, tôi muốn quan hệ trong danh mục chưa ánh xạ được vẫn giữ nhãn gốc, đánh dấu cần xác minh và không dùng để suy luận hiệu lực.
108. Là tác giả, tôi muốn định danh văn bản và đơn vị pháp luật ổn định qua các snapshot, để trích dẫn cũ vẫn trỏ đúng.
109. Là tác giả, tôi muốn mỗi Graph Release bất biến và có descriptor đầy đủ (snapshot hash, schema fingerprint, plan hash, embedding model, cấu hình full-text, số node và quan hệ, báo cáo xác minh, người phê duyệt, người kích hoạt, phiên bản mã Builder).
110. Là tác giả, tôi muốn build thất bại không ảnh hưởng release đang phục vụ.
111. Là tác giả, tôi muốn Builder tái dùng embedding của nội dung không đổi khi model embedding không đổi, để build lại toàn bộ vẫn nhanh.
112. Là tác giả, tôi muốn bước xác minh chạy bộ câu hỏi năng lực trên đồ thị, để biết schema đã đáp ứng tập thử trước khi mở rộng toàn bộ dataset.
113. Là tác giả, tôi muốn mỗi run ghi vết đủ cho benchmark sau (độ trễ từng bước, số token, số lần gọi model, model id và phiên bản, `release_id`, cấu hình xử lý, trạng thái và mã lý do, kết quả Decision Policy) mà không chứa nội dung hội thoại.
114. Là tác giả, tôi muốn hệ thống có sẵn interface để sau này gắn công cụ đánh giá offline (chạy một bộ câu hỏi trên release và cấu hình cố định), còn công cụ và benchmark để DEFERRED.
115. Là tác giả, tôi muốn bật hoặc tắt bằng cấu hình những thành phần EXPERIMENTAL đã triển khai (reranker, Evidence Judge, LLM Planner, H3, biến thể full-text), để so sánh mà không sửa mã; không bắt buộc triển khai tất cả ngay.
116. Là tác giả, tôi muốn phát triển hằng ngày bằng API model với bộ thử riêng được phép gửi ra ngoài và chỉ bật Colab khi đánh giá hoặc demo, chuyển giữa hai chế độ chỉ bằng cấu hình.
117. Là tác giả, tôi muốn chạy toàn bộ hệ thống trừ LLM trên laptop Windows bằng Docker Compose, với endpoint LLM cấu hình được vì đổi theo phiên Colab.
118. Là tác giả, tôi muốn mở tunnel HTTPS tạm thời cho cán bộ dùng thử từ xa, chỉ lộ reverse proxy, bắt buộc đăng nhập và có rate limit.
119. Là tác giả, tôi muốn CI chạy lint, kiểm kiểu, test, kiểm build image và quét dependency khi push và mở pull request, không tải LLM lớn.

## Implementation Decisions

### Tiến trình và ranh giới module

- Hai tiến trình ứng dụng, chung một codebase Python, khác entrypoint (CONFIRMED, ADR-0004):
  - **API**: một ứng dụng FastAPI gồm module backend và module AI. Module backend gọi module AI qua interface Python trong tiến trình, không qua HTTP.
  - **Builder worker**: lấy job từ bảng job PostgreSQL, dựng Graph Release.
- Backend dùng Python/FastAPI (CONFIRMED, ADR-0003). Ranh giới: module backend không chứa logic AI, không truy vấn Neo4j; module AI không ghi đồ thị, không đọc bảng tài khoản và mật khẩu. Kỷ luật này giữ bằng kiểm tra import trong CI và tách schema PostgreSQL (`app`, `ai`) với repository riêng (PROPOSED).
- Dịch vụ triển khai: reverse proxy, web tĩnh, `api`, `kg-builder`, PostgreSQL, hai instance Neo4j Community (`neo4j-blue`, `neo4j-green`), một container embedding chạy CPU, `llm-server`.
- Client không bao giờ gọi trực tiếp module AI, Builder, Neo4j hay model server.

### Module backend

- **Auth & RBAC**: tài khoản riêng của hệ thống, không tự đăng ký; ADMIN đầu tiên tạo khi cài đặt (CONFIRMED, C-03). Mật khẩu băm Argon2id; access token ngắn hạn; refresh token xoay vòng, lưu dạng băm, thu hồi được; giới hạn số lần thử đăng nhập (PROPOSED). Web giữ refresh token trong cookie `HttpOnly`, `Secure`, `SameSite`, có chống CSRF; Mobile giữ token trong Keystore (PROPOSED).
- **Ba lớp quyền tách biệt**: quyền chức năng (RBAC theo vai trò), quyền phê duyệt nghiệp vụ, quyền truy cập dữ liệu cá nhân. Ma trận quyền chức năng theo FUNCTIONAL_DESIGN §2.1 (CONFIRMED). Không phân quyền theo từng văn bản (CONFIRMED, ADR-0002).
- **Ngữ cảnh người dùng**: module backend tạo `user_context` (định danh, đơn vị, chức danh) từ phiên đã xác thực, truyền trong tiến trình; không nhận định danh từ body client; không ký (ADR-0004). `user_context` dùng để cách ly memory và làm gợi ý phạm vi áp dụng, không lọc văn bản (ADR-0002).
- **Tài khoản và tổ chức**: ADMIN tạo, đổi vai trò, khóa, mở tài khoản. Người dùng tự sửa đơn vị, chức danh. PostgreSQL giữ bản chiếu cây đơn vị nhận khi kích hoạt release và chỉ tự sửa thông tin vận hành (tên hiển thị, liên hệ, đơn vị liên hệ mặc định theo chủ đề). Định danh đơn vị `org_id` thống nhất giữa dataset, đồ thị và PostgreSQL; đơn vị chưa có căn cứ được đánh dấu riêng, chỉ dùng cho tài khoản (CONFIRMED, B-08, C-11).
- **Hội thoại và cổng SSE**: lưu hội thoại, tin nhắn, trích dẫn; tin nhắn trợ lý lưu `status`, `as_of`, `release_id`, câu hỏi đã viết lại, model profile đã dùng. Nhận luồng sự kiện từ module AI và phát SSE cho client; run tiếp tục ở server khi client ngắt kết nối.
- **Memory API**: xem, xóa từng mục, xóa toàn bộ Long-term Memory của chính mình; không có API bật/tắt ghi nhớ (CONFIRMED, G-01).
- **Document Management (registry)**: lưu tệp gốc (content-addressed theo SHA-256), metadata khai báo, quyền sử dụng, trạng thái xác minh, tác động khai báo bổ sung. Không parse văn bản. Nội dung pháp lý có cấu trúc đến từ snapshot (Phương án A, PROPOSED; B-06 còn mở). Mọi thay đổi chỉ thêm, không ghi đè; xóa do nhập sai là xóa mềm có lý do và audit; hết hiệu lực không phải xóa (CONFIRMED yêu cầu NFR-DT-01).
- **Phản hồi**: gắn với `message_id`, `release_id`, danh sách trích dẫn. Khi báo sai, module backend kích hoạt lượt tìm lại căn cứ trong module AI và đưa bản ghi vào hàng đợi rà soát; bản ghi chỉ chứa lượt được phản hồi (CONFIRMED, C-05). Phản hồi không tự sửa dữ liệu hay đồ thị.
- **Graph Release (phía registry)**: kích hoạt và rollback là thao tác của module backend trên con trỏ release active trong PostgreSQL; chỉ ADMIN; release phải ở `Approved` (kích hoạt) hoặc `Retired` (rollback). Không cần Builder. Backend bật, tắt container Neo4j rảnh qua Docker API hoặc script vận hành; cách làm cụ thể chọn khi viết mã (ADR-0005).
- **Job dispatch**: ghi job vào bảng job PostgreSQL; ADMIN và LEGAL_OFFICER được tạo job Builder (CONFIRMED, C-06).
- **Audit log**: chỉ ghi thêm; ghi đăng nhập, đổi mật khẩu, thay đổi tài khoản và vai trò, thay đổi văn bản và metadata, tạo build, xác nhận, kích hoạt, rollback, thay đổi cấu hình và model profile; mỗi bản ghi có ai, khi nào, hành động, đối tượng, kết quả, `request_id`; không chứa nội dung hội thoại.
- **Thời hạn lưu và job dọn** (CONFIRMED hướng, G-02): hội thoại, tin nhắn, tóm tắt, checkpoint 180 ngày kể từ hoạt động cuối; Long-term Memory 365 ngày kể từ cập nhật cuối; vết run 90 ngày; audit log 365 ngày. Giá trị đổi được bằng cấu hình. Người dùng xóa thì xóa ngay.
- **Thông báo xử lý dữ liệu lần đầu**: ghi `terms_accepted_at` trên hồ sơ tài khoản; câu chữ thông báo TBD.

### Module AI (LangGraph)

- **Conversation State** gồm các nhóm: định danh (`request_id`, `conversation_id`, `thread_id`, `user_ref`); `user_context`; câu hỏi (`question_original`, `question_standalone`, `intent`, `complexity`, `topic`); dữ kiện (`as_of`, `event_date`, `user_facts`, `profile_hints`); memory (`conversation_summary`, `memory_context`); kế hoạch (`task_plan`, `task_results`); căn cứ (`evidence_set`, `claims`, `required_facts`, `missing_facts`); kiểm chứng (`legal_check_result`, `citation_check_result`, `final_verification_result`); điều khiển (`decision`, các bộ đếm, `token_used`, `deadline`); đầu ra (`answer`, `status`, `abstain_reason`, `release_id`). Không lưu secret, toàn văn corpus hay toàn bộ lịch sử trong state (PROPOSED).
- **Luồng node** (PROPOSED, theo AI_PIPELINE §3): `load_context` → `understand_question` → `route` → một trong `respond_meta`/ABSTAIN out_of_scope, `direct_lookup`, `direct_retrieval`, `plan_tasks` → `dispatch_specialists` → `gather_results`, hoặc `clarify` → `evaluate_evidence` → `decision_policy` → `replan_targeted` / `clarify` / `generate_answer` / `abstain_with_reason` → `verify_answer` → `emit_verified` / `emit_verified` PARTIAL / ABSTAIN / UNAVAILABLE.
- **Cố định release**: mỗi run đọc con trỏ release active khi bắt đầu, giữ `release_id` và kết nối instance đó tới khi xong (CONFIRMED, E-07).
- **Router**: quy tắc trước (số ký hiệu, "Điều n", "Khoản k", yêu cầu trích nguyên văn, chào hỏi), sau đó Local LLM với structured output trả `intents` (nhiều ý định), `complexity`, `out_of_scope`, `slots`. Không huấn luyện classifier riêng. Ý định và Specialist chia theo nhiệm vụ xử lý, không theo chủ đề (CONFIRMED, F-01). Danh sách ý định ban đầu là PROPOSED, hiệu chỉnh theo câu hỏi mẫu.
- **Hiểu câu hỏi nối tiếp**: viết lại thành câu độc lập từ tóm tắt và các lượt gần nhất; giữ `user_facts`; hồ sơ tài khoản và memory là giá trị mặc định, phải nêu thành giả định khi ảnh hưởng kết luận; đối tượng nêu trong câu hỏi ưu tiên hơn hồ sơ.
- **Hybrid Planner** (CONFIRMED, F-07): Template Planner là baseline bắt buộc trong MVP; LLM Planner EXPERIMENTAL. Dùng chung Task Schema, Task Registry (loại nhiệm vụ với đầu vào, đầu ra, tiêu chí hoàn thành, công cụ được dùng), Plan Validator (DAG không vòng, phụ thuộc, đầu vào đủ, bao phủ yêu cầu) và Executor (song song khi độc lập, tuần tự khi phụ thuộc). Nhiệm vụ không có schema đầu ra không được dispatch. REPLAN tái dùng kết quả còn phù hợp. LLM Planner lỗi thì sửa trong hạn mức hoặc fallback Template. Planner không được bỏ qua Decision Policy và Answer Verifier.
- **Specialist** (PROPOSED, tên và ranh giới TBD): Retrieval, Temporal, Applicability, Procedure; Citation Verification dùng chung. Phần lớn chạy bằng công cụ và quy tắc; Applicability có thể dùng LLM để đối chiếu điều kiện tự do (EXPERIMENTAL).
- **Hybrid Retrieval**: bốn kênh Exact, Vector, Full-text, Graph Traversal (mặc định một bước theo allowlist); chuẩn hóa ứng viên theo định danh đơn vị pháp luật; gộp bằng RRF (`k` và top-K chọn trên tập hiệu chỉnh); Local Reranker EXPERIMENTAL, lỗi hoặc tắt thì giữ thứ tự RRF. Xử lý thời gian hai bước: tìm trên mọi phiên bản, quy về `LegalUnit`, chọn phiên bản đúng `as_of`. Đọc lại nguyên văn kèm ngữ cảnh cha (tiêu đề văn bản, chương, điều cha, khoảng hiệu lực). Ưu tiên quy định riêng của đơn vị người dùng, giữ quy định chung. Score truy xuất không bao giờ là bằng chứng.
- **Full-text tiếng Việt MVP** (CONFIRMED, F-06): tách âm tiết, giữ dấu, không lọc từ dừng, analyzer khai báo rõ khi tạo index; ưu tiên truy vấn cụm từ cho thuật ngữ pháp lý. Năm biến thể là EXPERIMENTAL.
- **Chọn phiên bản theo thời điểm** (PROPOSED): `as_of` là ngày người dùng nêu, hoặc `event_date`, mặc định ngày hỏi; chọn phiên bản có `effective_from ≤ as_of` và `effective_to` rỗng hoặc sau `as_of`; xét `TransitionRule`; dữ liệu thiếu hoặc mâu thuẫn trả `UNKNOWN`. Quy ước bao gồm hay không bao gồm ngày `effective_to` là TBD.
- **Legal Rules** (PROPOSED nhóm, CONFIRMED nguyên tắc E-03): Temporal, Applicability, Authority & conflict, Numeric & date. Không bao phủ hoặc thiếu dữ liệu trả `UNKNOWN`. Quy tắc suy luận pháp lý là dữ liệu có phiên bản và nguồn gốc gắn với release, không hard-code. LLM không tự phán quyết xung đột.
- **Decision Policy**: bảng quyết định xác định, có version, kiểm thử được (PROPOSED). Thứ tự ưu tiên: (1) công cụ bắt buộc lỗi → `UNAVAILABLE`; (2) ngoài phạm vi → `ABSTAIN` out_of_scope; (3) thiếu dữ kiện của người dùng có thể đổi kết luận sau khi đã tìm trong câu hỏi, state, Short-term và Long-term Memory, còn lượt hỏi lại → `CLARIFY`; (4) nhận định bắt buộc thiếu căn cứ từ nguồn, còn hạn mức → `RETRIEVE_MORE`; (5) mâu thuẫn chưa giải quyết → `PARTIAL` hoặc `ABSTAIN` conflict; (6) mọi nhận định bắt buộc `SUPPORTED`, Legal Rules và trích dẫn đạt → `ANSWER`; (7) một phần đủ, hết hạn mức → `PARTIAL`; (8) không nhận định nào đủ → `ABSTAIN` với `missing_data`, `unresolved_reference` hoặc `insufficient_evidence`. `PARTIAL` và `ABSTAIN` chỉ là kết quả sau vòng lặp agentic đầy đủ (CONFIRMED, F-03).
- **Evidence Judge và Answer Verifier** (CONFIRMED, F-05): Evidence Judge EXPERIMENTAL, tùy chọn, chỉ đề xuất hạ quyết định, hỏi làm rõ hoặc tìm thêm; lỗi hoặc tắt thì tiếp tục bằng quy tắc. Answer Verifier bắt buộc trong MVP, kiểm hỗ trợ ngữ nghĩa từng nhận định; phương pháp (quy tắc, Local LLM, NLI) EXPERIMENTAL. Kiểm chứng bắt buộc không chạy được thì nhận định không được coi là đạt. Generator, Judge, Verifier có thể dùng chung một Local LLM với prompt riêng.
- **Hỏi làm rõ**: xuất phát từ điều kiện trong căn cứ; mỗi lượt hỏi một hoặc vài dữ kiện; số lần có giới hạn; tạm dừng bằng interrupt; khi resume quay lại `understand_question` để cập nhật `user_facts` rồi định tuyến lại.
- **Sinh và kiểm chứng (H1, CONFIRMED F-04)**: sinh câu trả lời có cấu trúc (danh sách nhận định với loại và `evidence_refs`, phần diễn đạt gắn nhận định), không hiển thị. Kiểm xác định: trích dẫn tồn tại, đúng phiên bản; số liệu và ngày khớp nguyên văn; hiệu lực tại `as_of`; đối tượng, đơn vị, điều kiện khớp dữ kiện; mọi câu ánh xạ về nhận định có căn cứ. Sau đó Answer Verifier. Không đạt: sửa hoặc bỏ nhận định lỗi rồi sinh lại trong hạn mức; hết hạn mức còn nhận định đạt thì `PARTIAL`; không còn thì `ABSTAIN`. Quy trình, hồ sơ, biểu mẫu không được lặng lẽ bỏ bước. Chỉ sau khi toàn bộ đạt mới phát `answer.delta` (có thể chia nhiều sự kiện). Trích dẫn do hệ thống gắn theo `evidence_refs`.
- **Hướng dẫn liên hệ** (CONFIRMED, C-11): đơn vị trong căn cứ (có trích dẫn) → đầu mối gợi ý theo chủ đề do ADMIN cấu hình (ghi rõ là gợi ý) → nói chưa xác định được; không suy đoán tên đơn vị. Liên hệ lấy từ dataset, lưu ở PostgreSQL theo `Organization`, không đưa vào đồ thị (PROPOSED nơi lưu).
- **Căn cứ ngoài Graph Release** (CONFIRMED, F-03): không dùng kiến thức LLM, không tìm Internet; văn bản được dẫn chiếu nhưng chưa có thì chỉ nêu dẫn chiếu lấy từ quan hệ trong đồ thị. Mã lý do ghi vào vết run để làm Knowledge Gap Detection sau (PROPOSED, không bắt buộc MVP).
- **Tìm lại khi bị báo sai** (CONFIRMED, C-05): mở rộng truy xuất (tăng top-K, thêm traversal theo tác động và dẫn chiếu; PROPOSED), vẫn đi qua Decision Policy, Legal Rules, Citation Verification.
- **Nội dung câu trả lời** (PROPOSED cấu trúc; CONFIRMED văn phong F-08): kết luận ngắn khi đủ căn cứ; điểm chính kèm trích dẫn; mốc thời gian đã xét; giả định đã dùng; phần chưa đủ căn cứ; hướng dẫn liên hệ. Tự xưng "Trợ lý", mặc định "Anh/Chị" hoặc trung tính, tùy chỉnh được, không thu giới tính. Câu khuyến cáo là template hệ thống, gắn vào `ANSWER` và `PARTIAL` có kết luận về quyền lợi, nghĩa vụ, điều kiện hưởng; câu chữ template TBD. Nội dung LLM được render dạng văn bản an toàn (escape Markdown/HTML).
- **Budget** (CONFIRMED phải có, giá trị TBD): `max_iterations`, `max_tool_calls`, `max_parallel_tasks`, `max_graph_depth` (mặc định 1), `max_regenerations`, `max_candidates_per_channel`, `max_context_tokens`, `max_output_tokens`, `max_clarify_per_turn`, `deadline_ms`. Budget tracker độc lập, mọi node kiểm trước khi gọi công cụ hoặc LLM.
- **Tool Layer** (PROPOSED): `lookup_document`, `lookup_unit`, `hybrid_search`, `traverse`, `resolve_version`, `get_effects`, `check_applicability`, `get_procedure`, `find_competent_unit`, `read_source`, `verify_citation`. Mọi công cụ chỉ đọc, có schema vào ra, chỉ chạy mẫu truy vấn Neo4j đã đăng ký với tham số được kiểm, trong giao dịch đọc. LLM không sinh Cypher.
- **Xử lý lỗi**: Neo4j, embedding lỗi → `UNAVAILABLE`; LLM lỗi hoặc quá tải → `UNAVAILABLE` hoặc xếp hàng có timeout, không fallback cloud; structured output sai → thử lại có giới hạn rồi nhánh xác định hoặc `UNAVAILABLE`; reranker lỗi → giữ RRF; Specialist không bắt buộc lỗi → tiếp tục, ghi cảnh báo; người dùng hủy → hủy run và yêu cầu suy luận, lưu trạng thái.
- **Cờ cấu hình cho thành phần EXPERIMENTAL** (CONFIRMED, spec MVP): thành phần nào đã triển khai (reranker, Evidence Judge, LLM Planner, H3, biến thể full-text) thì bật/tắt được bằng cấu hình; khi tắt, luồng dùng phương án mặc định (quy tắc, thứ tự RRF, Template Planner, H1). Không bắt buộc triển khai tất cả trong MVP. Cấu hình đang dùng được ghi vào vết run.
- **Admission control** (PROPOSED): giới hạn số run đồng thời; hàng đợi có độ dài và thời gian chờ tối đa; đầy hoặc quá hạn trả `UNAVAILABLE` "hệ thống đang bận".

### Memory runtime

- Checkpointer `AsyncPostgresSaver`; `thread_id` một-một với `conversation_id`, không chứa thông tin cá nhân. Checkpoint, nội dung tin nhắn và giá trị memory mã hóa khi lưu bằng khóa ứng dụng (CONFIRMED hướng, G-01).
- Đưa ngữ cảnh vào lượt mới: N lượt gần nhất (N theo context window) và tóm tắt lượt cũ; nạp `memory_context`; viết lại câu hỏi; truy xuất và kiểm chứng lại từ đầu trên release hiện hành.
- Tóm tắt do Local LLM làm khi vượt ngưỡng token; giữ chủ đề, văn bản đã nhắc, dữ kiện đã nêu, câu hỏi còn mở; không ghi kết luận pháp lý như sự thật.
- Long-term Memory (CONFIRMED, G-03, G-07): sau mỗi lượt hoàn tất, Local LLM đề xuất mục ứng viên bằng structured output; chỉ giữ mục thuộc danh sách loại được phép (vai trò/đối tượng công tác, đơn vị khi khác hồ sơ, sở thích trình bày, chủ đề hoặc văn bản đang theo dõi); bỏ mục thuộc loại cấm hoặc sai schema; lọc thêm bằng mẫu regex. Ghi vào `PostgresStore` namespace `user:{user_id}`. Mỗi mục có khóa loại, giá trị, nguồn (`conversation_id`, `message_id`), thời điểm. Trùng khóa thì last-write-wins.
- Mọi truy vấn hội thoại, checkpoint, memory lọc theo `user_id` của phiên.

### Model Provider Abstraction

- Ports: `ChatModelPort` (generate, stream, structured), `EmbeddingPort`, `RerankerPort`. Model Registry giữ model profile (engine, endpoint, model id, quantization, context window, khả năng tool calling, JSON Schema output, streaming, tham số sinh) và model assignment theo vai trò. Adapters: OpenAI-compatible (vLLM, Ollama, llama.cpp server), embedding/rerank, API model chỉ để test luồng (PROPOSED cơ chế; CONFIRMED yêu cầu NFR-MT-01).
- Local model chạy chính. Chỉ test Cloud API với bộ dữ liệu thử nghiệm riêng được phép gửi ra ngoài, gồm cả câu hỏi, ngữ cảnh và căn cứ truy xuất. Tách cấu hình và kho thử khỏi dữ liệu đang phục vụ. Không dùng hội thoại hoặc memory thật, không tự fallback, không xây module quản lý quyền mới (CONFIRMED, ADR-0001, A-06, K-17).
- Mỗi run ghi provider, profile, model id và phiên bản. Model id cụ thể DEFERRED (F-02).
- Structured output luôn validate bằng Pydantic. Không phụ thuộc tính năng riêng của một engine trong logic nghiệp vụ.
- Giai đoạn luận văn: vLLM trên Colab Pro qua tunnel, Ollama dự phòng; cache trọng số trên Drive (CONFIRMED, H-01, H-05). Embedding chạy CPU trên laptop trong một container, API và Builder dùng chung (CONFIRMED). Đổi model embedding kéo theo release mới.

### Native Knowledge Graph Builder

- Do dự án tự xây dựng (CONFIRMED định hướng): Schema Manager, Input Validator, Mapping, Entity Resolution, Identity Manager, GraphPlan, Embedding, Native Writer, Verification & Readback, Graph Release. Chỉ dùng Neo4j Python Driver và Model Provider Abstraction.
- Luồng: validate input theo hợp đồng → mapping → entity resolution và cấp định danh ổn định → GraphPlan có hash → embedding (ghi model id, dimension vào plan) → preflight (đích staging, phạm vi, GraphLock) → ghi node theo lô (giao dịch, idempotent, `MERGE` theo định danh) → readback barrier → ghi quan hệ → xác minh → release descriptor. Cypher luôn có tham số; một writer trên một đích.
- **Hợp đồng tiếp nhận mức khái niệm** (PROPOSED; định dạng TBD theo B-01): manifest, thông tin văn bản, cây đơn vị pháp luật có nguyên văn và định vị nguồn, phiên bản nếu có, tác động, quan hệ khác, nhãn tổ chức/đối tượng/quy trình nếu có, liên hệ đơn vị, provenance, quyền sử dụng. Adapter tách dataset khỏi hợp đồng nội bộ; dataset đổi định dạng thì chỉ adapter đổi.
- **Quyền sử dụng** (CONFIRMED, K-19): ở bước validate, loại khỏi release và vector index mọi tài liệu bị hạn chế hoặc chưa xác định quyền; metadata được phép công bố thì giữ metadata, không nguyên văn, không chunk; không thì bỏ hẳn. Quyền phổ biến nội bộ không tự cấp quyền gửi Cloud API. Dùng bộ thử riêng theo ADR-0001. Cách khai báo quyền phổ biến vẫn TBD.
- **Ánh xạ quan hệ danh mục** (CONFIRMED, E-04): Căn cứ → `BASED_ON`; Dẫn chiếu → `CITES`; Hướng dẫn thi hành → `GUIDES`; Hợp nhất → `CONSOLIDATES` (không tạo tác động hiệu lực); Văn bản gốc của biểu mẫu → `ATTACHED_TO` hoặc `ISSUES_FORM`; Biểu mẫu sử dụng → `USES_FORM` (chỉ `REQUIRES_FORM` khi có căn cứ bắt buộc); Ban hành quy trình → `Procedure` `SOURCED_FROM`; Chuyển tiếp → `TransitionRule`; Sửa đổi bổ sung → `LegalEffect` AMEND/SUPPLEMENT; Thay thế, Bãi bỏ (toàn bộ, một phần) → REPLACE, REPEAL với `scope` DOCUMENT/UNIT; vị trí chữ tự do không khớp cấu trúc → `scope` UNDETERMINED. Chưa ánh xạ được thì giữ `source_label`, đánh dấu cần xác minh, không suy luận.
- Entity Resolution bằng quy tắc xác định; LLM chỉ gợi ý, người xác nhận (EXPERIMENTAL). Local LLM được đề xuất đối tượng và điều kiện khi build; phải xác minh trước khi dùng để kết luận (CONFIRMED, B-07).
- **Xác minh**: đếm node và quan hệ so GraphPlan; kiểm mẫu; không có hai phiên bản chồng lấn của cùng đơn vị (trừ khi được giải thích); mọi node pháp lý có provenance; index ONLINE; chạy câu hỏi năng lực (KNOWLEDGE_GRAPH §9). Builder chỉ báo lỗi, không tự sửa nội dung pháp lý.
- **Điều kiện kích hoạt** (CONFIRMED, spec MVP): kiểm tra hợp lệ, toàn vẹn, nhất quán của đồ thị là bắt buộc để đạt `Verified`; release phải `Approved` mới kích hoạt được. Benchmark chưa là điều kiện chặn kích hoạt; cổng đánh giá và ngưỡng để sau (I-04 DEFERRED).
- **Vòng đời release** (CONFIRMED trạng thái phê duyệt C-01): `Draft` → `Validated` → `Planned` → `Writing` → `Readback` → `Verified` hoặc `Failed`; `Verified` → `Approved` (LEGAL_OFFICER hoặc ADMIN) → `Active` (ADMIN) → `Retired` khi bị thay; `Retired` → `Active` khi rollback.
- **Chiến lược R1'** (CONFIRMED, ADR-0005): hai instance Neo4j Community giới hạn bộ nhớ nhỏ (khoảng 1 GB); Builder dựng trên instance rảnh; kích hoạt là đổi con trỏ trong registry; instance rảnh tắt khi không build hoặc không cần rollback; rollback khởi động instance cũ nếu chưa bị ghi đè. Builder chỉ kết nối instance staging; module AI chỉ kết nối instance active.
- **Cập nhật gia tăng** (PROPOSED): dựng lại toàn bộ từ snapshot; tái dùng embedding khi hash và model không đổi; báo cáo diff với release đang phục vụ. Không ghi gia tăng lên release đang phục vụ.
- **Lưu snapshot và release** (CONFIRMED, E-07): mọi descriptor giữ trong PostgreSQL; vùng đang chạy giữ snapshot hai release gần nhất (cấu hình được); snapshot cũ nén, mã hóa, lưu riêng ngoài vòng 7 bản `pg_dump`; giữ khi còn hội thoại tham chiếu `release_id`; chỉ xóa khỏi vùng đang chạy sau khi script kiểm tra bản lưu mở được; job dọn xóa bản lưu khi không còn tham chiếu và không thuộc hai bản nóng.

### Knowledge Graph (schema khái niệm)

- Schema pháp lý tổng quát; chỉ chốt schema khái niệm; schema vật lý chốt sau khi chạy thử trên tập thử (nghỉ phép, thai sản, định mức giờ giảng, cộng văn bản đại diện về công tác phí, quy trình có biểu mẫu, cơ cấu tổ chức, chức năng nhiệm vụ, văn bản sửa đổi và thay thế), chọn theo độ đa dạng cấu trúc (CONFIRMED, KNOWLEDGE_GRAPH §1.1, B-12).
- Phiên bản ở mức điều khoản: `LegalUnit` / `LegalUnitVersion` bắt buộc; `DocumentVersion` mở rộng không bắt buộc; số và nhãn điều khoản thuộc phiên bản; truy nguyên bắt buộc qua `SOURCED_FROM` và `PRODUCES`; không tự sinh nội dung sửa đổi chưa xác minh (CONFIRMED, E-01).
- Quyết định ban hành kèm theo: hai `LegalDocument` nối `PROMULGATES`, định danh riêng, chung `SourceFile`, `SourceFragment` riêng; hiệu lực ưu tiên điều khoản riêng, chỉ kế thừa khi có căn cứ rõ, không thì `UNKNOWN` (CONFIRMED, E-02).
- `LegalEffect` với 8 loại AMEND, SUPPLEMENT, REPLACE, REPEAL, EXPIRE, SUSPEND, RESUME, CORRECT; `scope` DOCUMENT/UNIT/UNDETERMINED; `TERMINATES`/`PRODUCES` chỉ khi thay đổi nội dung đã xác minh; cạnh cấp văn bản `AMENDS`, `SUPPLEMENTS`, `REPLACES`, `REPEALS` là cạnh dẫn xuất (CONFIRMED khái niệm, E-04; biểu diễn dạng node PROPOSED).
- Thứ bậc văn bản: phân biệt thứ bậc hiệu lực với thứ bậc tổ chức và thẩm quyền; không mặc định riêng ưu tiên chung hay mới ưu tiên cũ (CONFIRMED, E-03).
- `Subject` nhiều chiều; `APPLIES_TO` và `ApplicabilityCondition` gắn với `LegalUnitVersion`; `audience` cấp văn bản chỉ để ưu tiên, không loại trừ; điều kiện luôn giữ nguyên văn và nguồn; mã hóa có chọn lọc (AND, OR, ngoại lệ) EXPERIMENTAL; kết quả SATISFIED/NOT_SATISFIED/UNKNOWN (CONFIRMED khái niệm, E-05).
- `Organization` có khoảng thời gian tồn tại, lịch sử `RENAMED_TO`, `MERGED_INTO`, `SPLIT_FROM`; `Function` có nguồn và khoảng hiệu lực, có thể lùi về truy xuất điều khoản nếu tập thử cho thấy quá tốn công (CONFIRMED, B-08, E-08).
- `Procedure` có phiên bản và hiệu lực; chỉ tách `ProcedureStep` khi nguồn có bước rõ; không thì trích nguyên văn (CONFIRMED, E-06).
- Phụ lục quy định là `LegalUnit` APPENDIX; biểu mẫu là `Form` với `ATTACHED_TO`, `APPEARS_IN`, `ISSUES_FORM`, `USES_FORM`, `REQUIRES_FORM`, `REPLACES`; tệp biểu mẫu ở File Storage (CONFIRMED, B-10).
- Mọi node và cạnh mang `release_id` và `snapshot_hash`; quan hệ suy luận gắn `derived=true` và quy tắc sinh ra nó (PROPOSED).
- Vector index trên nội dung `LegalUnitVersion`; full-text index cấu hình theo F-06; ràng buộc duy nhất trên định danh ổn định (PROPOSED, cấu hình cuối TBD).
- Không đưa thông tin cá nhân, memory, hội thoại, phản hồi vào đồ thị (CONFIRMED).

### Lưu trữ và nguồn chuẩn

- PostgreSQL: nghiệp vụ, hội thoại, checkpoint, memory, audit, job, registry văn bản, release descriptor, vết run. Neo4j: Graph Release. File Storage: filesystem trên volume Docker, đường dẫn và hash trong PostgreSQL, truy cập qua interface lưu trữ (CONFIRMED, D-06).
- Nguồn chuẩn: tài khoản, hội thoại, memory, descriptor ở PostgreSQL; tệp gốc ở File Storage; nội dung pháp lý có cấu trúc ở snapshot; cơ cấu tổ chức pháp lý ở dataset và văn bản đã xác minh (CONFIRMED, B-08). Neo4j không bao giờ được sửa tay.
- Định danh (PROPOSED, chi tiết TBD theo B-09): `doc_id`, `doc_id/<đường dẫn cấu trúc>`, `unit_id@YYYY-MM-DD`, SHA-256 cho tệp, `org_id`, `release_id`.
- Trích dẫn lưu `release_id`, định danh phiên bản và nguyên văn tại thời điểm trả lời.

### Hợp đồng Public API

- Tiền tố `/api/v1`; JSON UTF-8; thời gian ISO 8601 có múi giờ; `as_of` dạng `YYYY-MM-DD`; lỗi theo RFC 9457 (Problem Details) có `request_id`; phân trang cursor; header `Idempotency-Key` khi gửi câu hỏi; rate limit theo người dùng và IP, trả `429` kèm `Retry-After`; OpenAPI sinh từ FastAPI (PROPOSED). Tên endpoint là minh họa.
- Nhóm endpoint: xác thực; tài khoản (`/me`, preferences, mật khẩu); Long-term Memory (`/me/memories`); xuất hội thoại; hội thoại; hỏi đáp (`POST` tin nhắn trả `run_id`, `GET` sự kiện SSE, hủy run, trả lời hỏi lại); phản hồi; tra cứu văn bản và điều khoản theo `as_of`; nghiệp vụ pháp chế; quản trị. Endpoint upload văn bản phụ thuộc B-06 (TBD).
- Vòng đời một lượt: `POST` tin nhắn → `202 {run_id}` → client mở `GET /runs/{run_id}/events` bằng `fetch` streaming (để gửi header xác thực) → module AI phát sự kiện → backend phát SSE và lưu kết quả.
- Sự kiện SSE: `run.started` (`run_id`, `release_id`); `progress` (`stage`: understanding, retrieving, checking_validity, generating, verifying; không chứa nội dung pháp lý); `clarify` (câu hỏi, lựa chọn gợi ý, dữ kiện thiếu); `answer.delta` (đoạn đã kiểm chứng, `segment_id`, `claim_ids`); `citations`; `run.completed` (`status` ANSWERED, PARTIAL, CLARIFY, ABSTAINED, UNAVAILABLE; `abstain_reason`; hướng dẫn liên hệ); `error`; `heartbeat`. Mỗi sự kiện có `id` tăng dần trong run để nối lại bằng `Last-Event-ID`. Không có sự kiện thu hồi hay thay thế; client chỉ nối thêm (CONFIRMED).
- Lưu sự kiện SSE (CONFIRMED, spec MVP): chỉ lưu tạm trong vòng đời run và một khoảng ngắn sau `run.completed` (tham số cấu hình) để kết nối lại; không lưu dài hạn. Mất kết nối không chạy lại run. Run đã hoàn thành thì client lấy kết quả từ tin nhắn, trích dẫn và trạng thái đã lưu.
- Mô hình câu trả lời: `message_id`, `status`, `as_of`, `release_id`, `assumptions`, `blocks` (conclusion, point, unsupported, contact, mỗi block có `claim_ids`), `citations` (claim_id, document gồm doc_id/number/title/issuer, `unit_path`, version valid_from/valid_to, quote, source_ref). Cấu trúc `unit_path` phụ thuộc dataset (TBD).
- Interface trong tiến trình giữa module backend và module AI: `start_run` (câu hỏi, `conversation_id`/`thread_id`, `user_context`, `as_of` nếu có; trả luồng sự kiện), `resume_run`, `cancel_run`, `delete_thread`, `health`.
- Builder không có HTTP API; giao tiếp qua bảng job (`SELECT … FOR UPDATE SKIP LOCKED`), trạng thái, báo cáo kiểm tra và diff ghi vào registry.

### Bảo mật

- Chỉ reverse proxy lộ ra ngoài; TLS ở biên. Khi mở tunnel: bắt buộc đăng nhập, rate limit, không mở cổng Neo4j, PostgreSQL, embedding (CONFIRMED, H-04).
- Secret qua biến môi trường hoặc Docker secrets, không trong repo hay image.
- An toàn LLM theo OWASP Top 10 for LLM 2025: tách chỉ thị và dữ liệu, căn cứ đặt trong khối dữ liệu đánh dấu, công cụ chỉ đọc, không Cypher tự do, allowlist, hạn mức, validate structured output, giới hạn độ dài đầu vào (PROPOSED). Nội dung văn bản, câu hỏi, memory là dữ liệu, không phải chỉ thị (CONFIRMED nguyên tắc).
- Che log: không ghi nguyên văn câu hỏi, câu trả lời; che mẫu CCCD, điện thoại, email, số tài khoản; mọi dòng log JSON mang `request_id` (CONFIRMED hướng).
- Chặn egress của `api` và Builder chỉ áp dụng khi triển khai tại trường (PROPOSED).

### Sao lưu, vận hành, quan sát

- Sao lưu (CONFIRMED, J-03): `pg_dump -Fc` mỗi ngày, giữ 7 bản; Neo4j không dump, dựng lại từ snapshot; bản lưu snapshot dài hạn tách khỏi vòng 7 bản; mã hóa bằng `age`, ghi ngoài volume đang chạy; khóa riêng không cùng dữ liệu, không commit, có bản sao; script `backup`/`restore` dùng chung; không WAL; không màn hình; tần suất và số bản cấu hình được.
- **Giữ hiệu lực yêu cầu xóa (CONFIRMED, J-03).** Dùng script `backup` và `restore`, không thêm module. Đề xuất ghi ngay dấu xóa tối thiểu ngoài bản dump, độc lập với vòng 7 bản. Phục hồi cô lập, áp dụng lại nhật ký hiện hành cho hội thoại và dữ liệu phụ thuộc, một hoặc toàn bộ mục memory theo chủ sở hữu và mốc xóa. Giữ mục được tạo lại sau mốc đó. Chỉ mở truy cập sau khi đối soát thành công. Thiếu nhật ký hoặc có lỗi thì dừng. Xem [DEPLOYMENT §4](../../docs/DEPLOYMENT.md#4-sao-lưu-và-khôi-phục).
- Health check mọi service; `api` báo trạng thái model server, embedding, Neo4j active. Cảnh báo khi model server không phản hồi, hàng đợi đầy, tỷ lệ `UNAVAILABLE` tăng, đĩa gần đầy, build thất bại (PROPOSED).
- Vết run trong PostgreSQL, không thêm container quan sát ở giai đoạn luận văn (CONFIRMED). Trang giám sát đọc từ vết run và endpoint `/metrics` của vLLM khi Colab bật.
- **Điểm tích hợp đánh giá offline** (CONFIRMED, spec MVP): công cụ đánh giá và benchmark DEFERRED. MVP chỉ chuẩn bị interface và thông tin kỹ thuật: chạy một lượt hỏi với `release_id`, `as_of` và cấu hình xử lý được chỉ định từ bên ngoài luồng hội thoại người dùng; vết run đủ trường để so sánh cấu hình. Không dùng hội thoại phát sinh trên hệ thống (G-05).
- CI GitHub Actions khi push và pull request: `ruff`, `mypy`, ESLint, `pytest`, `docker build` không đẩy registry, Dependabot, `pip-audit`, `npm audit`; không CD; không tải LLM lớn; kiểm tra cần model chạy bằng workflow riêng khi cần (CONFIRMED, J-04).

### Client Web và Mobile

- Một codebase React + TypeScript build bằng Vite (CONFIRMED, D-07); đóng gói Android bằng Capacitor (CONFIRMED, D-05); APK cài trực tiếp; địa chỉ Backend cấu hình được (CONFIRMED, J-02). iOS, ký ứng dụng, cập nhật phiên bản để sau.
- Một website hiển thị chức năng theo vai trò; khu vực pháp chế và quản trị chỉ trên Web, ẩn trên Mobile. Client dùng type và API client sinh từ OpenAPI.
- Màn hình theo FUNCTIONAL_DESIGN §5.1 (Đăng nhập không có nút đăng ký, Danh sách hội thoại, Hội thoại có nút phản hồi và nút dừng, Chi tiết căn cứ, Tra cứu văn bản, Tài khoản) và §5.2 (Tổng quan, Quản lý văn bản, Chi tiết văn bản, Quan hệ pháp lý, Kiểm tra dữ liệu, Phản hồi người dùng, Graph Release, Tác vụ, Người dùng và vai trò, Cơ cấu tổ chức, Cấu hình mô hình, Giám sát, Audit log).
- Đồng bộ giữa hai kênh khi mở hoặc tải lại; không đẩy cập nhật tức thời; không push notification (CONFIRMED, C-10, C-12).

### Phạm vi Must-have và thứ tự hạ cấp

- Mọi chức năng Must chỉ làm ở mức tối thiểu theo FUNCTIONAL_DESIGN §4.1; không làm giải pháp nâng cao trước khi xong P6 (CONFIRMED, C-08).
- Mốc kiểm tra khoảng 15/01/2027: chưa có luồng hỏi đáp đầu-cuối trên dữ liệu thật (P1–P2) thì hạ xuống Should theo thứ tự: câu hỏi nhiều vế (FR-QA-12) → xử lý riêng cho quy trình (FR-QA-07) → điều kiện áp dụng (FR-QA-06) → giao diện quản trị phụ (hàng đợi phản hồi, audit log, giám sát) (CONFIRMED).
- Thứ tự giai đoạn: P1 khung chạy đầu-cuối (không phụ thuộc dataset) → P2 KG tối thiểu và hỏi đáp trực tiếp → P3 hiệu lực, áp dụng, kiểm chứng, hỏi lại → P4 nhiều lượt, memory, quy trình → P5 Web và Mobile (có thể làm song song từ sau P1) → P6 vết run, kiểm thử bảo mật, kiểm thử tải (PROPOSED lộ trình).

## Testing Decisions

### Thế nào là test tốt

- Test kiểm hành vi nhìn thấy từ bên ngoài qua một seam, không kiểm chi tiết bên trong (tên node LangGraph, cấu trúc bảng, thứ tự gọi hàm).
- Test chạy xác định: CI không tải LLM lớn (J-04), nên mọi test gọi mô hình trong CI thường đi qua adapter giả đặt sau `ChatModelPort`, `EmbeddingPort`, `RerankerPort`, trả kết quả kịch bản hóa. Đây là seam đã có sẵn trong thiết kế (Model Provider Abstraction), không tạo seam mới.
- PostgreSQL và Neo4j chạy thật bằng testcontainers (TECH_STACK §8), không mock.
- **Fixture giả lập (CONFIRMED).** Cho phép kiểm thử đầu-cuối trong môi trường test cô lập. Dựng snapshot thử, chạy Builder, ghi Knowledge Graph, xác minh và kích hoạt Graph Release thử nghiệm, hỏi qua REST + SSE để chạy Retrieval, Planner, Decision Policy và Answer Verifier. Dùng PostgreSQL, Neo4j, registry và File Storage riêng, hủy sau test. Không đưa fixture vào dataset chính thức, Graph Release phục vụ người dùng hoặc bản sao lưu vận hành. Văn bản thật được phép vẫn dùng cho tích hợp thật theo B-12.
- Test với fixture giả lập chỉ khẳng định cấu trúc và hành vi (chọn đúng phiên bản tại `as_of`, đúng trạng thái, trích dẫn trỏ đúng evidence), không khẳng định nội dung pháp luật.
- Ca đầu-cuối dùng câu nhiều vế để đi qua Template Planner. Giữ một Claim đúng làm đối chứng. Thử riêng một Claim sai số liệu và một Claim đúng số nhưng sai nghĩa để kiểm cả hai bước xác minh. Kiểm qua SSE rằng chỉ phần đã xác minh được phát, Citation trỏ đúng phiên bản. Kiểm release thử không xuất hiện ngoài môi trường test. Cấu hình Cloud API khi thử riêng không được dùng nguồn hoặc lịch sử đang phục vụ. CI thường không gọi Cloud API.

### Ba seam kiểm thử đã chốt

Hai seam chính và một seam phụ cho phần quy tắc xác định (CONFIRMED).

1. **Public API của tiến trình API (REST + SSE)**, seam cao nhất. Gần như mọi hành vi của module backend và module AI được kiểm qua đây:
   - Ma trận quyền chức năng ba vai trò; chế độ USER của ADMIN không đổi quyền; LEGAL_OFFICER không kích hoạt, rollback được.
   - Cách ly tài khoản: một tài khoản không đọc được hội thoại, checkpoint, memory của tài khoản khác; ADMIN không đọc được nội dung.
   - Thứ tự sự kiện SSE: không có `answer.delta` trước khi kiểm chứng đạt; chỉ `progress` trong lúc xử lý; `run.completed` mang đúng `status` và `abstain_reason`.
   - Từng nhánh Decision Policy quan sát được qua API: `CLARIFY` rồi resume, `PARTIAL`, `ABSTAIN` theo từng mã lý do, `UNAVAILABLE` khi Neo4j hoặc embedding tắt, không gọi adapter API model khi local lỗi.
   - Hủy run; nối lại bằng `Last-Event-ID` nhận đúng các sự kiện sau ID đó mà run không bị chạy lại (adapter mô hình giả không bị gọi thêm); run đã xong trả kết quả từ tin nhắn đã lưu; `Idempotency-Key` không tạo hai lượt.
   - Thành phần EXPERIMENTAL tắt bằng cấu hình thì luồng chạy bằng phương án mặc định.
   - Trích dẫn chỉ trỏ tới evidence có thật trong release; số liệu sai so với nguyên văn bị chặn.
   - Run giữ `release_id` khi ADMIN kích hoạt release mới giữa chừng; vòng đời release và quyền ở từng chuyển trạng thái.
   - Hàng đợi phản hồi chỉ chứa lượt được phản hồi.
   - Long-term Memory: loại được phép được ghi, loại cấm không được ghi; xóa có hiệu lực ngay; xóa hội thoại xóa checkpoint.
   - Job dọn theo thời hạn cấu hình.
2. **Job Builder: snapshot vào, release và báo cáo ra.** Kiểm qua bảng job và registry, đọc kết quả trên instance staging:
   - Snapshot hỏng hoặc thiếu trường bắt buộc bị báo lỗi theo bản ghi, release `Failed`, release active không đổi.
   - Tài liệu bị hạn chế hoặc chưa xác định quyền không vào release và vector index; metadata được phép công bố thì chỉ còn metadata.
   - Ánh xạ quan hệ E-04, gồm trường hợp giữ `source_label` và `scope` UNDETERMINED.
   - Chạy lại cùng snapshot cho cùng định danh và cùng plan hash (idempotent); embedding được tái dùng khi hash không đổi.
   - Câu hỏi năng lực ở KNOWLEDGE_GRAPH §9 trả lời được bằng truy vấn đã đăng ký.
3. **Seam phụ: Decision Policy và Legal Rules** dưới dạng bảng quyết định có version. Lý do tách: bảng quyết định là đặc tả xác định, kiểm theo bảng (table-driven) rẻ và rõ hơn so với dựng toàn bộ run qua API cho từng tổ hợp tín hiệu. Chỉ kiểm đầu vào tín hiệu và quyết định đầu ra.

Client Web và Mobile: dùng API client sinh từ OpenAPI nên hợp đồng được kiểm ở seam 1. Kiểm thử đầu-cuối giao diện cho các luồng J1–J7 là PROPOSED, công cụ TBD.

### Module được kiểm và kiểm thử khác

- Module backend, module AI: qua seam 1 (và seam 3 cho Decision Policy, Legal Rules).
- Builder: qua seam 2.
- Kiểm thử prompt injection trực tiếp và gián tiếp (PROPOSED); kiểm thử tải với k6 hoặc Locust (TBD) theo các kịch bản ở PERFORMANCE §5, dùng câu hỏi tự soạn.
- Script `backup`/`restore` dùng bản mã hóa tạo trước khi xóa. Kiểm tra hội thoại, checkpoint, phản hồi liên quan và memory đã xóa không trở lại. Chạy lại bước dọn vẫn an toàn, giữ dữ liệu khác và mục được tạo lại sau mốc xóa. Thiếu nhật ký thì không mở hệ thống.
- Kiểm tra import giữa module chạy trong CI (ADR-0004).

### Prior art

Repo chưa có mã nguồn nên chưa có test mẫu. Công cụ đã chọn trong tài liệu: `pytest`, testcontainers cho PostgreSQL và Neo4j, `ruff`, `mypy`, ESLint, GitHub Actions.

## Out of Scope

- Ra quyết định pháp lý thay phòng pháp chế; ghi vào hệ thống nghiệp vụ khác của trường (CONFIRMED, PROPOSED theo SCOPE §4).
- API model làm chế độ chạy chính; tự động fallback sang cloud (CONFIRMED).
- Jev Decision Layer (CONFIRMED).
- Thiết kế, thu thập, OCR, parsing, chuẩn hóa hoặc sửa dataset; đưa fixture giả lập vào dataset chính thức hoặc Graph Release phục vụ người dùng; tạo benchmark dataset hoặc số liệu thực nghiệm ở giai đoạn này (CONFIRMED).
- Phân quyền xem theo từng văn bản; tài liệu bị hạn chế hoặc chưa xác định quyền sử dụng (CONFIRMED, ADR-0002).
- Văn bản mật; hồ sơ cá nhân của cán bộ làm nguồn trả lời (PROPOSED).
- Fine-tune mô hình bằng văn bản pháp luật (PROPOSED).
- SSO, MFA, diễn tập khôi phục định kỳ, giám sát đầy đủ (OpenTelemetry, Prometheus, Grafana, Langfuse), SLA, four-eyes khi phát hành release, chặn egress, môi trường `production` tại trường (CONFIRMED thuộc giai đoạn triển khai tại trường).
- Truy cập ngoại lệ vào hội thoại và memory (CONFIRMED hướng, G-04).
- Module Consent Management, màn hình Memory Control, công tắc bật/tắt ghi nhớ (CONFIRMED, G-01).
- Dùng hội thoại phát sinh trên hệ thống để đánh giá hoặc huấn luyện; quy trình xuất, ẩn danh hội thoại cho mục đích đó (CONFIRMED, G-05).
- Push notification; hỏi đáp bằng giọng nói; đa ngôn ngữ; sinh viên và người ngoài trường; iOS; phát hành CH Play hoặc App Store (CONFIRMED / PROPOSED theo FUNCTIONAL_DESIGN §4.2, J-02).
- H2 (kiểm chứng theo từng đoạn) (CONFIRMED ngoài phạm vi luận văn).
- Tìm kiếm Internet trong luồng hỏi đáp (CONFIRMED, F-03).
- Màn hình quản lý sao lưu; WAL (CONFIRMED, J-03).
- Giải pháp nâng cao P7 trước khi xong P6: LLM Planner và Specialist đầy đủ, reranker, H3, `ApplicabilityCondition` có cấu trúc, mô hình hóa quy trình đầy đủ, Evidence Judge, traversal nhiều bước, tách từ tiếng Việt (CONFIRMED, C-08). Các thành phần này chỉ có điểm cắm cấu hình trong MVP.
- Cache câu trả lời (PROPOSED không dùng).
- Công cụ đánh giá offline, benchmark, thiết kế tập đánh giá, rubric, người chấm, cấu hình S0–S4, ablation, ngưỡng cổng release; dùng benchmark làm điều kiện chặn kích hoạt release (DEFERRED, nhóm I và spec MVP). MVP chỉ có interface và vết run để tích hợp sau.
- Triển khai ngay mọi thành phần EXPERIMENTAL (không bắt buộc; thành phần nào làm thì có cờ cấu hình).

## Further Notes

### Các điểm còn mở giữ nguyên trạng thái

| Trạng thái | Nội dung |
|---|---|
| TBD | B-01 đến B-11 trừ phần đã xử lý (định dạng snapshot, mức cấu trúc, phiên bản, mức tác động, metadata, đường đi của văn bản tải lên B-06, định danh B-09, phạm vi văn bản Nhà nước B-11); C-07 hoãn tới khi dataset chốt; quy ước `effective_to` bao gồm hay không; câu chữ template khuyến cáo và thông báo lần đầu; giá trị Budget; tên và ranh giới Specialist; danh sách metadata cuối; cấu hình index cuối; quy tắc định danh khi đánh số lại; engine production; công cụ kiểm thử tải; J-01 người vận hành sau bàn giao |
| DEFERRED | F-02 model id; H-03 chỉ tiêu độ trễ (mốc 5 giây / 30 giây chỉ là ghi chú); nhóm I đánh giá (I-01 đến I-04); K-10, K-12 |
| EXPERIMENTAL | Evidence Judge; phương pháp Answer Verifier; Local Reranker; LLM Planner và so sánh ba Planner; năm biến thể full-text; mã hóa `ApplicabilityCondition`; H3; quantization; thinking mode; Entity Resolution có LLM gợi ý; prefix caching; LoRA cho hành vi |
| PROPOSED | Knowledge Gap Detection (không bắt buộc MVP); phần lớn cơ chế chi tiết đánh dấu ở trên |

Rủi ro đường găng: K-18 (dataset mới là danh mục, chưa tải tệp, chưa OCR; khoảng một nửa số trang PDF là ảnh quét) chặn phần tích hợp và nghiệm thu trên dữ liệu thật. Có thể kiểm thử đầu-cuối bằng fixture cô lập. K-20: Colab không phải máy chủ, chỉ bật khi đánh giá và demo.

### Xác nhận của tác giả khi lập spec (CONFIRMED)

Đã ghi vào tài liệu (danh sách ở OPEN_QUESTIONS, phần đầu):

1. **Sự kiện SSE** chỉ lưu tạm để kết nối lại; mất kết nối không chạy lại run; kết quả đã hoàn thành lấy từ dữ liệu đã lưu (API_DESIGN §4.2, MEMORY §10).
2. **Công cụ đánh giá offline và benchmark** DEFERRED; MVP chỉ chuẩn bị interface và thông tin kỹ thuật để tích hợp sau (EVALUATION, FUNCTIONAL_DESIGN §4.2, ROADMAP P6).
3. **Graph Release** chưa dùng benchmark làm điều kiện chặn; kiểm tra hợp lệ, toàn vẹn, nhất quán của đồ thị vẫn bắt buộc (EVALUATION §7, DEPLOYMENT §2).
4. **Fixture kiểm thử** được dùng xuyên suốt luồng đầu-cuối trong môi trường test cô lập, gồm cả Graph Release thử nghiệm (SCOPE, ROADMAP).
5. **Thành phần EXPERIMENTAL** đã triển khai bật/tắt được bằng cấu hình; không bắt buộc triển khai tất cả ngay (AI_PIPELINE §11).

Ba seam kiểm thử ở "Testing Decisions" đã được tác giả đồng ý.

### Cập nhật trước `to-tickets` (CONFIRMED, 12/12/2026)

Áp dụng giới hạn Cloud API ở ADR-0001, phạm vi fixture tại Testing Decisions và yêu cầu phục hồi J-03 ở trên. Theo [quy ước issue](../../docs/agents/issue-tracker.md), giữ năm trạng thái triage, bổ sung `in-progress` và `done` cho ticket triển khai. Spec vẫn `ready-for-agent`.

### Rà soát nhất quán giữa tài liệu

Các chỗ dưới đây còn sót từ bản sơ bộ, trái với quyết định đã CONFIRMED hoặc ADR. **Đã sửa** trong tài liệu, lấy quyết định CONFIRMED và ADR làm căn cứ; không đổi nhãn PROPOSED nào thành CONFIRMED khi chưa có xác nhận.

| Vị trí | Nội dung cũ | Căn cứ sửa |
|---|---|---|
| ARCHITECTURE §5.1 | Backend gửi "user context đã ký (vai trò, đơn vị, phạm vi truy cập)" | ADR-0004: truyền trong tiến trình, không ký; ADR-0002: không có phạm vi truy cập văn bản |
| API_DESIGN §4.2 | Sơ đồ có `POST /internal/v1/runs (user_context đã ký)` và "SSE chuyển tiếp" giữa backend và AI | ADR-0004: interface Python trong tiến trình, không Internal API |
| API_DESIGN §3 | Tra cứu văn bản "Tất cả, theo quyền văn bản" | ADR-0002: không phân quyền theo văn bản |
| API_DESIGN §4.3 | Gửi toàn bộ hay theo đoạn "phụ thuộc AI_PIPELINE §7.3 (TBD)" | F-04: H1 CONFIRMED cho MVP |
| ARCHITECTURE §5.2 | "Phê duyệt nghiệp vụ (quy trình: TBD)" | C-01 CONFIRMED |
| ARCHITECTURE §2.2, §7 | Chiến lược release ghi PROPOSED; danh sách ứng viên ADR còn mục đã quyết (chiến lược release, phương án kiểm chứng, công nghệ web và mobile) | ADR-0005; F-04; D-05, D-07 |
| KG_BUILDER §8, DATABASE_DESIGN §7 | Chính sách giữ release cũ "TBD" | E-07 (12/12/2026) CONFIRMED |
| SECURITY §3.3, FUNCTIONAL_DESIGN §2.3, SECURITY §7 | Truy cập ngoại lệ "cần chính sách được phê duyệt và audit (TBD)" | G-04: không có trong phiên bản đầu |
| SECURITY §5 | Mã hóa checkpoint mức ứng dụng "EXPERIMENTAL" | MEMORY §3, §7: CONFIRMED hướng (G-01) |
| GLOSSARY §2 `LegalEffect` | Liệt kê sửa đổi, bổ sung, thay thế, bãi bỏ, đình chỉ, tạm ngưng | E-04: 8 loại, thêm EXPIRE, RESUME, CORRECT |
| FUNCTIONAL_DESIGN J1, AI_PIPELINE §3.2 | Ví dụ xưng "Thầy/cô" | F-08: mặc định "Anh/Chị" hoặc trung tính, không dùng "Thầy/Cô" làm mặc định |
| FUNCTIONAL_DESIGN §2.1, FR-AD-05 | "Cấu hình mô hình AI local" | Must-have ở FUNCTIONAL_DESIGN §4.2 và ADR-0001: cấu hình cả API model và local model |
| DATABASE_DESIGN §5 | Registry lưu "quyền truy cập"; danh tính "nếu dùng SSO (TBD)" | ADR-0002, K-19: quyền sử dụng, không có mức truy cập; SSO ngoài phạm vi luận văn |
| DEPLOYMENT §2 | Release cũ "dựng lại từ snapshot hoặc nạp từ dump" | J-03: Neo4j không dump riêng |
| ROADMAP §1 bước 2, §2 ghi chú, §3 | "Chốt hợp đồng tiếp nhận sớm"; "dữ liệu dùng cho phát triển trước khi dataset hoàn thành là TBD" | Quyết định nhóm B 11/12/2026: bỏ bước chốt hợp đồng lúc này; B-12 đã xử lý |
| TECH_STACK §2, §5.3 | Model serving "TBD"; Neo4j full-text "EXPERIMENTAL" | vLLM trên Colab CONFIRMED cho luận văn (production TBD); cấu hình full-text MVP CONFIRMED (F-06) |
| PERFORMANCE §6 | Liên kết `MEMORY.md#7-thông-tin-nhạy-cảm` | Tiêu đề thật là "7. Thông tin nhạy cảm và mã hóa" |
| ARCHITECTURE §2.2, §8 | "Nghiên cứu kiểm chứng theo từng đoạn" là hướng giảm độ trễ | F-04: H1 cho MVP, H3 EXPERIMENTAL, H2 ngoài phạm vi luận văn |
| ARCHITECTURE §4 | Mobile không có quản lý văn bản, quản trị ghi PROPOSED | SCOPE §1 CONFIRMED |
| REQUIREMENTS §7 | "Phân quyền theo đơn vị"; cột "Còn mở" ghi E-03, E-04, E-05 | ADR-0002 (lọc, ưu tiên theo đơn vị, không phân quyền); E-03, E-04, E-05 đã xử lý |
| MEMORY §8, FUNCTIONAL_DESIGN §2.3 | ADMIN chỉ xem số liệu tổng hợp, không nêu hàng đợi phản hồi | FR-AD-10 (ADMIN có FR-LO-08), C-05, J5: ADMIN xem lượt được gửi kèm phản hồi như LEGAL_OFFICER |
| DATABASE_DESIGN §8 | Pool "theo ngôn ngữ backend được chọn" | ADR-0003: Python |
| DEPLOYMENT, TECH_STACK (đầu tài liệu) | "Mọi nội dung là PROPOSED"; "chưa được chốt" | Ghi rõ trừ các mục CONFIRMED |

Ghi chú về tên mã: quyết định của Decision Policy là `ANSWER`/`ABSTAIN`, còn `status` lưu và phát qua SSE là `ANSWERED`/`ABSTAINED`. Hai tập tên này nhất quán giữa AI_PIPELINE, API_DESIGN và DATABASE_DESIGN; spec giữ nguyên.

### Trạng thái triage

`ready-for-agent`: không còn mâu thuẫn tài liệu và không còn điểm diễn giải chờ xác nhận. Các điểm còn mở dưới đây không chặn việc tách ticket và làm P1 (khung chạy đầu-cuối, không phụ thuộc dataset):

- Phần phụ thuộc dataset (B-01 đến B-11, nhất là B-01 định dạng snapshot và B-06 đường đi của văn bản tải lên) chặn adapter tiếp nhận và endpoint upload ở P2, không chặn P1, P5 hay kiểm thử đầu-cuối bằng fixture giả lập trong môi trường test cô lập.
- Giá trị TBD (Budget, khoảng giữ tạm sự kiện SSE, cấu hình index, quy ước `effective_to`) là tham số cấu hình, chọn khi viết mã.
- AGENTS.md hiện ghi "giai đoạn chỉ có tài liệu, chưa viết source code". Agent chỉ bắt đầu viết mã khi tác giả cập nhật quy ước này.

## Comments
