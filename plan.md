# Kế hoạch tổng thể đồ án

Nhóm 10 · Đề tài 07 · ET4230. Mô phỏng Distance Vector (DV) và Link State (LS) trên cùng topology và lịch sự kiện để so sánh số round hội tụ, lượng update, chi phí route và số hop. [Hướng dẫn đồ án](docs/Nhom10_D07_Huong_dan.pdf) · [Quy ước kỹ thuật](AGENT.md)

Sprint 1 và 2 có thể triển khai song song trên nền mô phỏng của Người 1. Sprint 3 phối hợp với Người 2 để thêm các biến thể DV và dùng LS để đối chiếu. Sprint 4 lấy cấu hình S4 từ Sprint 3 và chạy thí nghiệm sau khi bộ test tích hợp đạt. Sprint 5 dùng CSV, biểu đồ và log đã bàn giao để hoàn thiện báo cáo.

## Người 1 — Nền mô phỏng

- [x] Tạo `Message`, `Node` và `Simulator` trong `src/core.py`. Message gửi ở round `t` đến ở round `t+1`.
- [x] Tạo topology dạng chuỗi, tam giác và ngẫu nhiên liên thông trong `src/topology.py`. Cùng seed tái tạo được topology và link cost.
- [x] Xử lý sự kiện `down`, `up` và `cost` trước khi giao message. Khi link đứt, cả hai node đầu link được báo ngay và message đang truyền qua link bị loại.
- [x] Đếm message và entry. Xác nhận hội tụ khi bảng định tuyến ổn định `2T` round và không còn LSA đang truyền.
- [x] Viết test cho nền mô phỏng, link event, topology theo seed và lệnh tạo hình. Đã kiểm tra luồng gửi và nhận bằng node giả.
- [x] Xuất ba PDF cho mục 3.5. Hình chuỗi A–B–C, vòng ba node và topology ngẫu nhiên seed 7 đều có link cost và đánh dấu link bị đứt.
- [x] Viết README tiếng Việt, thêm `make venv` và `.gitignore`.
- [x] Có bản thảo cục bộ Chương 1 và Chương 3 tại `report/Chuong1_Chuong3.docx`.

Sau Sprint 1–2, Người 1 ghép DV và LS vào `Simulator`, chạy cả hai trên cùng topology 5 node và cùng lịch sự kiện. Người 1 phối hợp với Người 2–3 sửa lỗi tích hợp, chạy toàn bộ `pytest` và cập nhật lệnh chạy trong README. Người 5 dùng kết quả kiểm thử này khi chốt cấu hình thí nghiệm.

## Sprint 1 — Người 2 — Distance Vector

- [x] Viết `src/dv.py` theo giao diện `Node`. Lưu vector mới nhất của từng node láng giềng. Dùng Bellman–Ford phân tán để chọn route có tổng link cost và cost do láng giềng quảng bá thấp nhất.
- [x] Tính lại route khi nhận vector hoặc khi có sự kiện `down`, `up`, `cost`. Xóa vector của láng giềng khi link đứt. Đánh dấu route có cost từ `INF` trở lên là không tới được.
- [x] Gửi update định kỳ mỗi `T` round. Khi bật triggered update, gửi thêm update nếu bảng định tuyến thay đổi. Chốt cách tạo vector gửi đi với Người 4.
- [x] Kiểm thử chi phí và next hop trên topology 5 node có đáp án tính tay. Kiểm tra route sau khi đứt link, nối lại link và đổi link cost.

Bàn giao `src/dv.py`, cấu hình `T` và `INF`, cùng bộ test đạt để Người 1 tích hợp.

## Sprint 2 — Người 3 — Link State

- [x] Viết `src/ls.py`. Phát LSA khi khởi động hoặc khi link kề thay đổi. Mỗi LSA mang ID node phát, sequence number, danh sách láng giềng và link cost.
- [x] Lưu LSA mới nhất theo node phát trong LSDB. Loại bản cũ và bản trùng, rồi flood bản mới đến các láng giềng khác node vừa gửi.
- [x] Tính route bằng Dijkstra với `heapq` trên các link được cả hai đầu quảng bá. Khi link nối lại, hai đầu trao đổi toàn bộ LSDB để đồng bộ.
- [x] Kiểm thử LS trên topology 5 node và ba loại sự kiện link. Sau hội tụ, các node trong cùng thành phần liên thông thống nhất LSA của các node thuộc thành phần đó.
- [x] Kiểm thử tự động DV và LS trên fixture `five_node_topology` với `T=1` và `INF=25`. Đổi cost B–C thành 9, ngắt C–D rồi nối lại C–D với cost 1. Chờ hội tụ sau mỗi sự kiện và đối chiếu chi phí, đường đi theo next hop với Dijkstra.

Bàn giao `src/ls.py` cùng bộ test đạt cho định tuyến, lọc LSA và đồng bộ LSDB sau khi nối link.

## Sprint 3 — Người 4 — Count-to-infinity

