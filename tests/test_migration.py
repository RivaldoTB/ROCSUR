import gzip
import importlib.util
import json
import os
import unittest
import uuid
from unittest.mock import patch

try:
    from deployment.ec2 import import_from_railway as migration
except ImportError:
    spec = importlib.util.spec_from_file_location('rocsur_import', '/tmp/rocsur-import.py')
    migration = importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)


class MigrationValidationTests(unittest.TestCase):
    def test_mysql_console_snapshot_uses_one_read_only_connection(self):
        from deployment.ec2 import railway_export
        from types import SimpleNamespace
        import sys
        result = SimpleNamespace(returncode=0, stdout=b'{"table":"orders","row":{"id":"test"}}\n')
        with patch.dict(sys.modules, {'import_from_railway': migration}), patch.dict(os.environ, {'MYSQL_ROOT_PASSWORD': 'test-secret'}), patch.object(railway_export.subprocess, 'run', return_value=result) as command:
            tables = railway_export.snapshot_from_mysql_console()
        self.assertEqual(tables['orders'], [{'id': 'test'}])
        self.assertEqual(len(tables['products']), 0)
        arguments = command.call_args.args[0]
        self.assertIn('READ ONLY', arguments[-1])
        self.assertTrue(arguments[-1].endswith('ROLLBACK'))
        self.assertNotIn('test-secret', str(arguments))

    def test_rejects_unknown_source_and_tables_before_database_access(self):
        data = {'schema': 1, 'source_service': migration.SOURCE, 'tables': {table: [] for table in migration.COLUMNS}}
        body = lambda: gzip.compress(json.dumps(data).encode())
        migration.decode(body())
        data['tables']['directus_users'] = []
        with self.assertRaises(ValueError): migration.decode(body())
        del data['tables']['directus_users']
        data['source_service'] = 'wrong-project'
        with self.assertRaises(ValueError): migration.decode(body())

    def test_json_comparison_preserves_semantics_across_mysql_serialization(self):
        self.assertEqual(migration.canonical({'payload': '{"a":1,"b":2}'}), migration.canonical({'payload': '{ "b": 2, "a": 1 }'}))


@unittest.skipUnless(os.getenv('ROCSUR_TEST_ISOLATED') == '1' and os.getenv('MYSQL_HOST') == 'mysql', 'isolated staging database required')
class MigrationTransactionTests(unittest.TestCase):
    def test_preserves_catalog_and_imports_legacy_order_without_deducting_stock(self):
        from db import connect
        tables = {}
        with connect() as database, database.cursor() as cursor:
            for table in migration.COLUMNS:
                cursor.execute('SELECT * FROM `'+table+'`'); tables[table] = list(cursor.fetchall())
        order_id = str(uuid.uuid4())
        fixture = dict(id=order_id, order_number='RC-MIG-'+uuid.uuid4().hex[:16], customer=json.dumps({'email': 'migration-test@example.invalid'}), items='[]', subtotal=100, shipping=0, total=100, payment_method='plin', status='pendiente', created_at='2026-01-01 00:00:00')
        tables['orders'].append(fixture)
        body = gzip.compress(json.dumps({'schema': 1, 'source_service': migration.SOURCE, 'tables': tables}, default=str).encode())
        try:
            migration.apply(body)
            with connect() as database, database.cursor() as cursor:
                cursor.execute('SELECT total FROM orders WHERE id=%s', (order_id,))
                self.assertEqual(cursor.fetchone()['total'], 100)
                cursor.execute('SELECT id,stock FROM products')
                self.assertEqual({row['id']: row['stock'] for row in cursor.fetchall()}, {row['id']: row['stock'] for row in tables['products']})
            # Exact same snapshot is safe to retry; it does not duplicate the order.
            migration.apply(body)
        finally:
            with connect() as database, database.cursor() as cursor:
                cursor.execute('DELETE FROM orders WHERE id=%s AND order_number=%s', (order_id, fixture['order_number'])); database.commit()
