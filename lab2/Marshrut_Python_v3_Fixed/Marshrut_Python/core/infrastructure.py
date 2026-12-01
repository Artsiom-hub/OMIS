"""Точка входа, DI-контейнер и событийная инфраструктура расширений UML."""
from abc import ABC,abstractmethod
from pathlib import Path
from .database import Database
from .repositories import ContactRepository,PointRepository,ParcelRepository,EventRepository,AccountRepository
from .controllers import TrackingNumberGenerator,ParcelRegistrationController,ParcelTrackingController,ParcelOperationsController,AccessController


class Command(ABC):
    """Интерфейс зарегистрированного расширением действия."""
    @abstractmethod
    def execute(self,**arguments): pass


class EventHandler(ABC):
    @abstractmethod
    def handle(self,event): pass


class EventBus:
    def __init__(self):self.subscribers=[]
    def subscribe(self,handler):self.subscribers.append(handler)
    def publish(self,event):
        for subscriber in self.subscribers:
            try:subscriber.handle(event)
            except Exception as exc:print('Extension handler error:',exc)


class ExtensionModule(ABC):
    @abstractmethod
    def initialize(self,registry,eventBus): pass


class ExtensionRegistry:
    def __init__(self):self.commands={}
    def registerCommand(self,name,handler):self.commands[name]=handler
    def executeCommand(self,name,arguments):return self.commands[name](**arguments)


class DependencyContainer:
    """<<injector>>. Единственное место создания и связывания зависимостей."""
    def __init__(self,database_path):self.database_path=database_path
    def assembleApplication(self):
        self.db=Database(self.database_path)
        self.bus=EventBus()
        self.registry=ExtensionRegistry()
        self.contacts=ContactRepository(self.db)
        self.points=PointRepository(self.db)
        self.parcels=ParcelRepository(self.db)
        self.events=EventRepository(self.db)
        self.accounts=AccountRepository(self.db)
        self.generator=TrackingNumberGenerator(self.db)
        self.registration=ParcelRegistrationController(self.contacts,self.points,self.parcels,self.events,self.generator,self.bus)
        self.tracking=ParcelTrackingController(self.parcels,self.events)
        self.operations=ParcelOperationsController(self.parcels,self.events,self.points,self.accounts,self.bus)
        self.access=AccessController(self.accounts)
        return self
    def loadModules(self):
        from extensions.notifications import NotificationModule
        from extensions.routes import RoutePlanningModule
        from extensions.analytics import AnalyticsModule
        self.modules=[NotificationModule(self.db),RoutePlanningModule(self.parcels,self.points),AnalyticsModule(self.parcels,self.events)]
        for module in self.modules:module.initialize(self.registry,self.bus)
        return self.modules


class Application:
    """<<main>>. Bootstrap приложения; HTTP слой расположен в app.py."""
    @staticmethod
    def main(database_path=None):
        dbpath=database_path or Path(__file__).resolve().parent.parent/'data'/'marshrut.sqlite3'
        container=DependencyContainer(dbpath).assembleApplication()
        container.loadModules()
        return container
