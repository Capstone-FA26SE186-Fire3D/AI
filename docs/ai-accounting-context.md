# RAG v2 · Hạn mức và ngữ cảnh tùy chọn

Áp dụng cho hợp đồng BE #271–274. Nếu không có `accounting`, yêu cầu cũ giữ nguyên đơn vị, cách trả usage và cơ chế phục hồi. Không gửi `supplement` nếu chưa có hợp đồng chi phí. Học viên chỉ dùng `accounting`.

## Chuẩn bị trên môi trường thử

1. Dùng embedding cục bộ (`EMBED_PROVIDER=local`). Chọn đúng model mà cổng trả về, đối chiếu đơn giá với phiên bản BE. Luồng này không gọi công cụ ngoài, không dùng MCP và không gửi trường giá vào prompt.
2. Cấu hình `ACCOUNTING_TOKENIZER_MODEL` trùng tên model, `ACCOUNTING_TOKENIZER_PATH` trỏ đến tệp tokenizer.json tương thích của **chính model đó** trên máy dịch vụ. `ACCOUNTING_FRAMING_TOKENS` là phần khung tin nhắn đã đo của cổng, ngoài nội dung và schema. Không dùng tokenizer embedding thay thế. Tệp được nạp ở máy dịch vụ và giữ trong bộ nhớ, cần khởi động lại sau khi thay tệp.
3. Dùng cổng có xác nhận bộ đếm và chi phí. Đối chiếu số token đầu vào với usage thực cho hỏi đáp, soạn thảo, dữ liệu tiếng Việt, schema, BIM và các mốc 500/501. Kiểm tra hệ số khung sau mỗi lần đổi model hoặc cổng. Nếu thiếu tokenizer tương thích hoặc không xác minh được giới hạn trên, giữ chế độ mới tắt. Tên model trùng chưa đủ để xác nhận bộ đếm.
4. Kiểm tra với BE trên quỹ thử, giữ bốn cờ ngữ cảnh và lịch sử tắt cho tới khi đã đối soát. Bật từng thao tác riêng sau khi kiểm tra quyền, dữ liệu thay đổi, chi phí, thời gian chờ và tải đồng thời. Không đổi số dư cũ. Việc gộp mã không thay đổi cấu hình máy chủ.

## Hành vi cần kiểm tra

- Mỗi yêu cầu có hợp đồng thực hiện tối đa một lần sinh. Giữ chỗ cho đầu ra theo BE, giới hạn sinh theo mức nhỏ hơn giữa chính sách và cấu hình AI. Cắt nguồn ít liên quan nếu thiếu chỗ, giữ nguyên BIM. Kiểm tra chi phí tối đa trước khi sinh. Không thử sửa JSON hoặc gọi lại để trả lời chung.
- `building_facts` và `previous_answer` là dữ liệu có nhãn trong JSON người dùng, không phải nguồn trích dẫn. Mỗi phần tối đa 500 token tính cả nhãn, tôn trọng trần thấp hơn. Bỏ nguyên cặp nếu không đủ chỗ. Với câu cần cặp cũ, yêu cầu hỏi lại rõ hơn. Trường chưa lưu không được gửi cùng lịch sử. BE chịu trách nhiệm xác thực, kiểm tra quyền, chọn một cặp hợp lệ và ghim phiên bản.
- Khi chưa gọi model, từ chối bằng 422 và không tạo báo cáo giả. Khi model đã trả lời, `usage.calls` có một mã ổn định trong phạm vi request. Cache, lịch sử và ngữ cảnh đã nằm trong đầu vào. BE quyết định thu hoặc nhả hạn mức theo kết quả. Đọc lại cùng request ID trả nguyên báo cáo.
- Khi không rõ kết quả hoặc báo cáo không hợp lệ, tra cứu cùng ID và dùng luồng đối soát của BE. Worker không tự sinh lại cho khoản đang giữ. Payload lưu phục hồi chỉ ghi cờ và loại phản hồi cho yêu cầu có hợp đồng. Không ghi chi tiết ngữ cảnh vào nhật ký.
- Chạy `python -m pytest -q tests/requests/test_metered.py` từ rag-api. Dữ liệu giả và tokenizer thử chỉ xác nhận logic, không thay thế kiểm tra cổng thật.
