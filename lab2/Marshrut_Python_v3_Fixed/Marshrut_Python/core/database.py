"""SQLite: локальная демонстрационная БД, создаётся при первом запуске."""
import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from threading import RLock

LOCK = RLock()
STATUSES = ['Принята', 'На складе', 'В пути', 'Передана курьеру', 'Доставлена']
ROLES = ['Оператор', 'Курьер', 'Администратор', 'Сотрудник склада']
PERMISSIONS = [
    ('parcels.read','Просмотр отправлений'), ('parcels.create','Регистрация отправлений'),
    ('parcels.move','Регистрация перемещений'), ('parcels.assign','Назначение курьера'),
    ('deliveries.read','Просмотр назначенных доставок'), ('deliveries.complete','Подтверждение доставки'),
    ('employees.manage','Управление сотрудниками'), ('points.manage','Управление пунктами'),
    ('roles.manage','Управление ролями'),
]
DEFAULT_PERMISSIONS = {
    'Оператор': ['parcels.read', 'parcels.create', 'parcels.move', 'parcels.assign'],
    'Курьер': ['deliveries.read','deliveries.complete'],
    'Администратор': [x[0] for x in PERMISSIONS],
    'Сотрудник склада': ['parcels.read','parcels.move','parcels.assign'],
}


def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 180000)
    return f'{salt}${digest.hex()}'


def verify_password(password, stored):
    import hmac
    try:
        salt, digest = stored.split('$',1)
        return hmac.compare_digest(hash_password(password,salt),stored)
    except (ValueError, AttributeError):
        return False


