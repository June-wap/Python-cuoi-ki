"""Giữ một QApplication sống suốt pytest session trên Windows.

Module fixtures riêng lẻ có thể hủy wrapper giữa 2 nhóm GUI tests; Qt không hỗ trợ
tạo/hủy QApplication nhiều lần trong cùng process. Không thay assertions nghiệp vụ.
"""
import os
import pytest


@pytest.fixture(scope="session",autouse=True)
def qt_application_lifetime():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    app=QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app
    app.processEvents()
