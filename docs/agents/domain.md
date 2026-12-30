# Domain Docs

Cách các engineering skill sử dụng tài liệu domain của repo này khi khám phá codebase.

## Trước khi khám phá, đọc các file sau

- **`GLOSSARY.md`** ở gốc repo.
- **`docs/adr/`**: đọc các ADR liên quan đến phần sắp làm.

Nếu các file này chưa tồn tại, **cứ tiếp tục, không cần nhắc**. Đừng báo thiếu, đừng đề xuất tạo sẵn. Skill `/domain-modeling` (gọi qua `/grill-with-docs` và `/improve-codebase-architecture`) sẽ tạo chúng dần khi thuật ngữ hoặc quyết định thực sự được chốt.

## Cấu trúc file

Repo này là single-context:

```
/
├── GLOSSARY.md
├── docs/adr/
│   ├── 0001-<quyet-dinh>.md
│   └── 0002-<quyet-dinh>.md
└── src/
```

## Dùng đúng thuật ngữ trong glossary

Khi kết quả đầu ra nhắc đến một khái niệm domain (tiêu đề issue, đề xuất refactor, giả thuyết, tên test), dùng đúng thuật ngữ đã định nghĩa trong `GLOSSARY.md`. Không dùng các từ đồng nghĩa mà glossary đã ghi là nên tránh.

Nếu khái niệm cần dùng chưa có trong glossary, đó là một tín hiệu: hoặc bạn đang tự đặt ra từ ngữ mà dự án không dùng (cân nhắc lại), hoặc glossary thực sự còn thiếu (ghi chú lại cho `/domain-modeling`).

## Nêu rõ khi mâu thuẫn với ADR

Nếu kết quả đầu ra mâu thuẫn với một ADR đã có, phải nêu rõ thay vì lặng lẽ làm khác:

> _Mâu thuẫn với ADR-0007 (event-sourced orders), nhưng nên xem xét lại vì…_
