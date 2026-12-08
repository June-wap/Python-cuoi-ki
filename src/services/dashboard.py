from src.repositories.foundation import DashboardRepository


class DashboardService:
    def __init__(self, uow_factory, access):
        self.uow_factory, self.access = uow_factory, access

    def load(self, token):
        with self.uow_factory() as db:
            user = self.access.current(db, token)
            result = DashboardRepository(db).metrics(user)
        from src.services.registrations import RegistrationService
        from src.services.reports import ReportingService
        result["analytics"] = ReportingService(RegistrationService(self.uow_factory,self.access)).load(token)["metrics"]
        return result