class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute('PRAGMA foreign_keys = ON')
        self.initialize()

    def query(self, sql, params=()):
        with LOCK:
            return [dict(r) for r in self.connection.execute(sql, params).fetchall()]

    def one(self, sql, params=()):
        data = self.query(sql, params)
        return data[0] if data else None

    def execute(self, sql, params=()):
        with LOCK:
            return self.connection.execute(sql, params).lastrowid

    def initialize(self):
        self.connection.executescript('''
            CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY, name TEXT NOT NULL,phone TEXT NOT NULL,address TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS points(id INTEGER PRIMARY KEY,name TEXT NOT NULL,kind TEXT NOT NULL,address TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS statuses(id INTEGER PRIMARY KEY,code TEXT UNIQUE NOT NULL,name TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS roles(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
            CREATE TABLE IF NOT EXISTS permissions(id INTEGER PRIMARY KEY,code TEXT UNIQUE NOT NULL,description TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS role_permissions(role_id INTEGER NOT NULL,permission_id INTEGER NOT NULL,PRIMARY KEY(role_id,permission_id),FOREIGN KEY(role_id) REFERENCES roles(id),FOREIGN KEY(permission_id) REFERENCES permissions(id));
            CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY,name TEXT NOT NULL,login TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role_id INTEGER NOT NULL,active INTEGER NOT NULL DEFAULT 1,FOREIGN KEY(role_id) REFERENCES roles(id));
            CREATE TABLE IF NOT EXISTS parcels(id TEXT PRIMARY KEY,tracking TEXT UNIQUE NOT NULL,created_at TEXT NOT NULL,weight REAL NOT NULL,characteristics TEXT NOT NULL,sender_id INTEGER NOT NULL,recipient_id INTEGER NOT NULL,origin_id INTEGER NOT NULL,destination_id INTEGER NOT NULL,status_id INTEGER NOT NULL,courier_id INTEGER,FOREIGN KEY(sender_id) REFERENCES contacts(id),FOREIGN KEY(recipient_id) REFERENCES contacts(id),FOREIGN KEY(origin_id) REFERENCES points(id),FOREIGN KEY(destination_id) REFERENCES points(id),FOREIGN KEY(status_id) REFERENCES statuses(id),FOREIGN KEY(courier_id) REFERENCES accounts(id));
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,parcel_id TEXT NOT NULL,occurred_at TEXT NOT NULL,comment TEXT NOT NULL,point_id INTEGER NOT NULL,status_id INTEGER NOT NULL,employee_id INTEGER,FOREIGN KEY(parcel_id) REFERENCES parcels(id),FOREIGN KEY(point_id) REFERENCES points(id),FOREIGN KEY(status_id) REFERENCES statuses(id),FOREIGN KEY(employee_id) REFERENCES accounts(id));
            CREATE TABLE IF NOT EXISTS notifications(id TEXT PRIMARY KEY,event_id TEXT,recipient TEXT,created_at TEXT,result TEXT);
        ''')
        if not self.one('SELECT id FROM roles LIMIT 1'):
            self.seed()
        self.migrate()
        self.migrate_operator_permissions_v4()

    def migrate(self):
        """Однократное расширение демонстрационного доступа оператора.

        Не удаляет посылки и события из ранее созданной базы SQLite.
        После миграции настройки прав можно изменять через интерфейс администратора.
        """
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        if version < 3:
            operator = self.one('SELECT id FROM roles WHERE name=?', ('Оператор',))
            if operator:
                for permission in DEFAULT_PERMISSIONS['Оператор']:
                    row = self.one('SELECT id FROM permissions WHERE code=?', (permission,))
                    if row:
                        self.execute('INSERT OR IGNORE INTO role_permissions(role_id,permission_id) VALUES(?,?)',
                                     (operator['id'], row['id']))
            self.connection.execute('PRAGMA user_version=3')

    def migrate_operator_permissions_v4(self):
        """v4: убрать оператору доступ в доставки; не изменять посылки."""
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        if version < 4:
            operator = self.one('SELECT id FROM roles WHERE name=?', ('Оператор',))
            if operator:
                self.execute("""DELETE FROM role_permissions
                    WHERE role_id=? AND permission_id IN (
                        SELECT id FROM permissions
                        WHERE code IN ('deliveries.read', 'deliveries.complete'))""",
                    (operator['id'],))
                for code in ('parcels.move', 'parcels.assign'):
                    permission = self.one('SELECT id FROM permissions WHERE code=?', (code,))
                    if permission:
                        self.execute('INSERT OR IGNORE INTO role_permissions(role_id,permission_id) VALUES(?,?)',
                                     (operator['id'], permission['id']))
            self.connection.execute('PRAGMA user_version=4')

    def seed(self):
        for status in STATUSES:
            self.execute('INSERT INTO statuses(code,name) VALUES(?,?)',(status.lower().replace(' ','_'),status))
        for role in ROLES:
            self.execute('INSERT INTO roles(name) VALUES(?)',(role,))
        for code, description in PERMISSIONS:
            self.execute('INSERT INTO permissions(code,description) VALUES(?,?)',(code,description))
        for role, permitted in DEFAULT_PERMISSIONS.items():
            rid=self.one('SELECT id FROM roles WHERE name=?',(role,))['id']
            for code in permitted:
                pid=self.one('SELECT id FROM permissions WHERE code=?',(code,))['id']
                self.execute('INSERT INTO role_permissions VALUES(?,?)',(rid,pid))
        for name,login,role in [
            ('Анна Ковалёва','operator@logistica.by','Оператор'),
            ('Павел Морозов','courier@logistica.by','Курьер'),
            ('Ирина Козлова','warehouse@logistica.by','Сотрудник склада'),
            ('Иван Захаренков','admin@logistica.by','Администратор')]:
            rid=self.one('SELECT id FROM roles WHERE name=?',(role,))['id']
            self.execute('INSERT INTO accounts(name,login,password_hash,role_id) VALUES(?,?,?,?)',(name,login,hash_password('demo123'),rid))
        for name,kind,address in [
            ('Минск · Центральное отделение','Отделение','ул. Ленина, 14'),
            ('Минск · Склад Север','Склад','ул. Тимирязева, 8'),
            ('Брест · Центральное отделение','Отделение','ул. Советская, 18'),
            ('Гродно · Центральное отделение','Отделение','ул. Ожешко, 7'),
            ('Витебск · Центральное отделение','Отделение','ул. Ленина, 45'),
            ('Гомель · Центральное отделение','Отделение','пр. Победы, 12')]:
            self.execute('INSERT INTO points(name,kind,address) VALUES(?,?,?)',(name,kind,address))
        admin=self.one('SELECT id FROM accounts WHERE login=?',('operator@logistica.by',))['id']
        warehouse=self.one('SELECT id FROM accounts WHERE login=?',('warehouse@logistica.by',))['id']
        courier=self.one('SELECT id FROM accounts WHERE login=?',('courier@logistica.by',))['id']
        parcel_seeds = [
            ('BY-5842-9031','Мария Иванова','+375 29 555-01-22','г. Минск, ул. Ленина, 14','Анна Новикова','+375 33 222-18-40','г. Брест, ул. Советская, 18',1,3,2.4,'Коробка · 20 × 15 × 8 см',5,courier),
            ('BY-5842-9032','П. Ковалёв','+375 29 123-55-11','Гродно','П. Ковалёв','+375 33 773-22-44','Минск',4,1,1.6,'Конверт',2,None),
            ('BY-5842-9033','Е. Соколова','+375 29 554-44-22','Минск','Е. Соколова','+375 29 555-66-77','Гомель',1,6,0.8,'Пакет',1,None),
            ('BY-5842-9034','И. Романова','+375 29 111-22-33','Брест','И. Романова','+375 29 222-33-44','Витебск',3,5,3.0,'Коробка',5,courier),
            ('BY-5842-9035','Пётр Савицкий','+375 29 111-11-11','Брест','Пётр Савицкий','+375 29 222-22-22','Брест',3,3,1.2,'Пакет',4,courier),
            ('BY-5842-9038','Ольга Климова','+375 29 333-33-33','Брест','Ольга Климова','+375 29 444-44-44','Брест',3,3,0.6,'Конверт',4,courier),
        ]
        for ix,rec in enumerate(parcel_seeds):
            track,sn,sp,sa,rn,rp,ra,origin,dest,weight,ch,status,cid=rec
            sid=self.execute('INSERT INTO contacts(name,phone,address) VALUES(?,?,?)',(sn,sp,sa))
            rid=self.execute('INSERT INTO contacts(name,phone,address) VALUES(?,?,?)',(rn,rp,ra))
            pid=f'PCL-{29841+ix}'
            self.execute('INSERT INTO parcels VALUES(?,?,?,?,?,?,?,?,?,?,?)',(pid,track,'2026-11-01T17:30:00',weight,ch,sid,rid,origin,dest,status,cid))
            self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-1',pid,'2026-11-01T17:30:00','Отправление зарегистрировано',origin,1,admin))
            if ix==0:
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-2',pid,'2026-11-02T09:12:00','Сканирование при поступлении',2,2,warehouse))
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-3',pid,'2026-11-02T14:25:00','Передана на междугородную линию',2,3,warehouse))
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-4',pid,'2026-11-02T15:32:00','Принята курьером для доставки',3,4,courier))
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-5',pid,'2026-11-02T16:10:00','Вручена получателю',3,5,courier))
            elif status>=4:
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-4',pid,'2026-11-02T15:32:00','Передана курьеру',dest,4,warehouse))
                if status==5:
                    self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-5',pid,'2026-11-02T16:10:00','Вручена получателю',dest,5,courier))
            elif status==2:
                self.execute('INSERT INTO events VALUES(?,?,?,?,?,?,?)',(f'EV-{pid}-2',pid,'2026-11-02T13:40:00','Прибыла на склад',origin,2,warehouse))
