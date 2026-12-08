"""Disposable SQL multiprocess test harness, never packaged."""
import sys,json
from src.config.settings import Settings
from src.db.connection import ConnectionManager
from src.models.entities import User
from src.services.security import SessionStore
from src.services.auth import AccessControl
from src.services.registrations import RegistrationService
from src.services.checkins import CheckInService

def main():
    settings=Settings.load()
    if settings.app_env!="test" or not settings.database.startswith("ETM_Test_"): raise RuntimeError("Test only")
    user_id,event_id=map(int,sys.argv[1:]); manager=ConnectionManager(settings); store=SessionStore()
    try:
        with manager.uow() as db:
            user=db.get(User,user_id)
            if not user or not user.IsActive or user.Role not in {"ADMINISTRATOR","ORGANIZER"}: raise RuntimeError("Invalid test principal")
            token=store.create(user).token
        service=CheckInService(RegistrationService(manager.uow,AccessControl(store)))
        print("READY",flush=True)
        payload=sys.stdin.readline().strip()
        print(json.dumps(service.check_in(token,event_id,payload),default=str),flush=True)
    finally: manager.close()

if __name__=="__main__": main()
