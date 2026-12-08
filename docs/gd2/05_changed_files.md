# GD2 — File mới và sửa

Không có Git repository ở thời điểm audit; phân loại so với danh sách 50 file GD1 và các thay đổi được thực hiện trong lượt GD2. Không liệt kê .venv, package cache, logs hoặc secrets.

| File | Trạng thái | Lý do |
|---|---|---|
| [.env.example](../../.env.example) | Modified | Timeout/session/SQL auth và TLS policy |
| [README.md](../../README.md) | Modified | Hướng dẫn GD2 và giữ liên kết GD1 |
| [docs/gd2/01_initial_audit.md](../../docs/gd2/01_initial_audit.md) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/02_operations.md](../../docs/gd2/02_operations.md) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/03_gd1_business_test_status.md](../../docs/gd2/03_gd1_business_test_status.md) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/04_handover.md](../../docs/gd2/04_handover.md) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/05_changed_files.md](../../docs/gd2/05_changed_files.md) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/environment_probe.json](../../docs/gd2/environment_probe.json) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/login_smoke.png](../../docs/gd2/login_smoke.png) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/pytest_results.xml](../../docs/gd2/pytest_results.xml) | New | Implementation/test/documentation/evidence GD2 |
| [docs/gd2/validation_results.json](../../docs/gd2/validation_results.json) | New | Implementation/test/documentation/evidence GD2 |
| [pytest.ini](../../pytest.ini) | New | Implementation/test/documentation/evidence GD2 |
| [requirements.lock.txt](../../requirements.lock.txt) | New | Implementation/test/documentation/evidence GD2 |
| [requirements.txt](../../requirements.txt) | Modified | Chú thích lock + tzdata |
| [setup.ps1](../../setup.ps1) | New | Implementation/test/documentation/evidence GD2 |
| [src/config/settings.py](../../src/config/settings.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/db/bootstrap.py](../../src/db/bootstrap.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/db/connection.py](../../src/db/connection.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/db/schema_compare.py](../../src/db/schema_compare.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/db/transactions.py](../../src/db/transactions.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/main.py](../../src/main.py) | Modified | CLI/GUI entrypoint |
| [src/models/entities.py](../../src/models/entities.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/repositories/foundation.py](../../src/repositories/foundation.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/services/auth.py](../../src/services/auth.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/services/bootstrap_admin.py](../../src/services/bootstrap_admin.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/services/dashboard.py](../../src/services/dashboard.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/services/security.py](../../src/services/security.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/services/users.py](../../src/services/users.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/ui/windows.py](../../src/ui/windows.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/ui/workers.py](../../src/ui/workers.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/utils/errors.py](../../src/utils/errors.py) | New | Implementation/test/documentation/evidence GD2 |
| [src/utils/logging_config.py](../../src/utils/logging_config.py) | New | Implementation/test/documentation/evidence GD2 |
| [tests/gd2/test_foundation.py](../../tests/gd2/test_foundation.py) | New | Implementation/test/documentation/evidence GD2 |
| [tests/gd2/test_gui.py](../../tests/gd2/test_gui.py) | New | Implementation/test/documentation/evidence GD2 |
| [tests/gd2/test_sql_server.py](../../tests/gd2/test_sql_server.py) | New | Implementation/test/documentation/evidence GD2 |
| [tools/generate_models.py](../../tools/generate_models.py) | New | Implementation/test/documentation/evidence GD2 |
| [tools/report_gd2.py](../../tools/report_gd2.py) | New | Implementation/test/documentation/evidence GD2 |

Các file SQL/manifest, tài liệu GD1 01–13, Mermaid và tests/test_gd1_artifacts.py được bảo toàn. Không chạy lại tools/build_gd1.py hay tools/validate_gd1.py để ghi đè báo cáo baseline GD1.
