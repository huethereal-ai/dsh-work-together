import sqlite3
import tempfile
import unittest
from pathlib import Path
from mapc.operations import backup_sqlite, restore_sqlite, validate_production_config

class OperationsTests(unittest.TestCase):
    def test_config_requires_tls_and_limits(self):
        with self.assertRaisesRegex(ValueError, 'TLS_REQUIRED'):
            validate_production_config({'tls_enabled': False, 'allowed_origins':['https://x'], 'rate_limit':1, 'request_size_limit':1})
        self.assertTrue(validate_production_config({'tls_enabled':True, 'allowed_origins':['https://x'], 'rate_limit':10, 'request_size_limit':1024})['valid'])
    def test_backup_restore_and_digest(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/'source.db'; backup=root/'backup.db'; restored=root/'restored.db'
            db=sqlite3.connect(source); db.execute('create table t(v text)'); db.execute("insert into t values ('ok')"); db.commit(); db.close()
            result=backup_sqlite(source, backup)
            restored_result=restore_sqlite(backup, restored)
            self.assertEqual(result['sha256'], restored_result['sha256'])
            db=sqlite3.connect(restored); self.assertEqual(db.execute('select v from t').fetchone()[0], 'ok'); db.close()
            with self.assertRaises(FileExistsError): backup_sqlite(source, backup)
