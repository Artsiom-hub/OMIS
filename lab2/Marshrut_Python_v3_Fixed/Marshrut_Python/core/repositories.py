"""Репозитории базовой диаграммы классов."""
from uuid import uuid4
from .database import STATUSES


class ContactRepository:
    def __init__(self, db): self.db=db
    def findOrCreate(self,fullName,phone,address):
        record=self.db.one('SELECT * FROM contacts WHERE name=? AND phone=? AND address=?',(fullName,phone,address))
        if record: return record['id']
        return self.db.execute('INSERT INTO contacts(name,phone,address) VALUES(?,?,?)',(fullName,phone,address))


class PointRepository:
    def __init__(self,db): self.db=db
    def find(self,pointId): return self.db.one('SELECT * FROM points WHERE id=?',(pointId,))
    def validateRoute(self,originPointId,destinationPointId):
        return bool(self.find(originPointId) and self.find(destinationPointId))
    def list(self): return self.db.query('SELECT * FROM points ORDER BY id')
    def create(self,name,kind,address):
        return self.db.execute('INSERT INTO points(name,kind,address) VALUES(?,?,?)',(name,kind,address))


PARCEL_SELECT='''SELECT p.*,s.name AS status,s.code AS status_code,
sc.name AS sender_name,sc.phone AS sender_phone,sc.address AS sender_address,
rc.name AS recipient_name,rc.phone AS recipient_phone,rc.address AS recipient_address,
op.name AS origin_name,dp.name AS destination_name,
a.name AS courier_name,
(SELECT MAX(ev.occurred_at) FROM events ev WHERE ev.parcel_id=p.id) AS last_event_at FROM parcels p
JOIN statuses s ON s.id=p.status_id
JOIN contacts sc ON sc.id=p.sender_id JOIN contacts rc ON rc.id=p.recipient_id
JOIN points op ON op.id=p.origin_id JOIN points dp ON dp.id=p.destination_id
LEFT JOIN accounts a ON a.id=p.courier_id'''


class ParcelRepository:
    def __init__(self,db): self.db=db
    def save(self,parcel):
        self.db.execute('INSERT INTO parcels VALUES(?,?,?,?,?,?,?,?,?,?,?)',(
            parcel.parcelId,parcel.trackingNumber,parcel.createdAt,parcel.weight,parcel.characteristics,
            parcel.senderId,parcel.recipientId,parcel.originPointId,parcel.destinationPointId,parcel.statusId,parcel.courierId))
        return parcel
    def findByTrackingNumber(self,trackingNumber):
        return self.db.one(PARCEL_SELECT+' WHERE p.tracking=?',(trackingNumber,))
    def findById(self,parcelId): return self.db.one(PARCEL_SELECT+' WHERE p.id=?',(parcelId,))
    def findAll(self,parcelIds=None):
        result=self.list()
        return [p for p in result if p['id'] in set(parcelIds)] if parcelIds is not None else result
    def findByPeriod(self,periodFrom='',periodTo=''):
        return [p for p in self.list() if (not periodFrom or p['created_at'][:10]>=periodFrom) and (not periodTo or p['created_at'][:10]<=periodTo)]
    def list(self,search='',status='',courierId=None):
        sql=PARCEL_SELECT+' WHERE 1=1'; params=[]
        if search:
            sql+=' AND (p.tracking LIKE ? OR rc.name LIKE ?)';params+=['%'+search+'%','%'+search+'%']
        if status and status!='Все': sql+=' AND s.name=?';params.append(status)
        if courierId is not None: sql+=' AND p.courier_id=?';params.append(courierId)
        return self.db.query(sql+' ORDER BY p.created_at DESC,p.tracking',params)
    def updateStatus(self,parcelId,statusId):
        self.db.execute('UPDATE parcels SET status_id=? WHERE id=?',(statusId,parcelId))
    def assignCourier(self,parcelId,employeeId):
        self.db.execute('UPDATE parcels SET courier_id=? WHERE id=?',(employeeId,parcelId))


class EventRepository:
    def __init__(self,db): self.db=db
    def add(self,event):
        self.db.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(
            event.eventId,event.parcelId,event.occurredAt,event.comment,event.pointId,event.statusId,event.employeeId))
        return event
    def getHistory(self,parcelId):
        return self.db.query('''SELECT e.*,s.name AS status,pt.name AS point_name,COALESCE(a.name,'Система') AS employee_name
          FROM events e JOIN statuses s ON s.id=e.status_id JOIN points pt ON pt.id=e.point_id
          LEFT JOIN accounts a ON a.id=e.employee_id WHERE e.parcel_id=? ORDER BY e.occurred_at DESC, e.rowid DESC''',(parcelId,))


class AccountRepository:
    def __init__(self,db): self.db=db
    def findEmployee(self,employeeId):
        return self.db.one('''SELECT a.id,a.name,a.login,a.role_id,a.active,r.name AS role FROM accounts a
                                JOIN roles r ON r.id=a.role_id WHERE a.id=?''',(employeeId,))
    def byLogin(self,login):
        return self.db.one('''SELECT a.*,r.name AS role FROM accounts a JOIN roles r ON r.id=a.role_id WHERE a.login=?''',(login,))
    def save(self,account):
        self.db.execute('INSERT INTO accounts(name,login,password_hash,role_id,active) VALUES(?,?,?,?,?)',(
            account.fullName,account.login,account.passwordHash,account.roleId,int(account.isActive)))
    def assignRole(self,employeeId,roleId):
        self.db.execute('UPDATE accounts SET role_id=? WHERE id=?',(roleId,employeeId))
    def savePermissions(self,roleId,permissions):
        self.db.execute('DELETE FROM role_permissions WHERE role_id=?',(roleId,))
        for pid in permissions:
            self.db.execute('INSERT INTO role_permissions VALUES(?,?)',(roleId,pid))
    def list(self):
        return self.db.query('''SELECT a.id,a.name,a.login,a.active,r.name AS role,r.id AS role_id
               FROM accounts a JOIN roles r ON r.id=a.role_id ORDER BY a.id''')
    def roles(self): return self.db.query('SELECT * FROM roles ORDER BY id')
    def permissions(self): return self.db.query('SELECT * FROM permissions ORDER BY id')
    def rolePermissions(self,roleId):
        return [r['code'] for r in self.db.query('''SELECT p.code FROM permissions p
            JOIN role_permissions rp ON rp.permission_id=p.id WHERE rp.role_id=?''',(roleId,))]
    def hasPermission(self,employeeId,permission):
        result=self.db.one('''SELECT 1 AS yes FROM accounts a
          JOIN role_permissions rp ON rp.role_id=a.role_id
          JOIN permissions p ON p.id=rp.permission_id
          WHERE a.id=? AND a.active=1 AND p.code=?''',(employeeId,permission))
        return bool(result)
