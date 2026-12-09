# Mô phỏng định tuyến

Nhóm 10 - Đề tài 07

Chương trình mô phỏng mạng chạy theo từng round. Theo lịch đặt trước, các sự kiện link failure, link recovery hoặc đổi link cost sẽ được áp dụng vào topology. Trong lúc chạy, chương trình đếm số update message mà các node gửi cho nhau, đếm số entry trong các message đó, và đo convergence time (tính bằng số round) sau mỗi sự kiện.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Mở terminal tại thư mục dự án. Chạy lần lượt các lệnh để tạo môi trường ảo, cài thư viện, chạy kiểm thử và tạo hình.

Với GNU Make, tạo môi trường ảo `.venv` bằng lệnh sau.

```sh
make venv
```

Sau khi chạy `make venv`, tiếp tục từ dòng thứ hai trong khối lệnh tương ứng với hệ điều hành.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest matplotlib networkx
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m plots.draw_topologies
```

**Linux hoặc macOS**

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pytest matplotlib networkx
python -m pytest -q
python -m plots.draw_topologies
```

Nếu các bài kiểm thử đều đạt, kết quả sẽ hiện số bài kèm chữ `passed`.

## Hình cho báo cáo

Lệnh chạy `plots.draw_topologies` tạo ba file PDF vector cho mục 3.5 trong thư mục `plots/figures/`.

- Chuỗi A–B–C với liên kết B–C bị đứt. [chain.pdf](plots/figures/chain.pdf)
- Vòng ba node với liên kết B–C bị đứt. [triangle.pdf](plots/figures/triangle.pdf)
- Topology ngẫu nhiên liên thông có 8 node, trung bình 3 liên kết mỗi node và chi phí từ 1 đến 10. Dùng seed 7 để tạo lại cùng topology. [random-seed-7.pdf](plots/figures/random-seed-7.pdf)

Thêm `--output-dir` kèm đường dẫn để lưu hình vào thư mục khác.

## Cấu trúc thư mục

```text
.
├── src/
│   ├── core.py                     # Chạy mô phỏng theo round, xử lý sự kiện và đo hội tụ
│   └── topology.py                 # Tạo topology dạng chuỗi, tam giác và ngẫu nhiên
├── plots/
│   ├── draw_topologies.py          # Tạo các hình PDF cho mục 3.5
│   └── figures/
│       ├── chain.pdf               # Hình chuỗi A–B–C
│       ├── triangle.pdf            # Hình vòng ba node
│       └── random-seed-7.pdf       # Hình topology ngẫu nhiên với seed 7
├── docs/
│   └── Nhom10_D07_Huong_dan.pdf    # Tài liệu hướng dẫn đồ án
├── report/
│   └── Chuong1_Chuong3.docx        # Bản thảo Chương 1 và Chương 3
├── tests/
│   ├── test_core.py                # Kiểm thử giao diện node và giao thông điệp
│   ├── test_simulator_events.py    # Kiểm thử sự kiện liên kết, bộ đếm và hội tụ
│   ├── test_topology.py            # Kiểm thử các dạng topology và khả năng tái tạo theo seed
│   └── test_topology_figures.py    # Kiểm tra lệnh tạo đủ ba tệp PDF
├── .gitignore                      # Quy định các tệp Git bỏ qua
├── AGENT.md                        # Quy ước kỹ thuật và phân công của nhóm
├── Makefile                        # Lệnh make venv để tạo môi trường ảo
├── plan.md                         # Kế hoạch và tiến độ từng nhiệm vụ
├── pytest.ini                      # Cấu hình đường dẫn import khi chạy pytest
└── README.md                       # Hướng dẫn cài đặt và chạy dự án
```
