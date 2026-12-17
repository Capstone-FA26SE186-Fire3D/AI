---
phase: 2
title: "Giữ liên kết hình học và truy vết lỗi"
status: pending
priority: P1
dependencies: [1]
---

# Giữ liên kết hình học và truy vết lỗi

## Mục tiêu

Tách thống kê khỏi danh sách portal, bảo toàn dữ liệu hiện có và chỉ bổ sung trường đã thống nhất với BE và FE.

Chỉ bắt đầu khi có kết quả đối chứng của giai đoạn 1. Dùng mô hình được phép chia sẻ và bảng đếm độc lập của Docs #40. Không thay đổi RAG hoặc hợp đồng dựng gói đang dùng.

## Tệp cần đối chiếu

- `ifc-worker/worker/pipeline/metadata.py`
- `ifc-worker/worker/pipeline/process.py`
- `ifc-worker/tests/test_process.py`

## Công việc

- [ ] Giữ nguyên node GLB cùng từng GlobalId hợp lệ trong phạm vi contract. Nếu mất quan hệ, mất node hoặc vượt giới hạn, trả trạng thái không đầy đủ thông qua cơ chế QA đã thống nhất. Khi chưa thống nhất, dừng ở bằng chứng và không phát hành thay đổi.
- [ ] Kiểm tra bước xử lý, mã lỗi, GlobalId, tầng và khu vực có nguồn xác định. Phân biệt lỗi mô hình với lỗi hạ tầng cho phép thử lại. Không trả đường dẫn, liên kết ký hay tên người dùng trong thông báo.
- [ ] So gói trước và sau bằng cùng file, bảng ánh xạ và trình đọc hiện có. Thử job gián đoạn, gửi lại và lỗi không có vị trí. Kiểm tra FE #321 và BE #257 liên kết đúng lần chạy.


<!-- Red team -->
Kiểm tra bằng cả hai schema trong ifc-worker/contracts. Thông báo giới hạn qua QA đã thống nhất, không thêm thuộc tính ở cấp gốc hay vượt maxItems. Tránh để ca cắt danh sách vẫn báo số liệu đầy đủ.


<!-- Red team -->
Trong ca lỗi không có vị trí, kiểm tra dữ liệu evidence và ifcGlobalIds không kèm đường dẫn cục bộ hoặc URL có quyền truy cập. Không bổ sung trường không được schema chấp nhận.

## Kiểm tra và điều kiện hoàn tất

Chạy lại bộ `tests/test_process.py`, đối chiếu một lượt thật và so kết quả thủ công với bảng độc lập. Không có liên kết mất âm thầm hoặc số chưa biết bị báo bằng 0.

## Giới hạn và xử lý khi có sai lệch

Dừng khi trình đọc cũ không chấp nhận, sai số không giải thích được hoặc lộ dữ liệu. Giữ nguyên file nguồn và đầu ra trước đó để đối chiếu, quay về worker tương thích.

Chỉ sử dụng môi trường và dữ liệu thử được phép. Lưu kết quả đã ẩn danh theo mã ca, phiên bản, dự kiến, thực tế, người thử và ngày. Đánh dấu rõ ca chưa chạy.
