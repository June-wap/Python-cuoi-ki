"""Camera capture owns its device in a QThread; SQL stays on Dispatcher."""
from threading import Event
from pathlib import Path
import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage
from src.utils.errors import AppError


def decode_image(path):
    try:
        file=Path(path)
        if file.suffix.lower() not in {".png",".jpg",".jpeg"} or file.stat().st_size>20_000_000:
            raise AppError("QR_IMAGE","Chọn PNG/JPG dưới 20 MB")
        image=cv2.imdecode(np.frombuffer(file.read_bytes(),dtype=np.uint8),cv2.IMREAD_COLOR)
    except OSError:
        raise AppError("QR_IMAGE","Không đọc được file ảnh. Kiểm tra đường dẫn và quyền truy cập.") from None
    if image is None or image.shape[0]*image.shape[1]>25_000_000: raise AppError("QR_IMAGE","Ảnh không hợp lệ hoặc quá lớn")
    value,_,_=cv2.QRCodeDetector().detectAndDecode(image)
    if not value: raise AppError("QR_IMAGE","Không đọc được QR trong ảnh")
    return value


class CameraThread(QThread):
    frame=Signal(QImage)
    decoded=Signal(str)
    failure=Signal(str)

    def __init__(self,index,parent=None,capture_factory=None):
        super().__init__(parent); self.index=index; self.paused=Event(); self.capture_factory=capture_factory or cv2.VideoCapture

    def resume(self): self.paused.clear()
    def stop(self): self.requestInterruption()

    def run(self):
        device=None
        try:
            device=self.capture_factory(self.index)
            if not device.isOpened(): self.failure.emit("Không mở được camera. Kiểm tra thiết bị/quyền hoặc dùng nhập QR/ảnh."); return
            detector=cv2.QRCodeDetector()
            while not self.isInterruptionRequested():
                ok,frame=device.read()
                if not ok: self.failure.emit("Camera ngắt kết nối hoặc không trả hình ảnh."); break
                rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB); h,w,_=rgb.shape
                self.frame.emit(QImage(rgb.data,w,h,rgb.strides[0],QImage.Format.Format_RGB888).copy())
                if not self.paused.is_set():
                    value,_,_=detector.detectAndDecode(frame)
                    if value:
                        self.paused.set(); self.decoded.emit(value)
                self.msleep(60)
        except Exception:
            self.failure.emit("Không đọc được camera. Có thể sử dụng QR thủ công hoặc ảnh.")
        finally:
            if device is not None: device.release()
