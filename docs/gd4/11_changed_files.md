# GD4 — Files mới/sửa

Không có Git repository baseline, đối chiếu các thay đổi trong task hiện tại. Không liệt kê secrets .env/cache/logs như source deliverable.

| File | Trạng thái |
|---|---|
| [src/repositories/registrations.py](../../src/repositories/registrations.py) | New |
| [src/services/registrations.py](../../src/services/registrations.py) | New |
| [src/services/tickets.py](../../src/services/tickets.py) | New |
| [src/utils/ticket_export.py](../../src/utils/ticket_export.py) | New |
| [src/ui/registration_pages.py](../../src/ui/registration_pages.py) | New |
| [assets/fonts/DejaVuSans.ttf](../../assets/fonts/DejaVuSans.ttf) | New |
| [assets/fonts/LICENSE_DEJAVU.txt](../../assets/fonts/LICENSE_DEJAVU.txt) | New |
| [tests/gd4/conftest.py](../../tests/gd4/conftest.py) | New |
| [tests/gd4/test_workflows_sql.py](../../tests/gd4/test_workflows_sql.py) | New |
| [tests/gd4/test_gd4_unit.py](../../tests/gd4/test_gd4_unit.py) | New |
| [tests/gd4/test_gd4_gui.py](../../tests/gd4/test_gd4_gui.py) | New |
| [tools/gd4_reserve_worker.py](../../tools/gd4_reserve_worker.py) | New |
| [tools/verify_gd4_runtime.py](../../tools/verify_gd4_runtime.py) | New |
| [tools/report_gd4.py](../../tools/report_gd4.py) | New |
| [tools/parse_gd4_diagrams.mjs](../../tools/parse_gd4_diagrams.mjs) | New |
| [tools/check_gd4.py](../../tools/check_gd4.py) | New |
| [README.md](../../README.md) | Modified |
| [src/config/settings.py](../../src/config/settings.py) | Modified |
| [src/db/diagnostics.py](../../src/db/diagnostics.py) | Modified |
| [src/main.py](../../src/main.py) | Modified |
| [src/ui/windows.py](../../src/ui/windows.py) | Modified |

Đủ 12 tài liệu docs/gd4/01–12, 4 Mermaid ở diagrams, XML/JSON/PNG evidence mới; sample PDF tại output/pdf/gd4_ticket_sample.pdf, QR sample đã bị hủy. Không sửa source tests GD1–GD3, models/manifests/DDL 14 bảng, auth hash hoặc credential file. Settings chỉ thêm đọc TTL đã có trong .env.example; MainWindow giữ API cũ và thêm optional service wiring.
