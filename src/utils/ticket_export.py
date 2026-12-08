from io import BytesIO
from html import escape
from pathlib import Path
import os,tempfile
from threading import RLock
from zoneinfo import ZoneInfo
import qrcode
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,KeepInFrame
from reportlab.lib import colors
from src.config.settings import ROOT
from src.utils.errors import AppError

_font_lock=RLock()


def qr_png(payload):
    qr=qrcode.QRCode(version=None,error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=8,border=4)
    qr.add_data(payload); qr.make(fit=True)
    output=BytesIO(); qr.make_image(fill_color="black",back_color="white").save(output,format="PNG")
    return output.getvalue()


def ticket_pdf(metadata,payload):
    with _font_lock:
        if "ETMDejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ETMDejaVu",str(ROOT/"assets/fonts/DejaVuSans.ttf")))
    output=BytesIO()
    document=SimpleDocTemplate(output,pagesize=(148*mm,210*mm),leftMargin=14*mm,rightMargin=14*mm,topMargin=12*mm,bottomMargin=12*mm,
        title="Vé tham dự - "+metadata["code"],author="Event Ticket Management")
    body=ParagraphStyle("body",fontName="ETMDejaVu",fontSize=10,leading=15,textColor=colors.HexColor("#172033"))
    heading=ParagraphStyle("heading",parent=body,fontSize=16,leading=21,alignment=TA_CENTER)
    small=ParagraphStyle("small",parent=body,fontSize=8,leading=12,alignment=TA_CENTER)
    zone=ZoneInfo("Asia/Ho_Chi_Minh")
    start=metadata["starts_at"].astimezone(zone).strftime("%d/%m/%Y %H:%M")
    end=metadata["ends_at"].astimezone(zone).strftime("%d/%m/%Y %H:%M")
    story=[Paragraph("EVENT TICKET MANAGEMENT",small),Spacer(1,5*mm),Paragraph("VÉ THAM DỰ",heading),Spacer(1,4*mm),Paragraph(escape(metadata["event"]),heading),Spacer(1,6*mm)]
    for label,value in [("Thời gian",f"{start} - {end} (UTC+07)"),("Địa điểm",metadata["venue"]),("Loại vé",metadata["ticket_type"]),("Mã vé",metadata["code"])]:
        story.append(Paragraph(escape(label+": "+str(value)),body)); story.append(Spacer(1,2*mm))
    story += [Spacer(1,3*mm),Image(BytesIO(qr_png(payload)),width=57*mm,height=57*mm),Spacer(1,3*mm),
        Paragraph("Vé chỉ có giá trị khi trạng thái hợp lệ và trong thời gian của sự kiện. Mỗi vé dành cho một lượt tham dự.",small),Spacer(1,2*mm),
        Paragraph("Giữ kín QR. QR cũ hết hiệu lực khi người có quyền tạo lại QR. Không chia sẻ vé công khai.",small)]
    document.build([KeepInFrame(document.width-12,document.height-12,story,mode="shrink")])
    return output.getvalue()


def write_export(path,data,suffix,overwrite=False):
    target=Path(path).expanduser().resolve()
    protected=[ROOT/part for part in ["src","database",".git",".venv","assets"]]
    if target.suffix.lower()!=suffix or not target.parent.is_dir() or any(target.is_relative_to(p.resolve()) for p in protected):
        raise AppError("EXPORT_PATH","Chọn đường dẫn xuất hợp lệ ngoài thư mục mã nguồn/cấu hình")
    if target.exists() and not overwrite: raise AppError("FILE_EXISTS","File đã tồn tại. Chọn tên mới hoặc xác nhận ghi đè.")
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix=".etm-",suffix=".tmp",delete=False) as file:
            temporary=Path(file.name); file.write(data); file.flush(); os.fsync(file.fileno())
        if overwrite: os.replace(temporary,target); temporary=None
        else: os.link(temporary,target)
        return str(target)
    except FileExistsError:
        raise AppError("FILE_EXISTS","File đích vừa được tạo bởi thao tác khác. Chọn tên mới.") from None
    except OSError:
        raise AppError("EXPORT_FAILED","Không ghi được file. Kiểm tra quyền, dung lượng và thư mục hỗ trợ xuất an toàn.") from None
    finally:
        if temporary is not None: temporary.unlink(missing_ok=True)
