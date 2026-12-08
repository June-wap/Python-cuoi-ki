"""Chạy kiểm tra GD1 và ghi chứng cứ thực tế, không cần dependencies ứng dụng."""
import importlib.util
import io
import json
import shutil
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))


def artifact_files():
    excluded = {"node_modules", "__pycache__", ".git", ".venv", ".pytest_cache"}
    return sorted(p for p in ROOT.rglob("*") if p.is_file() and not (excluded & set(p.relative_to(ROOT).parts)))


def inventory():
    # Ghi trước để kiểm tra relative links trong chính danh sách bàn giao.
    path = ROOT / "docs/13_deliverables.md"
    path.touch(exist_ok=True)
    paths = artifact_files()
    lines = ["# 13. Danh sách file bàn giao GD1", "", "Đường dẫn tương đối từ project root; click để mở. Không liệt kê package cache node_modules, .venv và __pycache__. Các Node dependencies nếu có chỉ phục vụ kiểm cú pháp Mermaid, không làm giao diện ứng dụng.", "", f"Tổng số file nguồn/tài liệu/chứng cứ: {len(paths)}.", "", "| File | Mục đích |", "|---|---|"]
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith("database/"):
            purpose = "Schema/seed/transaction mẫu/kiểm chứng SQL" if p.suffix == ".sql" else "Hợp đồng cột, ràng buộc và indexes"
        elif rel.startswith("docs/diagrams/"):
            purpose = "Mermaid source hoặc chứng cứ parser"
        elif rel.startswith("docs/"):
            purpose = "Tài liệu GD1 hoặc kết quả kiểm tra"
        elif rel.startswith("src/"):
            purpose = "Khung package/điểm vào; chưa triển khai GD2"
        elif rel.startswith("tests/"):
            purpose = "Kiểm tra tĩnh artifact, tương thích pytest/unittest"
        elif "mermaid-validator/" in rel:
            purpose = "Manifest/lock dependency công cụ kiểm Mermaid"
        elif rel.startswith("tools/"):
            purpose = "Công cụ khởi tạo/kiểm chứng bộ bàn giao"
        else:
            purpose = "Hướng dẫn, cấu hình mẫu hoặc dependencies"
        lines.append(f"| [{rel}](../{rel}) | {purpose} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    report = ROOT / "docs/12_validation_report.md"
    report.touch(exist_ok=True)
    result_path = ROOT / "docs/validation_results.json"
    result_path.touch(exist_ok=True)
    inventory()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    print(stream.getvalue())
    now = datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds")
    parsed_path = ROOT / "docs/diagrams/parse_results.json"
    parsed = json.loads(parsed_path.read_text(encoding="utf-8")) if parsed_path.exists() else None
    mp = sum(r["status"] == "Passed" for r in parsed["results"]) if parsed else 0
    mf = sum(r["status"] == "Failed" for r in parsed["results"]) if parsed else 0
    metadata = {
        "executed_at_utc_plus_07": now,
        "python": sys.version.split()[0],
        "static": {"run": result.testsRun, "passed": result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped), "failed": len(result.failures)+len(result.errors), "skipped": len(result.skipped)},
        "mermaid": {"passed": mp, "failed": mf, "not_run": 0 if parsed else 8, "parser": parsed.get("version") if parsed else None},
        "sql_server_execution": "Not Run",
        "business_cases_TC_01_to_TC_30": "Not Run",
        "environment": {"sqlcmd": bool(shutil.which("sqlcmd")), "pyodbc": bool(importlib.util.find_spec("pyodbc")), "sqlalchemy": bool(importlib.util.find_spec("sqlalchemy")), "pytest": bool(importlib.util.find_spec("pytest"))},
        "output": stream.getvalue(),
    }
    result_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    static = metadata["static"]
    mermaid_status = f"{mp} Passed / {mf} Failed (Mermaid {parsed['version']})" if parsed else "Not Run — chưa có parser cục bộ"
    report.write_text(f"""# 12. Kết quả kiểm tra và checklist GD1

Chạy thực tế: **{now} (UTC+07, Asia/Saigon)**. Python {metadata['python']}. Báo cáo được sinh bởi `python tools/validate_gd1.py`; chi tiết stdout tại [validation_results.json](validation_results.json).

## Kết quả trung thực
| Hạng mục | Passed | Failed | Not Run / ghi chú |
|---|---:|---:|---|
| Static artifact tests (unittest, tương thích pytest) | {static['passed']} | {static['failed']} | {static['skipped']} skipped |
| Mermaid parser | {mp} | {mf} | {metadata['mermaid']['not_run']} Not Run |
| SQL Server compile/execute 01→06 và rerun seed | 0 | 0 | Not Run |
| Concurrency/rollback/RBAC nghiệp vụ TC-01..TC-30 | 0 | 0 | 30 Not Run — cần runtime GD2 + SQL Server |
| GUI/camera/PDF/packaging/performance | 0 | 0 | Not Run — ngoài triển khai GD1 |

Mermaid: {mermaid_status}. Parser chỉ xác nhận cú pháp, chưa xuất/rà soát ảnh render.

## Phạm vi kiểm tra đã chạy
Tồn tại/nội dung artifact; 9 module đủ trường; 15 use cases và 11 màn hình; DDL khớp manifest; FK tham chiếu đúng candidate key/thứ tự/type; dictionary và ERD phủ bảng; constraints slot/check-in/event; kiểu tiền/thời gian; secondary indexes; bootstrap không có DROP/TRUNCATE/DELETE; transaction mẫu opt-in có rollback; 30 TC phủ FR; relative links; stack/package; cú pháp Python. Xem tên từng test và lỗi nếu có trong JSON.
`python -m src.main` chỉ smoke scaffold, không mở GUI/kết nối DB. Không có test nào chứng minh isolation SQL Server hoặc cập nhật DB thật.

## Môi trường và giới hạn
Kiểm tra công cụ hiện tại: `{json.dumps(metadata['environment'], ensure_ascii=False)}`. Không có môi trường SQL Server truy cập được qua các công cụ đã kiểm tra để thực thi; việc kiểm Service Control Manager bị hạn chế nên không kết luận máy chắc chắn không cài instance SQL. Không cài toàn bộ stack ứng dụng trong GD1. SQL chưa được SQL Server compiler xác nhận. Static suite không phải SQL parser đầy đủ.

## Checklist GD1
- [x] Đã kiểm workspace trống và không ghi đè bộ GD1 cũ.
- [x] Tổng quan, phạm vi, giả định và SRS tiếng Việt.
- [x] 9 module có goal/actor/input/logic/output/rules/errors/dependencies/acceptance.
- [x] NFR đo được và kế hoạch kiểm chứng.
- [x] 3 vai trò, Permission Matrix, 15 use case specifications.
- [x] 18 Business Rules và hợp đồng transaction/concurrency/rollback.
- [x] 8 sơ đồ Mermaid (use case, ERD, architecture, 3 flows, 2 sequences).
- [x] 11 bảng SQL, dictionary đủ cột/type/null/default/PK/FK/UNIQUE/CHECK/index.
- [x] SQL tạo database/bảng/index/seed không xóa dữ liệu; SSMS/sqlcmd hướng dẫn.
- [x] Mẫu reserve/check-in opt-in và SQL catalog/invariant verification.
- [x] 11 màn hình có đủ 10 trường đặc tả và wireframes.
- [x] Layered Architecture + Qt Model/View và khung Python, không triển khai full GD2.
- [x] 30 test cases và roadmap các giai đoạn sau.
- [x] Ghi rõ Passed/Failed/Not Run; nguồn tài liệu kỹ thuật có liên kết.
- [ ] Chạy SQL Server và test nghiệp vụ thực — cổng kiểm chứng khi bắt đầu GD2.
- [ ] Visual render Mermaid, UI/PDF/camera và PyInstaller — công việc kiểm chứng tiếp theo.

## Các giả định/rủi ro còn mở
DB chỉ hash QR nên rotate làm QR/PDF cũ invalid; cần user acceptance. Khóa event bảo đảm mô hình đơn giản nhưng giới hạn throughput event nóng. Direct DB desktop chỉ phù hợp trusted LAN nếu chưa có ánh xạ SQL identity/EXECUTE-only procedures; không được coi UI/service role check là bảo mật trước client không tin cậy. Cross-table sums/state transitions phải được thực thi theo transaction contract GD2, không do CHECK tự bảo đảm. Manual refund và tiền thực cần đối soát ngoài transaction DB. Single-role, bearer multi-ticket, VND/full payment và cancellation policy cần duyệt baseline.

## Bắt đầu GD2
Theo [roadmap](11_roadmap.md): provision SQL Server/ODBC/TLS và DB test → chạy 01→04 hai lần → 06 verify → ORM/session và auth/RBAC → transaction reserve/confirm/issue/refund/check-in → concurrency tests → nối giao diện PySide6. Giữ lại kết quả thực tế thay vì chuyển các Not Run thành Passed bằng suy luận.

## Kết luận GD1
Bộ phân tích/thiết kế đã được tạo và kiểm tĩnh; nghiệm thu triển khai SQL Server/concurrency còn chờ môi trường. Không coi khung chương trình là sản phẩm GD2 hoàn chỉnh. Danh sách file tại [13_deliverables.md](13_deliverables.md).
""", encoding="utf-8")
    inventory()
    return 0 if result.wasSuccessful() and mf == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
