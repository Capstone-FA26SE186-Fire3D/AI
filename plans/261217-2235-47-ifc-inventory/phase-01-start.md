---
phase: 1
title: "Lập bảng đối chứng theo tầng"
status: pending
priority: P1
dependencies: []
---

# Lập bảng đối chứng theo tầng

## Mục tiêu

Chứng minh số đối tượng vật lý khác số cấu kiện hình học ở đâu.

Dùng mô hình được phép chia sẻ và bảng đếm độc lập của Docs #40. Không thay đổi RAG hoặc hợp đồng dựng gói đang dùng.

## Tệp cần đối chiếu

- `ifc-worker/worker/pipeline/metadata.py`
- `ifc-worker/tests/fixtures/make_ifc.py`
- `ifc-worker/tests/test_process.py`

## Công việc

- [ ] Chốt hash file, phiên bản worker và bảng đếm bằng bản vẽ từ người kiểm độc lập. So từng tầng, hầm, mái, không gian, cửa và thang. Ghi chênh lệch kèm mã đối tượng. Không dùng chính worker tạo đáp án.
- [ ] Tạo ca lặp nhỏ có một thang hai vế, vế rời và cửa có/không có thuộc tính. Đối chiếu quan hệ cha–con, trường suy luận và số đã xác nhận. Không gộp bằng khoảng cách hoặc tên.
- [ ] Đo số phần tử trước và sau lọc node, giới hạn 20.000 và khử trùng GlobalId. Thử 19.999, 20.000, 20.001 bằng dữ liệu kiểm thử cô lập. Không đưa danh sách đã cắt thành tổng nghiệp vụ.


<!-- Red team -->
Sử dụng bảng đối chứng của Docs #143. Khớp SHA-256 IFC, revision, SHA worker và bảng đếm độc lập theo tầng. Với bản worker mới, ghi cặp SHA trước và sau trên cùng đầu vào. Bàn giao cả hai đầu ra khi thay đổi metadata.

## Kiểm tra và điều kiện hoàn tất

Tại `ifc-worker` chạy `ak host gate -- python -m pytest tests/test_process.py` trong môi trường đã cài phụ thuộc. Lưu riêng kết quả file thật, ca tạo có kiểm soát và kích thước đầu ra.

## Giới hạn và xử lý khi có sai lệch

Không thay đổi RAG, nhà cung cấp AI hoặc thuật toán game. Chỉ bổ sung trường dữ liệu sau khi BE và các bên đọc xác nhận tương thích.

Chỉ sử dụng môi trường và dữ liệu thử được phép. Lưu kết quả đã ẩn danh theo mã ca, phiên bản, dự kiến, thực tế, người thử và ngày. Đánh dấu rõ ca chưa chạy.
