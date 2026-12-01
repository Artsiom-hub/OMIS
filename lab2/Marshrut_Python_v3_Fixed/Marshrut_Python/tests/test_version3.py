"""Regression tests for v3: operator end-to-end and legacy SQLite upgrade."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.database import Database
from core.infrastructure import Application


class Version3Tests(unittest.TestCase):
    def test_operator_can_manage_complete_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            c = Application.main(Path(folder) / 'test.sqlite3')
            operator = c.accounts.byLogin('operator@logistica.by')['id']
            courier = c.accounts.byLogin('courier@logistica.by')['id']
            for permission in ('parcels.move', 'parcels.assign', 'deliveries.read', 'deliveries.complete'):
                self.assertTrue(c.accounts.hasPermission(operator, permission), permission)
            track = c.registration.registerParcel({
                'senderName': 'Отправитель', 'senderPhone': '+375291111111', 'senderAddress': 'Минск',
                'recipientName': 'Получатель', 'recipientPhone': '+375292222222', 'recipientAddress': 'Брест',
                'originPointId': '1', 'destinationPointId': '3', 'weight': '2.4',
                'characteristics': 'Коробка'}, operator)
            parcel = c.tracking.findParcel(track)
            self.assertEqual(parcel['status'], 'Принята')
            c.operations.recordMovement(parcel['id'], 2, 2, operator, 'На складе')
            c.operations.assignCourier(parcel['id'], operator, courier, 3)
            parcel = c.tracking.findParcel(track)
            self.assertEqual(parcel['status'], 'Передана курьеру')
            c.operations.confirmDelivery(parcel['id'], operator, 3, 'Вручена получателю.')
            record = c.tracking.track(track)
            self.assertEqual(record['parcel']['status'], 'Доставлена')
            self.assertEqual(record['history'][0]['comment'], 'Вручена получателю.')
            self.assertEqual(len(record['history']), 4)
            c.db.connection.close()

    def test_migration_preserves_existing_parcels_and_adds_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'legacy.sqlite3'
            db = Database(path)
            role = db.one('SELECT id FROM roles WHERE name=?', ('Оператор',))['id']
            for code in ('parcels.move', 'parcels.assign', 'deliveries.read', 'deliveries.complete'):
                db.execute('''DELETE FROM role_permissions WHERE role_id=? AND permission_id=(
                    SELECT id FROM permissions WHERE code=?)''', (role, code))
            db.connection.execute('PRAGMA user_version=1')
            parcel_count = db.one('SELECT COUNT(*) AS n FROM parcels')['n']
            db.connection.close()
            upgraded = Database(path)
            permission_rows = upgraded.query('''SELECT p.code FROM permissions p
                JOIN role_permissions rp ON p.id=rp.permission_id WHERE rp.role_id=?''', (role,))
            permissions = {row['code'] for row in permission_rows}
            for code in ('parcels.move', 'parcels.assign', 'deliveries.read', 'deliveries.complete'):
                self.assertIn(code, permissions)
            self.assertEqual(upgraded.one('SELECT COUNT(*) AS n FROM parcels')['n'], parcel_count)
            self.assertEqual(upgraded.connection.execute('PRAGMA user_version').fetchone()[0], 3)
            upgraded.connection.close()


if __name__ == '__main__':
    unittest.main()
