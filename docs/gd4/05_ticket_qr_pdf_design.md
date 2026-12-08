# GD4 — Ticket, QR và PDF

Một Ticket mỗi detail/ordinal 1..Quantity. Unique(detail,ordinal), unique code/hash và FK ghép(detail,event,type,Quantity) + bound ordinal cưỡng chế số lượng phát hành. Registration phải Confirmed và free/full Paid. Atomic issue cùng confirmation; ensure_issued retry chỉ bổ sung slot thiếu, không tạo admission dư hoặc tự hồi sinh Cancelled ticket.

## QR contract GD5
Payload chính xác ETM1:<64 lowercase hex>, từ secrets.token_bytes(32); không UserId/email/phone/password/payment metadata. DB chỉ BINARY(32) SHA-256(raw bytes). TicketCode UUID hiển thị không thay verification token. parse_payload chỉ kiểm format, không là check-in/validation endpoint. GD5 phải hash raw bytes, lookup SQL current hash và kiểm event/scope/status/paid/window, rồi unique CheckIns transaction; chưa triển khai GD5.

Token mới chỉ cache RAM sau commit, không DB/log. Preview/export luôn authorize SQL, so hash hiện hành, Active + Confirmed + paid eligibility. Cùng token cho cùng PNG deterministic; qrcode error correction M, quiet zone 4. Mở lại sau restart/logout/cache miss hoặc process khác cần user xác nhận rotate: code/slot giữ nguyên, hash mới, audit QRRotated, QR/PDF cũ invalid. Không có decrypt token cũ từ hash. Metadata Used/Cancelled vẫn xem được nhưng không tạo QR.

## PDF/PNG export
ReportLab A5, font assets/fonts/DejaVuSans.ttf có license phân phối kèm LICENSE_DEJAVU.txt. Không tham chiếu font máy cụ thể. Unicode tiếng Việt đã render kiểm ảnh; text escape trước Paragraph, long fields shrink-fit giữ một trang. Event/name/time/venue/type/code/QR/validity warning, không participant PII mặc định. Export không INSERT Tickets, lỗi file không rollback issuance đã commit.
Paths phải đúng suffix, parent tồn tại, không ghi src/database/.git/.venv/assets; file existing cần xác nhận overwrite. Render bytes trước, temp cùng directory rồi atomic replace (overwrite) hoặc hardlink no-overwrite để tránh race ghi đè. Filesystem không hỗ trợ hardlink có thể cần chọn thư mục phù hợp; không âm thầm overwrite. PDF/PNG là bearer credential, người dùng bảo vệ file. Trạng thái SQL hiện hành là nguồn sự thật; file đã xuất không bảo đảm quyền vẫn còn trong tương lai.
