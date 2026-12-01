"""Проверка основных пользовательских сценариев системы «Маршрут».
Запуск из корня проекта: python -m unittest discover -s tests -v
"""
import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import app
from core.controllers import TRANSITIONS


class WebApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        app.SESSIONS.clear()
        app.CONTAINER=app.Application.main(Path(cls.tmp.name)/'test.sqlite3')
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.url=f'http://127.0.0.1:{cls.server.server_port}'
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.operator=cls.new_client()
        cls.courier=cls.new_client()
        cls.admin=cls.new_client()
        cls.warehouse=cls.new_client()
        cls.login(cls.operator,'operator@logistica.by')
        cls.login(cls.courier,'courier@logistica.by')
        cls.login(cls.admin,'admin@logistica.by')
        cls.login(cls.warehouse,'warehouse@logistica.by')

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()

    @classmethod
    def new_client(cls):
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    @classmethod
    def request(cls,client,method,path,data=None):
        body=json.dumps(data,ensure_ascii=False).encode() if data is not None else None
        request=urllib.request.Request(cls.url+path,data=body,method=method,headers={'Content-Type':'application/json'})
        try:
            result=client.open(request,timeout=5)
            return result.status,json.loads(result.read()) if path.startswith('/api') else result.read()
        except urllib.error.HTTPError as e:return e.code,json.loads(e.read())

    @classmethod
    def login(cls,client,login):
        status,data=cls.request(client,'POST','/api/login',{'login':login,'password':'demo123'})
        assert status==200,(status,data)

    def test_01_guests_can_track_without_login(self):
        code,data=self.request(self.new_client(),'GET','/api/track/BY-5842-9031')
        self.assertEqual(code,200)
        self.assertEqual(data['parcel']['status'],'Доставлена')
        self.assertNotIn('sender_phone',data['parcel'])
        self.assertGreaterEqual(len(data['history']),2)

    def test_02_guests_cannot_read_internal_parcels(self):
        code,data=self.request(self.new_client(),'GET','/api/parcels')
        self.assertEqual(code,401)

    def test_03_role_based_permissions(self):
        status,_=self.request(self.courier,'GET','/api/employees')
        self.assertEqual(status,403)
        status,data=self.request(self.courier,'GET','/api/deliveries')
        self.assertEqual(status,200)
        self.assertGreater(len(data['items']),0)
        status,_=self.request(self.operator,'POST','/api/points',{'name':'Test','kind':'Склад','address':'Test'})
        self.assertEqual(status,403)

    def test_04_register_move_assign_and_deliver(self):
        payload={
            'senderName':'Тест Отправитель','senderPhone':'+375290000001','senderAddress':'Минск',
            'recipientName':'Тест Получатель','recipientPhone':'+375290000002','recipientAddress':'Брест',
            'originPointId':1,'destinationPointId':3,'weight':1.5,'characteristics':'Коробка'}
        code,result=self.request(self.operator,'POST','/api/parcels',payload)
        self.assertEqual(code,200,result)
        tracking=result['tracking'];self.assertTrue(tracking.startswith('BY-'))
        code,result=self.request(self.warehouse,'GET',f'/api/parcels/{tracking}')
        self.assertEqual(code,200,result)
        self.assertEqual(result['parcel']['status'],'Принята')
        code,result=self.request(self.warehouse,'POST',f'/api/parcels/{tracking}/events',{
            'point_id':2,'status_id':2,'comment':'Поступление на склад'})
        self.assertEqual(code,200,result)
        courier_id=app.CONTAINER.accounts.byLogin('courier@logistica.by')['id']
        code,result=self.request(self.warehouse,'POST',f'/api/parcels/{tracking}/assign',{
            'point_id':3,'courier_id':courier_id})
        self.assertEqual(code,200,result)
        code,result=self.request(self.courier,'POST',f'/api/parcels/{tracking}/events',{
            'point_id':3,'status_id':5,'comment':'Вручена получателю'})
        self.assertEqual(code,200,result)
        code,result=self.request(self.new_client(),'GET',f'/api/track/{tracking}')
        self.assertEqual(code,200,result)
        self.assertEqual(result['parcel']['status'],'Доставлена')
        self.assertEqual([x['status'] for x in result['history']][:3],['Доставлена','Передана курьеру','На складе'])
        code,_=self.request(self.courier,'POST',f'/api/parcels/{tracking}/events',{'point_id':3,'status_id':5})
        self.assertEqual(code,400)

    def test_05_admin_can_manage_points_and_employees(self):
        code,data=self.request(self.admin,'POST','/api/points',{'name':'Тестовый пункт','kind':'Склад','address':'ул. Тестовая, 1'})
        self.assertEqual(code,200,data)
        code,data=self.request(self.admin,'POST','/api/employees',{
            'name':'Новый оператор','login':'new-operator@logistica.by','role_id':1,'password':'secret456'})
        self.assertEqual(code,200,data)
        code,data=self.request(self.admin,'GET','/api/roles')
        self.assertEqual(code,200)
        self.assertTrue(any(x['name']=='Администратор' for x in data['items']))
        code,data=self.request(self.admin,'PUT','/api/roles/1/permissions',{
            'permissions':['parcels.read','parcels.create']})
        self.assertEqual(code,200,data)

    def test_06_frontend_assets_available(self):
        for path,required in [('/','Маршрут'),('/styles.css','.sidebar'),('/app.js','loginScreen')]:
            code,data=self.request(self.new_client(),'GET',path)
            self.assertEqual(code,200,path)
            self.assertIn(required,data.decode('utf-8'))

    def test_07_state_transitions_defined(self):
        self.assertIn('На складе',TRANSITIONS['Принята'])
        self.assertIn('Доставлена',TRANSITIONS['Передана курьеру'])
        self.assertFalse(TRANSITIONS['Доставлена'])


if __name__=='__main__':unittest.main()
