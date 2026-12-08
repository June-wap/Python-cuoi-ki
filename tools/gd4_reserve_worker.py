"""Worker harness cho test multi-process; không phải API đăng nhập công khai."""
import sys,json
from uuid import uuid4
from src.config.settings import Settings
from src.db.connection import ConnectionManager
from src.models.entities import User
from src.services.security import SessionStore
from src.services.auth import AccessControl
from src.services.registrations import RegistrationService
from src.utils.errors import AppError


def main():
    settings=Settings.load()
    if settings.app_env!="test" or not settings.database.startswith("ETM_Test_"): raise RuntimeError("Test DB only")
    user_id,event_id,type_id=map(int,sys.argv[1:]); manager=ConnectionManager(settings); store=SessionStore()
    try:
        with manager.uow() as db:
            user=db.get(User,user_id)
            if not user or user.Role!="PARTICIPANT" or not user.IsActive: raise RuntimeError("Invalid disposable test principal")
            login=store.create(user)
        workflow=RegistrationService(manager.uow,AccessControl(store))
        print("READY",flush=True)
        if sys.stdin.readline().strip()!="GO": raise RuntimeError("Missing barrier release")
        try:
            workflow.create(login.token,event_id,[dict(ticket_type_id=type_id,quantity=1)],uuid4()); result="PASS"
        except AppError as error: result=error.code
        print(json.dumps(dict(result=result)),flush=True)
    finally: manager.close()


if __name__=="__main__": main()