- [x] Thêm split horizon để bỏ route có next hop là node nhận khi gửi vector. Thêm poison reverse để quảng bá route đó với cost `INF`.
- [x] Cho chuỗi A–B–C có link cost 1 hội tụ rồi ngắt B–C, dùng `INF = 16`. Chọn pha gửi định kỳ lệch nhau và ghi lại pha để chạy lại đúng kịch bản.
- [x] Chạy DV thường, split horizon và poison reverse với triggered update bật và tắt. Chạy thêm LS trên cùng kịch bản. Vẽ cost của A và B đến C theo từng round từ log.
- [x] Kiểm thử count-to-infinity trên chuỗi và dựng topology có vòng ba node để minh họa trường hợp split horizon và poison reverse vẫn có thể gặp vòng lặp.

Bàn giao cấu hình S4, log theo round và biểu đồ tái tạo được cho Người 5. Log cần cho thấy cost của DV thường tăng qua các round, kèm kết quả của từng biến thể trên cùng kịch bản.

## Sprint 4 — Người 5 — Thí nghiệm

- [x] Viết `src/truth.py` để tính đáp án Dijkstra bằng `networkx`. Kiểm tra cost trong bảng định tuyến và lần theo next hop để xác nhận đường đi đến đúng đích với cùng cost.
- [x] Phối hợp với Người 1 chạy bộ test tích hợp trên ít nhất 100 topology ngẫu nhiên liên thông. Kiểm tra thêm topology mất liên thông, các sự kiện link và khả năng tái tạo kết quả khi dùng lại cùng seed.
- [x] Viết `src/runner.py` để đọc cấu hình JSON từ `configs/`. Ghép mỗi lượt chạy DV và LS theo cùng topology, sự kiện và seed. Dùng cùng `T` để tính ngưỡng `2T` cho cả hai giao thức.

| Kịch bản | Tham số đề xuất và cách chạy |
|---|---|
| S1 — Hội tụ ban đầu | Chạy với 10, 20 và 50 node. Dùng link cost cố định 1, ngẫu nhiên 1–10 và ngẫu nhiên 1–100. |
| S2 — Ngắt và nối link | Chạy với 1, 3, 5 và 10 lần thay đổi. Chờ hội tụ sau mỗi sự kiện trước khi áp dụng sự kiện kế tiếp. |
| S3 — Chu kỳ update | Chạy với `T` bằng 1, 3, 5 và 10 round. |
| S4 — Count-to-infinity | Dùng cấu hình và các biến thể DV do Người 4 bàn giao. Dùng LS để đối chiếu. |

- [x] Giữ bậc trung bình khoảng 3–4 cho topology ngẫu nhiên và chạy ít nhất 5 seed cho mỗi cấu hình. Xuất CSV từ runner với số round hội tụ, lượng message và entry, tỷ lệ route đúng, cost và số hop trung bình.
- [x] Tính trung bình và độ lệch chuẩn theo seed. Vẽ biểu đồ có tên, chú giải và đơn vị. Đối chiếu DV và LS với Dijkstra, so các biến thể với DV thường và so lượng update của DV với LS.

Bàn giao cấu hình, CSV và biểu đồ của cả S1–S4. Chạy lại cùng cấu hình và seed để xác nhận CSV khớp từng byte.

## Sprint 5 — Cả nhóm — Báo cáo và nộp bài

- [ ] **Người 1** hoàn thiện Chương 1, Chương 3 và mục 7.2. Đưa ba hình topology vào mục 3.5, chuẩn bị bìa và bảng phân công đủ năm thành viên.
- [ ] **Người 2** viết mục 2.1, 5.1, 6.1, 6.2.
- [ ] **Người 3** viết mục 2.3–2.5, 5.2, 6.3 và làm một bộ slide bảo vệ chung cho cả nhóm (khoảng 8–10 slide).
- [ ] **Người 4** viết mục 2.2, 5.5, 7.1 và quay video demo dài 3–5 phút.
- [ ] **Người 5** viết Chương 4, gồm mốc so sánh ở mục 4.4, và các mục 5.3, 5.4, 6.4. Ghép báo cáo PDF, mục lục, tài liệu tham khảo và phụ lục.
- [ ] **Cả nhóm** rà bảng và biểu đồ theo CSV từ runner. Hoàn thiện nhật ký đóng góp, ghi nguồn trong Phụ lục E và khai báo hỗ trợ của AI trong Phụ lục B.
- [ ] **Cả nhóm** chạy lại hướng dẫn trong README trên máy khác, kiểm tra đầu ra và tập bảo vệ phần DV, LS, count-to-infinity và kết quả thí nghiệm.
- [ ] **Người 1** đóng gói báo cáo PDF, mã nguồn, cấu hình JSON, CSV, script vẽ hình, README, slide và video theo tên `ET4230_HK[ky]_N10_D07.zip` để cả nhóm kiểm tra trước khi nộp.

Mỗi phần làm trên nhánh riêng. Chạy `pytest` trước khi commit và ghi nhật ký theo ngày, công việc và mã commit.
