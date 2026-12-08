from uuid import uuid4
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot
from src.utils.errors import AppError
from src.utils.logging_config import record


class Signals(QObject):
    done = Signal(object)
    failed = Signal(object)
    finished = Signal()


class Job(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn, self.signals = fn, Signals()

    @Slot()
    def run(self):
        try:
            self.signals.done.emit(self.fn())
        except AppError as error:
            self.signals.failed.emit(error)
        except Exception:
            correlation = str(uuid4())
            record("BackgroundTask", "Failure", correlation, code="UNEXPECTED")
            self.signals.failed.emit(AppError("UNEXPECTED", f"Có lỗi khi xử lý. Mã: {correlation}"))
        finally:
            self.fn = None
            self.signals.finished.emit()


class Dispatcher(QObject):
    def __init__(self):
        super().__init__()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.jobs = set()

    def submit(self, fn, done, failed, finished=None):
        job = Job(fn)
        self.jobs.add(job)
        job.signals.done.connect(done)
        job.signals.failed.connect(failed)
        def cleanup():
            self.jobs.discard(job)
            if finished: finished()
        job.signals.finished.connect(cleanup)
        self.pool.start(job)
