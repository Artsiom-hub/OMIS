#!/usr/bin/env python3
"""Маршрут — демонстрационное локальное web-приложение на Python 3.11+.
Запуск: python app.py; интерфейс открывается в браузере автоматически.
Веб-сервер, база данных и бизнес-логика используют только стандартную библиотеку.
"""
import argparse
import json
import mimetypes
import secrets
import sys
import threading
import webbrowser
from datetime import date
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs,unquote
from core.infrastructure import Application
from core.controllers import ValidationError
from core.database import verify_password, STATUSES

BASE=Path(__file__).resolve().parent
SESSIONS={}
CONTAINER=None


class APIError(Exception):
    def __init__(self,code,message): self.code,self.message=code,message


class Handler(BaseHTTPRequestHandler):
    server_version='Marshrut/4.0'
    def log_message(self,format,*args):
        if '/api/' in str(args):super().log_message(format,*args)
    def respond(self,payload,status=200,cookie=None):
        raw=json.dumps(payload,ensure_ascii=False,default=str).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(raw)
    def body(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<0 or n>100_000:raise APIError(413,'Слишком большой запрос')
            return json.loads(self.rfile.read(n).decode('utf-8')) if n else {}
        except (ValueError,UnicodeError,json.JSONDecodeError):raise APIError(400,'Неверный JSON')
    def current_user(self):
        cookie=SimpleCookie()
        try:cookie.load(self.headers.get('Cookie',''))
        except Exception:return None
        token=cookie.get('marshrut_session')
        if not token:return None
        user_id=SESSIONS.get(token.value)
        if not user_id:return None
        user=CONTAINER.accounts.findEmployee(user_id)
        return user if user and user['active'] else None
    def authorized(self,permission=None):
        user=self.current_user()
        if not user:raise APIError(401,'Требуется вход сотрудника')
        if permission and not CONTAINER.accounts.hasPermission(user['id'],permission):
            raise APIError(403,'Недостаточно прав для операции')
        return user
    def session_payload(self,user):
        if not user:return {'user':None}
        return {'user':{**user,'permissions':CONTAINER.accounts.rolePermissions(user['role_id'])}}
    def dispatch_request(self,method):
        try:
            path=unquote(urlparse(self.path).path)
            if path.startswith('/api/'):
                params=parse_qs(urlparse(self.path).query)
                result=self.api(method,path,params)
                if result is not None:self.respond(result)
                return
            if method!='GET':raise APIError(404,'Не найдено')
            self.static(path)
        except APIError as exc:self.respond({'error':exc.message},exc.code)
        except ValidationError as exc:self.respond({'error':str(exc)},400)
        except Exception as exc:
            import traceback;traceback.print_exc()
            self.respond({'error':'Внутренняя ошибка сервера'},500)
    def do_GET(self):self.dispatch_request('GET')
    def do_POST(self):self.dispatch_request('POST')
    def do_PUT(self):self.dispatch_request('PUT')
    def static(self,path):
        files={'/':'index.html','/index.html':'index.html','/app.js':'app.js','/styles.css':'styles.css'}
        file=files.get(path)
        if not file:raise APIError(404,'Страница не найдена')
        full=BASE/'static'/file
        if not full.is_file():raise APIError(404,'Файл не найден')
        content=full.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type',('text/html' if file.endswith('.html') else 'text/javascript' if file.endswith('.js') else 'text/css')+'; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-cache')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers();self.wfile.write(content)
    def api(self,method,path,params):
        def get(name,default=''):return params.get(name,[default])[0]
        if method=='GET' and path=='/api/session':return self.session_payload(self.current_user())
        if method=='GET' and path=='/api/version':return {'name':'Маршрут','version':'3.0','port':self.server.server_port}
        if method=='POST' and path=='/api/login':
            body=self.body();login=str(body.get('login','')).strip().lower();password=str(body.get('password',''))
            person=CONTAINER.accounts.byLogin(login)
            if not person or not person['active'] or not verify_password(password,person['password_hash']):
                raise APIError(401,'Неверный логин или пароль')
            token=secrets.token_urlsafe(36)
            SESSIONS[token]=person['id']
            self.respond(self.session_payload(CONTAINER.accounts.findEmployee(person['id'])),cookie=f'marshrut_session={token}; HttpOnly; SameSite=Lax; Path=/')
            return None
        if method=='POST' and path=='/api/logout':
            cookie=SimpleCookie()
            try:cookie.load(self.headers.get('Cookie',''))
            except Exception:pass
            if cookie.get('marshrut_session'):SESSIONS.pop(cookie['marshrut_session'].value,None)
            self.respond({'ok':True},cookie='marshrut_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0')
            return None
        if method=='GET' and path.startswith('/api/track/'):
            tracking=path.rsplit('/',1)[-1]
            result=CONTAINER.tracking.track(tracking,public=True)
            if not result:raise APIError(404,'Посылка с таким трек-номером не найдена')
            return result
        if method=='GET' and path=='/api/points':
            self.authorized();return {'items':CONTAINER.points.list()}
        if method=='POST' and path=='/api/points':
            self.authorized('points.manage');b=self.body()
            name=str(b.get('name','')).strip();kind=str(b.get('kind','')).strip();address=str(b.get('address','')).strip()
            if not name or not address or kind not in ('Склад','Отделение'):raise APIError(400,'Заполните название, тип и адрес пункта')
            pid=CONTAINER.points.create(name,kind,address)
            return {'id':pid}
        if method=='GET' and path=='/api/employees':
            self.authorized('employees.manage');return {'items':CONTAINER.accounts.list()}
        if method=='POST' and path=='/api/employees':
            self.authorized('employees.manage');b=self.body()
            person=CONTAINER.access.createAccount(str(b.get('login','')).strip().lower(),str(b.get('password','')),
                str(b.get('name','')).strip(),int(b.get('role_id',0)))
            return {'id':person['id']}
        if method=='GET' and path=='/api/roles':
            self.authorized();return {'items':[dict(r,permissions=CONTAINER.accounts.rolePermissions(r['id'])) for r in CONTAINER.accounts.roles()],
              'permissions':CONTAINER.accounts.permissions()}
        if method=='PUT' and path.startswith('/api/roles/') and path.endswith('/permissions'):
            self.authorized('roles.manage');segments=path.split('/');rid=int(segments[3]);b=self.body()
            if not isinstance(b.get('permissions'),list):raise APIError(400,'Не передан список разрешений')
            CONTAINER.access.updatePermissions(rid,b['permissions']);return {'ok':True}
        if method=='GET' and path=='/api/profile':
            user=self.authorized();return {'user':user}
        if method=='GET' and path=='/api/parcels':
            self.authorized('parcels.read')
            items=CONTAINER.parcels.list(get('q'),get('status'))
            return {'items':items}
        if method=='POST' and path=='/api/parcels':
            user=self.authorized('parcels.create')
            tracking=CONTAINER.registration.registerParcel(self.body(),user['id'])
            return {'tracking':tracking}
        if method=='GET' and path=='/api/deliveries':
            user=self.authorized('deliveries.read')
            # Курьер видит свои назначения, оператор и администратор — все назначенные.
            if user['role']=='Курьер':
                items=CONTAINER.parcels.list(courierId=user['id'])
            else:
                items=[p for p in CONTAINER.parcels.list() if p['courier_id'] is not None]
            return {'items':items}
        if method=='GET' and path=='/api/couriers':
            self.authorized()
            return {'items':[x for x in CONTAINER.accounts.list() if x['role']=='Курьер' and x['active']]}
        if method=='GET' and path=='/api/stats':
            user=self.authorized()
            if get('scope')=='deliveries':
                self.authorized('deliveries.read')
                courier_id=user['id'] if user['role']=='Курьер' else None
                items=CONTAINER.parcels.list(courierId=courier_id)
                if courier_id is None:
                    items=[p for p in items if p['courier_id'] is not None]
                    row=CONTAINER.db.one('''SELECT COUNT(DISTINCT e.parcel_id) AS cnt
                        FROM events e JOIN parcels p ON p.id=e.parcel_id
                        WHERE p.courier_id IS NOT NULL AND e.status_id=5
                          AND substr(e.occurred_at,1,10)=?''', (date.today().isoformat(),))
                else:
                    row=CONTAINER.db.one('''SELECT COUNT(DISTINCT e.parcel_id) AS cnt
                        FROM events e JOIN parcels p ON p.id=e.parcel_id
                        WHERE p.courier_id=? AND e.status_id=5
                          AND substr(e.occurred_at,1,10)=?''',
                        (courier_id,date.today().isoformat()))
                return {'assigned':sum(p['status']!='Доставлена' for p in items),
                    'on_route':sum(p['status']=='Передана курьеру' for p in items),
                    'delivered':row['cnt'] if row else 0}
            self.authorized('parcels.read')
            items=CONTAINER.parcels.list()
            return {'total':len(items),'processing':sum(p['status'] not in ('Доставлена','В пути') for p in items),
                'transit':sum(p['status']=='В пути' for p in items),
                'delivered':sum(p['status']=='Доставлена' for p in items)}
        if path.startswith('/api/parcels/'):
            segments=path.split('/')
            if len(segments)<4:raise APIError(404,'Не найдено')
            tracking=segments[3].upper()
            parcel=CONTAINER.tracking.findParcel(tracking)
            if not parcel:raise APIError(404,'Посылка не найдена')
            if method=='GET' and len(segments)==4:
                user=self.authorized()
                if not CONTAINER.accounts.hasPermission(user['id'],'parcels.read') and parcel['courier_id']!=user['id']:
                    raise APIError(403,'Нет доступа к посылке')
                return {'parcel':parcel,'history':CONTAINER.events.getHistory(parcel['id'])}
            if method=='POST' and len(segments)==5 and segments[4]=='events':
                user=self.authorized();b=self.body()
                try:pointid=int(b['point_id']);statusid=int(b['status_id'])
                except (ValueError,KeyError,TypeError):raise APIError(400,'Не указаны статус и логистический пункт')
                if statusid==5:
                    CONTAINER.operations.confirmDelivery(parcel['id'],user['id'],pointid,str(b.get('comment','')).strip() or 'Вручена получателю')
                else:
                    CONTAINER.operations.recordMovement(parcel['id'],pointid,statusid,user['id'],str(b.get('comment','')))
                return {'ok':True}
            if method=='POST' and len(segments)==5 and segments[4]=='assign':
                user=self.authorized('parcels.assign');b=self.body()
                try:courierid=int(b['courier_id']);pointid=int(b['point_id'])
                except (KeyError,ValueError,TypeError):raise APIError(400,'Выберите курьера и пункт')
                CONTAINER.operations.assignCourier(parcel['id'],user['id'],courierid,pointid)
                return {'ok':True}
        raise APIError(404,'Неизвестный адрес API')


def main(argv=None):
    global CONTAINER
    parser=argparse.ArgumentParser(description='Система учёта и отслеживания посылок «Маршрут»')
    parser.add_argument('--port',type=int,default=8790)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--db',default=str(BASE/'data'/'marshrut.sqlite3'))
    args=parser.parse_args(argv)
    CONTAINER=Application.main(args.db)
    try:
        server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError as error:
        print(f'Не удалось запустить сервер на порту {args.port}: {error}',flush=True)
        print('Закройте ранее запущенный процесс либо используйте --port 8791',flush=True)
        sys.exit(1)
    url=f'http://127.0.0.1:{args.port}'
    print('Маршрут 4.0 (обновлённый интерфейс) запущен:',url,flush=True)
    print('Демо: operator@logistica.by / demo123; courier@logistica.by / demo123; admin@logistica.by / demo123',flush=True)
    if not args.no_browser:threading.Timer(0.7,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:print('\nСервер остановлен')
    finally:server.server_close()


if __name__=='__main__':main()
