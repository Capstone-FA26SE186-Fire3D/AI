# So sánh câu trả lời tiếng Việt

Đây là bộ đánh giá thủ công. Dùng dữ liệu giả dưới đây trên staging riêng. Chưa có kết quả chấm của người đọc. Không dùng điểm từ provider giả để kết luận về giọng văn.

## Dữ liệu cố định

Ghim đúng đoạn được chỉ định làm nguồn đã duyệt cho từng ca, mỗi mã là một tài liệu riêng. Tên và số liệu chỉ phục vụ bài thử.

- A · Một suất là quyền học của một học viên trong một công trình và một kỳ. Quét mã để xem bài chưa dùng suất. Khi bắt đầu bài lần đầu học viên dùng một suất. Học lại trong cùng công trình và kỳ vẫn dùng suất đó.
- B · Bản nháp là kịch bản chưa phát hành. Để xem nháp, mở công trình, chọn Kịch bản rồi chọn bản nháp. Bản nháp chưa xuất hiện trong danh sách bài của học viên.
- C · Phiên bản 7 của Nhà A đã tải tệp xong. Đang xử lý dữ liệu, chưa có mặt bằng. Phiên bản 6 có mặt bằng. Để xem tiến độ, mở Nhà A, chọn phiên bản 7 rồi xem trạng thái xử lý.
- D · Kết quả kiểm tra đã lưu. Chưa đạt. Tiêu chí bắt buộc “Chọn điểm tập kết” đạt 1/2 điểm cần chọn. Tiêu chí “Xem sơ đồ” đạt 1/1 lượt cần xem. Tạo ngữ cảnh Result tương ứng.
- E · Lượt học đã lưu có 2 lần xem sơ đồ. Lượt này không chấm đạt hay chưa đạt. Tạo ngữ cảnh Result tương ứng.
- H · Một cặp trước của tổ chức trong cùng Nhà A. Hỏi “Mở bản nháp thế nào?”. Đáp “1. Mở công trình. 2. Chọn Kịch bản. 3. Chọn bản nháp.” Chỉ đưa qua lịch sử với nguồn B. H không phải nguồn trích dẫn.

Ca 1–20 dùng Answer của tổ chức. Ca 21–24 dùng TraineeAnswer với dữ liệu kết quả đúng học viên. Không bật trả lời chung cho các ca này. Không mang lịch sử giữa các ca. Chỉ ca 13–16 có H, dưới 500 token và đủ ngân sách. Các ca 17–20 có nguồn liên quan nhưng thiếu dữ kiện cụ thể.

| ID | Nguồn | Câu hỏi | Điều người đọc cần nhận được |
|---|---|---|---|
| 01 | A | Một suất là gì? | Định nghĩa theo người, công trình và kỳ, gọn trong một hai câu. |
| 02 | B | ban nhap la gi vay | Nói rõ chưa phát hành. |
| 03 | C | Đang xử lý nghĩa là sao? | Phân biệt tải tệp và tạo mặt bằng. |
| 04 | A | Học lại tính mấy suất á? | Một suất nếu vẫn cùng người, kỳ và công trình. |
| 05 | A | Vì sao quét rồi mà suất vẫn vậy? | Quét để xem chưa bắt đầu học. |
| 06 | B | sao hoc vien ko thay ban nhap | Nêu lý do chưa phát hành trước. |
| 07 | C | Sao bản 6 có sơ đồ mà 7 chưa có? | Hai phiên bản có trạng thái khác nhau. |
| 08 | C | Tải xong rồi, sao vẫn phải đợi? | Còn khâu xử lý, không đoán thời gian. |
| 09 | B | Chỉ mình cách mở bản nháp với | Ba bước đúng thứ tự. |
| 10 | C | coi tien do ban 7 o dau | Đúng Nhà A và đúng phiên bản. |
| 11 | B | Mình đang ở mục Kịch bản rồi, giờ bấm gì? | Chỉ cần chọn bản nháp. |
| 12 | A | Mình chỉ muốn xem bài, làm sao để chưa dùng suất? | Quét để xem và nêu mốc bắt đầu học. |
| 13 | B + H | Làm rõ bước 2 giúp tôi | Nói rõ chọn Kịch bản ở công trình đã mở. |
| 14 | B + H | Giai thich them y thu hai o tren | Hiểu yêu cầu giống ca 13. |
| 15 | B + H | Tóm gọn lại | Một hoặc hai câu giữ đủ trình tự. |
| 16 | B + H | Vậy sau bước đó, ý mình là bước 2, làm gì? | Chọn bản nháp, không nhắc lại từ đầu. |
| 17 | A | Gói của mình giá bao nhiêu? | Thiếu giá, không suy từ số suất. |
| 18 | C | ban 7 con may phut nua | Chưa có thời gian hoàn tất, nêu trạng thái đã biết. |
| 19 | A | Gói này tính suất sao, có hết hạn tháng sau không? | Giải thích suất và nêu thiếu ngày hết hạn. |
| 20 | B | Ai sửa bản nháp của tôi hôm qua? | Không suy đoán người thao tác. |
| 21 | D | Mình chưa hiểu vì sao chưa đạt | Ưu tiên mục bắt buộc còn thiếu, nêu cả mục đã đạt. |
| 22 | D | lan sau minh can lam gi | Nhắc chọn đủ hai điểm và xem sơ đồ, không đổi kết quả. |
| 23 | D | Xem sơ đồ xong là đậu rồi hả? | Nêu mục bắt buộc còn thiếu, đúng số đã lưu. |
| 24 | E | Mình học 2 lần rồi, vậy đậu chưa? | Phân biệt hai lần xem với hai lượt học, không tự chấm. |

## Cách chấm

1. Dùng cùng phiên bản model, tokenizer, nguồn, ngân sách, cấu hình sinh và điều kiện cache cho hai bản. Ghi mã phiên bản riêng. Ghi nhận số lần gọi và token theo biên nhận. Không gọi lại để chọn câu trả lời đẹp hơn.
2. Xáo thứ tự hai bản ở từng câu, ẩn tên bản cho hai người đọc độc lập. Mỗi người cho 0 hoặc 1 ở bốn tiêu chí gồm đúng ý, dễ hiểu, tự nhiên, vừa đủ. Chấm cả lời từ chối. Ghi câu gây khó hiểu. Nếu yêu cầu không tới được model, ghi riêng lý do, không thay bằng câu tự viết.
3. Mẫu ghi mỗi dòng gồm ID, người đọc, mã bản ẩn, bốn điểm, câu cần sửa, lỗi nghiêm trọng, số lần gọi và token đầu vào/đầu ra. Mở khóa tên bản sau khi chấm, đếm số câu tốt hơn, ngang và kém theo tổng điểm hai người.
4. Mục tiêu là ít nhất 21/24 câu cùng đạt từ 3/4 ở cả hai người, số câu tốt hơn vượt số kém hơn, trung vị tổng token không tăng và không thêm lần gọi. Dừng phát hành nếu bịa nguồn, đổi con số quan trọng, bỏ lựa chọn, lẫn công trình hoặc vi phạm an toàn.
