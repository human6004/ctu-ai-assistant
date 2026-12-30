# Ticket 23 · Hỏi nối tiếp trong một hội thoại

[Ticket và AC](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/.scratch/ctu-ai-assistant-mvp/issues/23-hoi-noi-tiep-va-tom-tat.md) · [Thiết kế bộ nhớ](https://github.com/human6004/ctu-ai-assistant/blob/556ae973096ecbb894726134d8b10b7446aecb0d/docs/MEMORY.md) · [Kiểm thử REST và SSE](../../../../tests/api/test_follow_up.py)

Nhánh `feat/23-follow-up` tách từ `master` và `origin/master` tại `53ece84df262a37787fff9acd0306d957c3e945c`, sau Ticket 22. Migration [014](../../../../migrations/014_follow_up.sql) cấp thêm quyền cập nhật cột `app.runs.as_of` cho `ctu_api`. Backend ghi ngày xét cùng kết quả hoặc yêu cầu làm rõ, chỉ cho lượt `running` của chủ hội thoại. Nghiệm thu theo Seam 1 với dữ liệu thử của Ticket 19, PostgreSQL 17.11 và hai Neo4j 5.26. Builder dựng hai Graph Release. Adapter mô hình và embedding dùng kịch bản thử. Hệ thống thật xử lý phiên, phân quyền, lưu tin, checkpoint LangGraph, truy xuất, quy tắc và kiểm chứng H1.

## Kết quả theo AC

1. **Hỏi tiếp sau làm rõ.** Hỏi phụ cấp thâm niên, bổ sung 6 năm, đã hết tập sự và đơn vị. Lượt “Thế còn mỗi tháng thì sao?” mở run mới, không hỏi lại. REST lưu nguyên câu gốc và câu độc lập riêng. Đối chiếu `message_id` của ba dữ kiện với tin làm rõ. Adapter sinh nhận câu độc lập. Thử cả câu độc lập không cần viết lại, đính chính ngày nộp và hai lượt gửi sát nhau. Lượt sau dùng ngày xét 01/03/2026 của lượt vừa hoàn tất khi người hỏi nêu “cũng tại thời điểm đó”. Kiểm cả ngày lưu và trích dẫn SSE.
2. **Vượt cửa sổ và mở lại.** Với ngưỡng 8.192, gửi câu gốc và bốn câu đệm dài 1.450 ký tự mỗi câu. Đóng ứng dụng thử, tạo lại client và adapter, đăng nhập lại. Câu gốc đã rời các lượt gần nhất. Lần viết lại vẫn nhận chủ đề, số văn bản, câu hỏi mở, tin gần nhất và dữ kiện có nguồn. Tóm tắt giả chứa 9.999.999 đồng. Giá trị này không xuất hiện ở đầu vào sinh câu trả lời, Verifier hay SSE. Kiểm bổ sung trong PostgreSQL thấy kênh `history` dùng AES-GCM, không có dấu thử dạng rõ trong blob, checkpoint hay metadata. Với ngưỡng 4.096, một lượt chứa 1.500 chữ “ế” vẫn được xử lý đủ qua nhiều phần. Kiểm riêng lỗi adapter và hết ngân sách giữa các lần tóm tắt.
3. **Đối tượng và phạm vi.** Với cùng một bản viết lại thiếu thông tin, đổi sang giảng viên tập sự, sửa thành 2 năm hoặc hỏi hộ chuyên viên đều không nhận mức của người hỏi. Thử hỏi hộ rồi quay về bản thân khi đã biết và chưa biết thâm niên. Kiểm cả phủ định nghề kèm nghề thay thế trong lần làm rõ. Câu trả lời nêu giả định từ hồ sơ và hội thoại. Hội thoại mới hỏi lại thâm niên, tài khoản khác đọc và gửi vào hội thoại cũ đều nhận 404. Đổi ngày nộp từ 15/03 sang 15/04 cho kết quả thử từ 2.000.000 sang 3.500.000 đồng.
4. **Đổi release và kiểm chứng lại.** ADMIN kích hoạt bản mới khi run cũ đang chờ. Resume giữ ID và nguồn cũ, mức 1.000.000 đồng. Lượt độc lập lấy release mới, qua bước kiểm chứng và trích đúng nguyên văn 1.500.000 đồng. Đọc lại lịch sử đối chiếu cả hai trích dẫn. Ép mô hình lặp mức cũ kèm ID căn cứ mới và cho adapter ngữ nghĩa đánh dấu được hỗ trợ. H1 vẫn chặn, trả `ABSTAINED`, không phát hay lưu mức cũ trong câu mới.

## Trình duyệt

[Ảnh sau tải lại](follow.png). Trên Chromium chạy nền qua HTTPS với bản build Web và API thử, đăng nhập tài khoản thử, gửi “Mức phụ cấp thâm niên hiện nay là bao nhiêu?”, chờ yêu cầu làm rõ, bổ sung “Tôi có thâm niên 6 năm và đã hết tập sự”. Tải lại, gửi “Thế còn mỗi tháng thì sao?”, kiểm giả định 6 năm và 1.000.000 đồng. Tải lại lần nữa, kiểm câu hỏi, câu trả lời và nguồn giả định. Không có lỗi JavaScript trong ca này. Đồng hồ xét quy định của fixture đặt tại 01/05/2026.

## Giới hạn

- Dùng cách ước lượng bảo thủ của `Budget.consume_model` theo byte UTF-8. Giới hạn các lượt gần nhất ở nửa cửa sổ, tóm tắt thêm nếu tổng đầu vào viết lại còn quá dài. Nếu ngay cả chỉ dẫn, câu hỏi, dữ kiện và tóm tắt không vừa, lượt dừng theo hạn mức.
- Chưa đo chất lượng Local LLM hoặc độ bao phủ tiếng Việt trên dữ liệu thật. Trình duyệt kiểm một luồng ngắn. Hội thoại dài và đổi release kiểm tại Seam 1. Không triển khai Long-term Memory của Ticket 24.
- Khi hết lượt gọi, checkpoint mã hóa giữ phần tóm tắt đã xong, dữ kiện và phần đang xử lý. Các lượt tràn tiếp theo chỉ xếp hàng bằng ID. Backend kiểm lại chủ và hội thoại khi đọc từng lượt để xử lý tiếp. Chỉ theo dõi người hỏi và một đối tượng khác gần nhất.

## Kiểm thử trước review độc lập

Lần cuối đạt 214/214, gồm 16 ca Ticket 23 cùng rules và ranh giới import. Đối chiếu ID từ `pytest --collect-only -q` với lần chạy gần nhất của từng ca trong các lượt toàn bộ và hồi quy, đủ 584/584 ca đạt. Không chạy lại toàn bộ 584 ca cùng lúc sau sửa cuối.

- TDD qua REST và SSE. Trước sửa đã tái hiện hỏi lại dữ kiện, chọn sai người khi hỏi hộ rồi quay về bản thân, mất đính chính sau khi cạn lượt gọi mô hình, sai ngày xét lúc xếp hàng và kẹt khi cửa sổ giảm. Ca chuyển release kiểm lại hành vi ghim release đã có của Ticket 19.
- Chạy toàn bộ Python khi tích hợp, 576/577 đạt. Ca gửi đồng thời lộ chữ ký `record_question` thay đổi, đã khôi phục và kiểm lại. Lượt hồi quy trung gian có ba lỗi ngày xét do thiếu quyền cột và một ca tranh chấp thời hạn ở Ticket 19. Sau migration, nhóm 228/228 đạt, gồm cả bốn ca trên, hai ca nâng cấp/cài lại, gửi đồng thời, làm rõ, rules và ranh giới import. Kiểm lịch sử đạt 13/13. Ca hết ngân sách khi đổi profile dùng 4.096 → 2.048, tóm tắt dài 300 chữ “ế”. Kiểm riêng mảnh cuối `}]` vừa đủ 1.208/1.208 byte, trước sửa báo `BudgetExceededError`, sau sửa gửi đúng 1.208 byte.
- Các lệnh dưới đây chạy riêng từ gốc worktree. Ruff và mypy kiểm 62 tệp. Đã sinh OpenAPI, SDK, kiểm TypeScript và build client. Node đạt 21/21.
- `deploy/test-web.ps1` đạt 237/238. [user.spec.ts dòng 1629](../../../../client/tests/user.spec.ts#L1629) kỳ vọng danh sách request trống sau khi người dùng mở Lịch sử, thực tế có `GET /api/v1/conversations`. Tái hiện cùng lỗi bằng ca `user.spec.ts:1586` trên bản trích xuất sạch từ `53ece84`. Giữ nguyên client và kiểm thử ngoài phạm vi Ticket 23.

```powershell
uv run --frozen pytest -v
uv run --frozen pytest -v tests/api/test_follow_up.py tests/api/test_clarification_resume.py tests/api/test_conversations.py tests/rules tests/ci/test_imports.py
uv run --frozen pytest -v tests/api/test_follow_up.py tests/api/test_history.py tests/ci/test_imports.py
uv run --frozen pytest -v tests/api/test_follow_up.py tests/ci/test_imports.py tests/rules
uv run --frozen ruff check src tests
uv run --frozen ruff format --check src tests
uv run --frozen mypy src tests
```

Rà độc lập toàn bộ thay đổi từ `53ece84`, gồm cả file mới chưa theo dõi. Các vòng sau chỉ rà phần thay đổi kể từ bản đã kiểm, theo hai trục riêng. Reviewer chỉ đọc. Kết quả thực thi do người triển khai kiểm lại.

## Standards

Lượt rà tập trung cuối 08 → 09 không còn phát hiện mở trong phần sửa. P3 tại `memory.py:227` đã sửa, mảnh cuối dưới 4 byte vẫn qua kiểm tra kích thước thực.

Đã sửa các lỗi giữ sai dữ kiện khi chờ trong hàng đợi, áp dụng hai cách chọn đối tượng, bỏ đính chính sau khi Router hết ngân sách và mất tiến độ khi tóm tắt. Dùng chung quy tắc tự xưng và kiểm lại vai trò `ctu_api`.

## Spec

Lượt rà tập trung cuối 08 → 09 không còn phát hiện mở trong phần sửa. P3 ở biên cửa sổ thuộc AC2 đã xác minh bằng kiểm tra riêng. Ca tự động trong repo kiểm ngưỡng 2.048, mốc 1.208 được kiểm riêng tại máy.

Đã kiểm lại việc rút nghề đã khai, thay bằng nghề mới, hỏi hộ rồi trở lại bản thân, đổi ngày nộp, mở lại với cửa sổ nhỏ hơn và tiếp tục sau khi hết số lần gọi mô hình. Đối chiếu ngữ cảnh vào adapter và câu trả lời cuối, gồm cả trường hợp bản viết lại hoặc tóm tắt sai.

## Review độc lập trước khi mở PR · 28/12/2026

Hai reviewer chỉ đọc, tách Standards và Spec Compliance ở mỗi vòng. Rà toàn bộ từ `53ece84` đến cây làm việc `02d5179` gồm cả bốn file untracked. Rà toàn bộ lần nữa ở `47eb518` sau thay đổi điểm đọc lịch sử và ngày xét. Các vòng tập trung tiếp theo đối chiếu từng delta qua `81a1ea1`, `dce83c1`, `9499e35`, `58e0c04`, `c6bd077`, `543bfc3`, `a628272`, `a4c65bd`, `e206eb9`, `410e8be`, `af801ef`, `c8d28c2`, `e816ca4`, `b734e3c`, `da9efe5`, `5cc329a`, `6f9231a`, `e68d5f2`, `c82e5bf`, `b31c15f`, `d61bdb9` và `86ec55d`. Các mã này là Git tree cục bộ trước commit. Đối chiếu bằng mã và kiểm thử trong PR.

### Standards

- Đọc lượt đã xử lý theo tài khoản và hội thoại, bỏ qua lượt bị từ chối vì hàng đợi hoặc đang chờ làm rõ. Phân biệt với lỗi mô hình sau khi tiếp nhận nội dung. Lỗi viết lại không làm mất đính chính.
- Tách ngày xét khỏi ngày nộp, lưu cả mốc và nguồn ngày đã dùng. Kiểm với ngày xét 20/04, ngày nộp 15/03 và đồng hồ 01/05. Không chọn một trong hai ngày nộp chưa phân giải.
- Kiểm kích thước đầu vào viết lại, nhận JSON chuỗi, thử lại một lần khi sai schema trong cùng hạn mức. Kiểm phục hồi phần chờ bằng hai lượt dài có dấu nhận diện khác nhau.
- Đã sửa lỗi chọn ngày ở `extract_temporal_dates`. Kiểm cả ngày xét trước cụm hỏi hộ và ngày áp dụng quy định ở vế sau. Không còn phát hiện mở trong phần rà lại.

### Spec Compliance

- AC1 và AC2 có ca hỏi lại khác dấu câu, xen lời chào, xếp hàng khi chờ làm rõ, tóm tắt dở rồi đổi cửa sổ và mở lại. Câu độc lập về phụ cấp không lấy ngày nộp của hồ sơ trước.
- AC3 kiểm đính chính không kèm phủ định, hỏi hộ trong câu mới hoặc câu làm rõ, quay lại chính chủ rồi nhắc lại đồng nghiệp cũ. Thử tình huống giảng viên tập sự không sửa dữ kiện chính chủ. Ngày cá nhân của người hỏi không tự thành ngày nộp của người được hỏi hộ.
- AC4 kiểm đổi active, resume, H1 và rollback bằng hai release fixture. Không phát hay lưu mức cũ cho lượt mới khi Verifier ngữ nghĩa giả chấp nhận nhầm.
- Đạt 4/4 AC trên fixture. Ca AC3 từng trả `01/03` thay cho `20/04`. Sau sửa, ngày xét hồ sơ của người hỏi, ngày hiệu lực hợp đồng hoặc văn bản đính kèm không lấn mốc được yêu cầu trong các câu thử. Kiểm cả `as_of` và `trace.as_of_source`. Không còn phát hiện mở trong phần rà lại.

### Kiểm chứng tại máy

- Trên `86ec55d`, `uv run --frozen pytest -v --tb=short tests/api/test_follow_up.py tests/rules/test_temporal_rules.py tests/ci/test_imports.py` đạt 72/72, gồm 31 ca Ticket 23. Ruff check, Ruff format và mypy đạt trên `src tests`.
- Nhóm đầu 180/180, gồm luồng hỏi tiếp, làm rõ, hội thoại, lịch sử, quy tắc áp dụng và ranh giới import. Nhóm sau có một lượt 122/124, rollback về V1 không trả 200 và ca so sánh nguyên văn V1 phía sau thất bại. Chưa xác định nguyên nhân rollback. Chạy riêng nhóm sau với fixture mới đạt 125/125 ở `dce83c1`, giữ nguyên kiểm tra rollback và nội dung trích dẫn.
- Chromium chạy nền ở `81a1ea1` đạt 1/1, gồm hai lần tải lại. [Ảnh sau tải lại](follow.png) ghi nhận nguồn giả định, 6 năm và mức tiền của V1. Nhật ký toàn Web trước review ghi 237/238. Chạy riêng `tests/user.spec.ts:1586` bằng hai stack thử tách biệt từ `53ece84` và `02d5179` đều trượt đúng dòng 1629 vì `GET /api/v1/conversations`. Không đổi client hay assertion.
- Không cộng kết quả các vòng thành số ca riêng biệt. Hồi quy toàn bộ do GitHub Actions chạy theo `.github/workflows/ci.yml`. Workflow không chạy Playwright.

## Nghiệm thu lại sau PR #43

Hai reviewer độc lập rà toàn bộ `af924b6 → 529cf88` sau khi nhập master. Diff 16 file của Ticket 23 giữ nguyên nội dung so với trước khi nhập. [CI của bản đồng bộ](https://github.com/human6004/ctu-ai-assistant/actions/runs/52267404831) chạy 87 ca builder, 95 ca api-heavy và 417 ca remaining. Đối chiếu từng ID với [CI trước đó](https://github.com/human6004/ctu-ai-assistant/actions/runs/52253785703) đủ 599 ID, không trùng hoặc sót. Có 21 test Node đạt. Sau đó bổ sung một test và thêm tình huống vào các test sẵn có.

- **Standards.** Hủy ngày nộp cũ nếu đính chính bằng hai ngày mâu thuẫn. Kiểm cả lượt hiện tại và lần hỏi lại sau yêu cầu làm rõ. Khi đổi đối tượng trong lúc làm rõ, chỉ lấy lại ngày nếu đang hỏi ngày nộp và người dùng xác nhận cùng hồ sơ. Kiểm trường hợp hỏi thâm niên, hồ sơ khác và phủ định “không phải hồ sơ vừa nêu”. Khi loại hồ sơ phụ và chọn rõ hồ sơ đang xét, giữ ngày đã biết. Khi loại cả hai hồ sơ, không dùng lại ngày cũ. Hai tình huống từng trả nhầm `ABSTAINED` và 2.000.000 đồng, đã tái hiện và kiểm lại qua REST/SSE. Kiểm riêng ngày 15/03 của người hỏi và 15/04 của người được hỏi hộ khi đổi chủ thể hai chiều. Dùng lại adapter chọn căn cứ theo ngày nộp. Đối chiếu ngày gửi tới mô hình ở lượt làm rõ và giả định hiển thị ở lượt hỏi tiếp. Ngày ban hành, hạn nộp, ngày dự kiến, mốc xét và hồ sơ đã loại không thay thế ngày nộp trong các câu thử. Khi câu có nhiều ngày được chuyển sang `needs_planner`, kiểm lượt tiếp theo chỉ dùng ngày nộp thực đã xác nhận, không tự chọn trong danh sách dự kiến.
- **Spec Compliance.** AC1–AC3 kiểm hỏi lặp sau lời chào và sau khi tám lời chào đẩy câu gốc ra khỏi cửa sổ. Checkpoint mã hóa giữ mã băm câu gần nhất ngoài lời chào để nhận diện câu lặp. Khi sửa ngày nộp từ 15/03 sang 15/04 kèm ngày xét 31/04, Router nhận câu gốc và giữ cách xử lý ngày không hợp lệ của master (`needs_planner`), không đưa ra kết luận hay trích dẫn. Sửa lại ngày xét thành 20/04 nhận đúng giả định 15/04 và mức 3.500.000 đồng trên fixture. AC4 kiểm lại ghim nguồn và truy xuất mới bằng hai release.
- Kiểm lại từng phần sửa qua các cây Git cục bộ `57b3355`, `86ba990`, `2541b40`, `45d6fc3`, `49f8df4`, `d51e851`, `ffbe585`, `bd3f648`, `a4526bb`, `fa46b70`, `1428420`, `7260449`, `0f50e79`, `8bb0f43`, `5673b93`, `5bcdd53`, `c06fbc4`, `3347d9d`, `44d4469`, `81cc532`, `3b71675`, `50fc8bd`, `6d4370a`, `bc6d0b0`, `d9e048d`, `037e509`, `98c8b6d`, `e71e4b6`. Không còn Blocking, Major, P1 hoặc P2. Ruff và mypy đạt. Lệnh `uv run --frozen pytest -v --tb=short tests/api/test_follow_up.py tests/rules/test_temporal_rules.py tests/rules/test_clarification_facts.py tests/ci/test_imports.py` đạt 96/96. Giới hạn về Playwright, dữ liệu thật và năng lực mô hình vẫn như trên. Chưa bảo đảm nhận diện mọi cách nói lược chủ ngữ như “định nộp…”.

### Cách ly bộ đếm giữa các ca thử

[CI trên 896a27c](https://github.com/human6004/ctu-ai-assistant/actions/runs/52292560301/job/161719439887) có 409 ca đạt và 9 ca lỗi trong nhóm remaining. HTTP 429 đầu tiên xảy ra lúc gửi tin, tám ca kế tiếp khi đăng nhập. Các ca dùng chung IP, tài khoản và PostgreSQL tạm trong module. Log không phân biệt ngưỡng IP hay tài khoản.

Rà tập trung Standards và Spec Compliance từ `896a27c` tới cây `a72bcdb`. Chỉ cách ly bảng bộ đếm trong container thử trước từng ca Ticket 23. Giữ giới hạn fixture 1.000 request trong 60 giây theo IP và theo tài khoản, kể cả khi mở lại client trong một ca. Giữ nguyên mã ứng dụng, toàn bộ ca và assertion. `uv run --frozen pytest -v --tb=short tests/api/test_follow_up.py` đạt 32/32 tại máy. Ruff và mypy đạt.
