"""Направление развития 1: уведомления. Реальная SMS-интеграция не подключена."""
from abc import ABC,abstractmethod
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4
from core.infrastructure import ExtensionModule,EventHandler


@dataclass
class DeliveryResult:
    success:bool
    message:str


@dataclass
class Notification:
    notificationId:str
    createdAt:str
    sentAt:str|None
    result:str


class NotificationChannel(ABC):
    @abstractmethod
    def send(self,address,text):pass


class SMSChannel(NotificationChannel):
    """Адаптер-заглушка: без отправки сообщений и списания средств."""
    def send(self,address,text):return DeliveryResult(True,'Демонстрационная отправка (не реальная SMS)')


class NotificationService(EventHandler):
    def __init__(self,db,channel):self.db,self.channel=db,channel
    def createNotification(self,event):
        parcel=self.db.one('SELECT recipient_id FROM parcels WHERE id=?',(event.parcelId,))
        if not parcel:return None
        contact=self.db.one('SELECT phone FROM contacts WHERE id=?',(parcel['recipient_id'],))
        result=self.channel.send(contact['phone'],f'Статус посылки изменён, событие {event.eventId}')
        notification=Notification(str(uuid4()),datetime.now().isoformat(timespec='seconds'),datetime.now().isoformat(timespec='seconds'),result.message)
        self.db.execute('INSERT INTO notifications VALUES(?,?,?,?,?)',(notification.notificationId,event.eventId,contact['phone'],notification.createdAt,notification.result))
        return notification
    def notify(self,contact,event):
        return self.channel.send(contact.phone if hasattr(contact,'phone') else contact['phone'],f'Изменение статуса посылки: {event.eventId}')
    def handle(self,event):self.createNotification(event)


class NotificationModule(ExtensionModule):
    def __init__(self,db):self.db=db
    def createSmsChannel(self):return SMSChannel()
    def initialize(self,registry,eventBus):
        self.service=NotificationService(self.db,self.createSmsChannel())
        eventBus.subscribe(self.service)
        registry.registerCommand('notifications.list',lambda:self.db.query('SELECT * FROM notifications ORDER BY created_at DESC'))
