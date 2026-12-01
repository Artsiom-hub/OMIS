"""Контроллеры и сервисы, названия методов согласованы с базовой UML."""
from datetime import datetime
from uuid import uuid4
from .models import Parcel,ParcelEvent,Account
from .database import hash_password


class ValidationError(ValueError): pass


class TrackingNumberGenerator:
    def __init__(self,db): self.db=db
    def generate(self):
        import secrets
        for _ in range(50):
            number=f'BY-{secrets.randbelow(9000)+1000}-{secrets.randbelow(9000)+1000}'
            if not self.db.one('SELECT id FROM parcels WHERE tracking=?',(number,)):
                return number
        raise RuntimeError('Не удалось создать уникальный номер')


class ParcelRegistrationController:
    def __init__(self,contacts,points,parcels,events,generator,event_bus=None):
        self.contacts,self.points,self.parcels,self.events,self.generator=contacts,points,parcels,events,generator
        self.bus=event_bus
    def registerParcel(self,data,employeeId):
        for f in ['senderName','senderPhone','senderAddress','recipientName','recipientPhone','recipientAddress','characteristics']:
            if not str(data.get(f,'')).strip(): raise ValidationError(f'Заполните поле: {f}')
        try:
            origin=int(data['originPointId']); destination=int(data['destinationPointId'])
            weight=float(str(data['weight']).replace(',','.'))
        except (KeyError,ValueError,TypeError): raise ValidationError('Проверьте пункты и вес посылки')
        if weight<=0 or weight>500: raise ValidationError('Вес должен быть от 0 до 500 кг')
        if not self.points.validateRoute(origin,destination): raise ValidationError('Указан несуществующий логистический пункт')
        sender=self.contacts.findOrCreate(data['senderName'],data['senderPhone'],data['senderAddress'])
        recipient=self.contacts.findOrCreate(data['recipientName'],data['recipientPhone'],data['recipientAddress'])
        parcel=Parcel(str(uuid4()),self.generator.generate(),datetime.now().isoformat(timespec='seconds'),weight,
            data['characteristics'],sender,recipient,origin,destination,1)
        self.parcels.save(parcel)
        event=ParcelEvent(str(uuid4()),datetime.now().isoformat(timespec='seconds'),'Отправление зарегистрировано',parcel.parcelId,origin,1,employeeId)
        self.events.add(event)
        if self.bus:self.bus.publish(event)
        return parcel.trackingNumber


class ParcelTrackingController:
    def __init__(self,parcels,events): self.parcels,self.events=parcels,events
    def findParcel(self,trackingNumber): return self.parcels.findByTrackingNumber(trackingNumber.strip().upper())
    def getHistory(self,parcelId): return self.events.getHistory(parcelId)
    def track(self,trackingNumber,public=True):
        parcel=self.findParcel(trackingNumber)
        if not parcel:return None
        record={'parcel':parcel,'history':self.getHistory(parcel['id'])}
        if public:
            p=record['parcel']
            record['parcel']={k:p[k] for k in ('tracking','status','created_at','origin_name','destination_name')}
            record['history']=[{k:e[k] for k in ('status','occurred_at','point_name','comment')}
                               for e in record['history']]
        return record


TRANSITIONS={
 'Принята':{'На складе','В пути'},
 'На складе':{'В пути','Передана курьеру'},
 'В пути':{'На складе','Передана курьеру'},
 'Передана курьеру':{'Доставлена'},
 'Доставлена':set(),
}

class ParcelOperationsController:
    def __init__(self,parcels,events,points,accounts,event_bus=None):
        self.parcels,self.events,self.points,self.accounts=parcels,events,points,accounts
        self.bus=event_bus
    def recordMovement(self,parcelId,pointId,statusId,employeeId,comment=''):
        parcel=self.parcels.findById(parcelId)
        if not parcel:raise ValidationError('Посылка не найдена')
        point=self.points.find(pointId)
        if not point:raise ValidationError('Логистический пункт не найден')
        status=self.parcels.db.one('SELECT * FROM statuses WHERE id=?',(statusId,))
        if not status:raise ValidationError('Неизвестный статус')
        if status['name'] not in TRANSITIONS[parcel['status']]:
            raise ValidationError(f'Недопустимый переход: {parcel["status"]} → {status["name"]}')
        if status['name']=='Доставлена':
            if parcel['courier_id']!=employeeId and not (
                self.accounts.hasPermission(employeeId, 'deliveries.complete')
                and self.accounts.hasPermission(employeeId, 'parcels.assign')
            ):
                raise ValidationError('Завершить доставку может назначенный курьер или уполномоченный сотрудник')
        elif status['name']=='Передана курьеру':
            if not parcel['courier_id']:raise ValidationError('Сначала назначьте курьера')
        if status['name']!='Доставлена' and not (self.accounts.hasPermission(employeeId,'parcels.move')):
            raise ValidationError('Недостаточно прав для изменения перемещения')
        self.parcels.updateStatus(parcelId,statusId)
        event=ParcelEvent(str(uuid4()),datetime.now().isoformat(timespec='seconds'),str(comment).strip() or status['name'],parcelId,pointId,statusId,employeeId)
        self.events.add(event)
        if self.bus:self.bus.publish(event)
        return event
    def assignCourier(self,parcelId,employeeId,courierId,pointId):
        if not self.accounts.hasPermission(employeeId,'parcels.assign'):
            raise ValidationError('Недостаточно прав для назначения курьера')
        courier=self.accounts.findEmployee(courierId)
        if not courier or courier['role']!='Курьер':raise ValidationError('Выберите действующего курьера')
        parcel=self.parcels.findById(parcelId)
        if not parcel:raise ValidationError('Посылка не найдена')
        if parcel['status'] not in ('На складе','В пути'):
            raise ValidationError('Назначение возможно после обработки посылки')
        self.parcels.assignCourier(parcelId,courierId)
        self.recordMovement(parcelId,pointId,4,employeeId,'Передана назначенному курьеру')
    def confirmDelivery(self,parcelId,employeeId,pointId,comment='Вручена получателю'):
        if not self.accounts.hasPermission(employeeId,'deliveries.complete'):
            raise ValidationError('Недостаточно прав для подтверждения доставки')
        return self.recordMovement(parcelId,pointId,5,employeeId,comment)


class AccessController:
    def __init__(self,accounts): self.accounts=accounts
    def createAccount(self,login,password,name,roleId):
        if len(password)<6:raise ValidationError('Пароль должен содержать минимум 6 символов')
        if not login or '@' not in login or not name:raise ValidationError('Укажите имя и корректный логин')
        if not self.accounts.db.one('SELECT id FROM roles WHERE id=?',(roleId,)):
            raise ValidationError('Неизвестная роль')
        if self.accounts.byLogin(login):raise ValidationError('Такой логин уже существует')
        self.accounts.save(Account(0,login,hash_password(password),True,name,roleId))
        return self.accounts.byLogin(login)
    def assignRole(self,employeeId,roleId):self.accounts.assignRole(employeeId,roleId)
    def updatePermissions(self,roleId,permissions):
        ids=[]
        for code in permissions:
            row=self.accounts.db.one('SELECT id FROM permissions WHERE code=?',(code,))
            if not row:raise ValidationError(f'Неизвестное разрешение {code}')
            ids.append(row['id'])
        self.accounts.savePermissions(roleId,ids)
