import os
import time

from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase

from ..storage.local_storage import LocalStorageProvider


class TestCleanup(TransactionCase):

    def setUp(self):
        super().setUp()
        self.storage = LocalStorageProvider(self.env)
        self.Rule = self.env['isd.media.cleanup.rule']
        self.keys = []

    def tearDown(self):
        for key in self.keys:
            self.storage.delete(key)
        super().tearDown()

    def put(self, prefix, days_old):
        key = self.storage.upload(b'x', 'photo.png', 'image/png', prefix=prefix)
        self.keys.append(key)
        when = time.time() - days_old * 86400
        os.utime(os.path.join(self.storage._get_media_dir(), key), (when, when))
        return key

    def test_prefix_in_key(self):
        key = self.put('test_cleanup/booth', 0)
        self.assertTrue(key.startswith('test_cleanup/booth/'))
        self.assertTrue(self.storage.get_url(key).startswith('/isd_media/file/test_cleanup/booth/'))
        self.assertTrue(self.storage.upload(b'x', 'a.png', 'image/png').startswith('media/'))
        self.keys.append(self.storage.upload(b'x', 'a.png', 'image/png'))
        for bad in ('../etc', 'a/../b', '', 'A B'):
            with self.assertRaises(ValueError):
                self.storage.upload(b'x', 'a.png', 'image/png', prefix=bad)

    def test_clean_now(self):
        old = self.put('test_cleanup', 5)
        recent = self.put('test_cleanup', 1)
        library = self.put('media', 30)
        other = self.put('test_cleanup_other', 30)
        rule = self.Rule.create({'prefix': '/Test_Cleanup/', 'days': 3})
        self.assertEqual(rule.prefix, 'test_cleanup')
        result = rule.action_clean_now()
        self.assertEqual(result['params']['type'], 'success')
        self.assertFalse(self.storage.exists(old))
        self.assertTrue(self.storage.exists(recent))
        self.assertTrue(self.storage.exists(library))
        self.assertTrue(self.storage.exists(other))
        self.assertEqual(rule.last_deleted, 1)
        self.assertTrue(rule.last_run)
        # Archived rules do not run from Settings
        rule.active = False
        self.put('test_cleanup', 5)
        with self.assertRaises(Exception):
            self.env['res.config.settings'].create({}).action_clean_old_media()

    def test_library_folder_refused(self):
        for prefix in ('media', 'media/sub', 'MEDIA'):
            with self.assertRaises(ValidationError):
                self.Rule.create({'prefix': prefix})
        with self.assertRaises(ValidationError):
            self.Rule.create({'prefix': 'x', 'days': 0})

    def test_ensure_rule(self):
        rule = self.Rule._ensure_rule('test_cleanup_booth', 3)
        rule.write({'days': 7, 'active': False})
        self.assertEqual(self.Rule._ensure_rule('test_cleanup_booth', 3), rule)
        self.assertEqual(rule.days, 7)
