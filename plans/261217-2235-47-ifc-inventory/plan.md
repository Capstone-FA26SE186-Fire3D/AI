---
title: "Đối chứng cấu kiện và lỗi của IFC worker"
description: "Worker cung cấp dữ liệu đủ để giải thích số liệu IFC, chỉ đúng cấu kiện lỗi và phân biệt dữ liệu thiếu với kết quả bằng 0."
status: pending
priority: P1
issue: 47
branch: plan/issue-47-ifc-inventory
tags: [review-3, ai]
created: 2026-12-17
---

# Đối chứng cấu kiện và lỗi của IFC worker

[AI #47](https://github.com/Capstone-FA26SE186-Fire3D/AI/issues/47) · Review 3 · Góp ý 1, 4, 5, 7, 20 · develop `2d3e7a6`

Worker cung cấp dữ liệu đủ để giải thích số liệu IFC, chỉ đúng cấu kiện lỗi và phân biệt dữ liệu thiếu với kết quả bằng 0.

**Điều kiện thực hiện.** Dùng mô hình được phép chia sẻ và bảng đếm độc lập của Docs #40. Không thay đổi RAG hoặc hợp đồng dựng gói đang dùng.

## Phases

| # | Phase | Status |
|---|---|---|
| 1 | [Lập bảng đối chứng theo tầng](./phase-01-start.md) | Pending |
| 2 | [Giữ liên kết hình học và truy vết lỗi](./phase-02-verify.md) | Pending |

## Tiêu chí nghiệm thu

- [ ] So sánh đầu ra với bản vẽ được đếm độc lập. Thử hầm, mái, hành lang, cửa thường, cửa được gợi ý, một cầu thang hai vế và vế thiếu quan hệ cha. Tách đối tượng nghiệp vụ và cấu kiện hình học.
- [ ] Không làm mất GlobalId, liên kết node GLB hay metadata đầu vào cho bộ dựng gói. Với danh sách bị giới hạn, thiếu quan hệ hoặc thiếu hình học, không tuyên bố tổng số chính xác nếu chưa có bằng chứng đầy đủ.
- [ ] Giữ bước xử lý, lý do, mã lỗi, GlobalId và thông tin tầng hoặc khu vực khi biết. Thử trường hợp không định vị được và lỗi hạ tầng có thể chạy lại. Không trả đường dẫn nội bộ hay URL ký.
- [ ] Đối chiếu `ifc-worker/tests/test_process.py` với một file thật có quyền sử dụng. Báo riêng số ca tổng hợp và số ca trên file thật, thời gian từng bước, phiên bản file và chênh lệch.

## Căn cứ và giới hạn

Trên `develop` tại `2d3e7a6`, `ifc-worker/worker/pipeline/metadata.py` dòng 235–254 giữ tín hiệu cửa thoát, lọc theo GlobalId và node hình học, giới hạn danh sách portals. `process.py` dòng 49 đã có ifcGlobalIds. Không thể suy ra số cầu thang vật lý chỉ từ số portal.

Không thay đổi RAG, nhà cung cấp AI hoặc thuật toán game. Chỉ bổ sung trường dữ liệu sau khi BE và các bên đọc xác nhận tương thích.

## Validation Log

Ngày 17/12/2026, chủ dự án xác nhận tạo issue theo bản dự thảo, lập kế hoạch cho sáu repo và hoãn gameplay. Kế hoạch chỉ mô tả công việc, chưa có kết quả chạy sản phẩm.

### Verification Results

Đã so nội dung với issue, phiên bản nguồn, đường dẫn từng tệp, phạm vi ngoài gameplay và tiêu chí của cả hai giai đoạn. Có thể bắt đầu đối chiếu. Các phép đo thật là điều kiện nghiệm thu sau này.

## Red Team Review

**Giai đoạn 2.** Lược đồ giới hạn 20.000 đối tượng và cấm trường đầu ra lạ. Thêm cờ tùy ý sẽ làm hỏng tệp hợp lệ. Căn cứ tại `ifc-worker/contracts/building-metadata.schema.json:7,20–22`. Kiểm tra bằng cả hai schema trong ifc-worker/contracts. Thông báo giới hạn qua QA đã thống nhất, không thêm thuộc tính ở cấp gốc hay vượt maxItems. Tránh để ca cắt danh sách vẫn báo số liệu đầy đủ.

Bổ sung mốc so sánh bất biến để loại trừ sai khác do đổi file.

**Kiểm tra dữ liệu trong giai đoạn 2.** Trong ca lỗi không có vị trí, kiểm tra dữ liệu evidence và ifcGlobalIds không kèm đường dẫn cục bộ hoặc URL có quyền truy cập. Không bổ sung trường không được schema chấp nhận.

### Whole-Plan Consistency Sweep

Đã đọc lại plan.md, phase-01-start.md và phase-02-verify.md. Đã đối chiếu liên kết, thứ tự, trách nhiệm và ranh giới dữ liệu giữa hai giai đoạn. Không phát hiện mâu thuẫn giữa các tệp. Các kết quả chưa đo không được tính là đã đạt.

## Quyết định còn mở

Không có quyết định bổ sung để bắt đầu đối chiếu. Khi thiếu dữ liệu hoặc hợp đồng phụ thuộc, dừng tại điều kiện đã ghi trong từng giai đoạn.
