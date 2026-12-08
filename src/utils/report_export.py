"""Portable Python report writers: OOXML typed cells and paginated Unicode PDF.

No executable spreadsheet formulas are emitted, including for untrusted text.
"""
from io import BytesIO
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
from src.config.settings import ROOT
from src.utils.ticket_export import _font_lock


def sections(report):
    labels=dict(registrations="Đăng ký",confirmed="Đăng ký xác nhận",issued="Vé phát hành",eligible="Vé hợp lệ",checked_in="Đã check-in",gross="Thu xác nhận VND",refunded="Hoàn VND",net="Thuần VND",events="Sự kiện",upcoming="Sắp tới",remaining="Còn chỗ",attendance="Tỷ lệ tham dự %")
    return [
        ("Tổng quan", ["Chỉ số", "Giá trị"], [[labels[k],v] for k,v in report["metrics"].items()]),
        ("Sự kiện", ["Sự kiện","Bắt đầu UTC","Sức chứa","Đăng ký","Vé phát hành","Hợp lệ","Check-in","Tỷ lệ %","Thu VND","Hoàn VND","Thuần VND"],
         [[e[k] for k in ["event","date","capacity","registrations","issued","eligible","checked_in","attendance","gross","refunded","net"]] for e in report["events"]]),
        ("Loại vé", ["Sự kiện","Loại vé","Phát hành","Miễn phí","Hủy","Check-in","Còn lại","Thuần VND"],
         [[e[k] for k in ["event","ticket_type","issued","free","cancelled","checked_in","remaining","revenue"]] for e in report["types"]]),
        ("Check-in", ["Sự kiện","Thời điểm UTC"], [[e["event"],e["checked_at"]] for e in report["timeline"]]),
        ("Tham dự", ["Sự kiện","Mã vé","Loại vé","Người tham dự","Trạng thái","Check-in UTC"],
         [[e[k] for k in ["event","ticket_code","ticket_type","attendee","status","checked_at"]] for e in report.get("admissions",[])]),
    ]


def column(index):
    value=""
    while index:
        index,remain=divmod(index-1,26); value=chr(65+remain)+value
    return value


def xlsx_bytes(tables):
    """Small ECMA-376 workbook; strings are inlineStr, never f nodes."""
    stream=BytesIO(); ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    with ZipFile(stream,"w",ZIP_DEFLATED) as archive:
        content=['<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>','<Default Extension="xml" ContentType="application/xml"/>','<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>','<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
        sheets=[]; rels=[]
        for index,(name,headers,rows) in enumerate(tables,1):
            content.append(f'<Override PartName="/xl/worksheets/sheet{index}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
            sheets.append(f'<sheet name="{xml_escape(name)}" sheetId="{index}" r:id="rId{index}"/>')
            rels.append(f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>')
            data=[]
            for rownum,row in enumerate([headers]+rows,1):
                cells=[]
                for col,value in enumerate(row,1):
                    ref=f'{column(col)}{rownum}'; style=1 if rownum==1 else 0
                    if isinstance(value,datetime):
                        if value.tzinfo: value=value.astimezone(timezone.utc).replace(tzinfo=None)
                        value=(value-datetime(1899,12,30)).total_seconds()/86400; style=2
                    elif isinstance(value,Decimal): style=3
                    if value is None: cells.append(f'<c r="{ref}"/>')
                    elif isinstance(value,(int,float,Decimal)) and not isinstance(value,bool): cells.append(f'<c r="{ref}" s="{style}"><v>{value}</v></c>')
                    else:
                        clean=''.join(ch for ch in str(value) if ch in '\t\n\r' or ord(ch)>=32)[:32767]
                        cells.append(f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(clean)}</t></is></c>')
                height=min(409,max(28 if rownum==1 else 18,14*max((len(str(v))+23)//24 for v in row)))
                data.append(f'<row r="{rownum}" ht="{height}" customHeight="1">'+''.join(cells)+'</row>')
            last=f'{column(len(headers))}{len(rows)+1}'
            archive.writestr(f'xl/worksheets/sheet{index}.xml',f'<worksheet xmlns="{ns}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="{len(headers)}" width="24" customWidth="1"/></cols><sheetData>'+''.join(data)+f'</sheetData><autoFilter ref="A1:{last}"/></worksheet>')
        archive.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'+''.join(content)+'</Types>')
        archive.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(sheets)+'</sheets></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(rels)+'<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        formats=''.join(f'<xf numFmtId="{num}" fontId="{font}" fillId="{fill}" borderId="0" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>' for num,font,fill in [(0,0,0),(0,1,2),(164,0,0),(165,0,0)])
        archive.writestr('xl/styles.xml',f'''<styleSheet xmlns="{ns}">
          <numFmts count="2"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm"/><numFmt numFmtId="165" formatCode="#,##0.00 &quot;VND&quot;"/></numFmts>
          <fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts>
          <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF172033"/><bgColor indexed="64"/></patternFill></fill></fills>
          <borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
          <cellXfs count="4">{formats}</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''')
    return stream.getvalue()


def pdf_bytes(tables, subtitle=""):
    with _font_lock:
        if "ETMDejaVu" not in pdfmetrics.getRegisteredFontNames(): pdfmetrics.registerFont(TTFont("ETMDejaVu",str(ROOT/"assets/fonts/DejaVuSans.ttf")))
    stream=BytesIO(); doc=SimpleDocTemplate(stream,pagesize=landscape(A4),leftMargin=24,rightMargin=24,topMargin=30,bottomMargin=30)
    style=ParagraphStyle("cell",fontName="ETMDejaVu",fontSize=7,leading=10,wordWrap="CJK")
    heading=ParagraphStyle("heading",parent=style,fontSize=14,leading=20,spaceAfter=10,keepWithNext=True)
    story=[Paragraph("BÁO CÁO SỰ KIỆN VÀ THAM DỰ",heading),Paragraph(escape(subtitle),style),Spacer(1,12)]
    for name,headers,rows in tables:
        story.append(Paragraph(escape(name),heading))
        data=[[Paragraph(escape(v.strftime("%Y-%m-%d %H:%M:%S UTC") if isinstance(v,datetime) else str(v if v is not None else "—")),style) for v in row] for row in [headers]+rows]
        table=LongTable(data,colWidths=[doc.width/len(headers)]*len(headers),repeatRows=1,hAlign="LEFT")
        table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e2e8f0')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),0.3,colors.lightgrey),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.extend([table,Spacer(1,16)])
    def footer(canvas,document):
        canvas.setFont("ETMDejaVu",8); canvas.drawRightString(landscape(A4)[0]-24,16,f"Trang {document.page}")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()


def render_report(report,format):
    tables=sections(report)
    if format=="xlsx":
        tables[0][2].extend([["generated_at UTC",report["generated_at"]],["start UTC",report["start"]],["end UTC exclusive",report["end"]],["scope",report["scope"]]])
        return xlsx_bytes(tables)
    return pdf_bytes(tables,f"Tạo lúc {report['generated_at']} | UTC [{report['start'] or 'tất cả'}, {report['end'] or 'tất cả'}) | Scope {report['scope']}")
