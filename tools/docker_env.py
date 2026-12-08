"""Sinh .env local chỉ khi chưa tồn tại. Không in secret, không thay volume/credential cũ."""
from pathlib import Path
from secrets import token_urlsafe

root = Path(__file__).resolve().parents[1]
template = (root / ".env.example").read_text(encoding="utf-8")
# Secret ngẫu nhiên không chứa $, dấu nháy hay ký tự cần dotenv interpolation.
secret = "Etm1!" + token_urlsafe(36)
content = template.replace("<strong-development-password>", secret)
with (root / ".env").open("x", encoding="utf-8") as target:
    target.write(content)
print("Đã tạo .env local với secret ngẫu nhiên; file bị .gitignore, không hiển thị password.")
