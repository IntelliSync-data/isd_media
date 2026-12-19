import hashlib
import logging
import os
import time

from odoo.tools import config

from .base import DEFAULT_PREFIX, StorageProvider, clean_prefix

_logger = logging.getLogger(__name__)


class LocalStorageProvider(StorageProvider):
    """Local filesystem storage provider using Odoo's filestore."""

    def _get_media_dir(self):
        """Get the media storage directory path."""
        data_dir = config.get('data_dir', '/var/lib/odoo')
        db_name = self.env.cr.dbname
        media_dir = os.path.join(data_dir, 'filestore', db_name, 'isd_media')
        os.makedirs(media_dir, exist_ok=True)
        return media_dir

    def _generate_key(self, file_name, prefix=DEFAULT_PREFIX):
        """Generate a unique storage key based on timestamp and file name."""
        timestamp = str(time.time()).encode()
        name_hash = hashlib.sha256(timestamp + file_name.encode()).hexdigest()[:16]
        ext = os.path.splitext(file_name)[1] or ''
        return f"{clean_prefix(prefix)}/{name_hash}{ext}"

    def upload(self, file_data, file_name, mime_type, prefix=DEFAULT_PREFIX):
        storage_key = self._generate_key(file_name, prefix)
        media_dir = self._get_media_dir()
        file_path = os.path.join(media_dir, storage_key)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

        with open(file_path, 'wb') as f:
            f.write(file_data)

        _logger.info("Local storage: uploaded %s (%d bytes)", storage_key, len(file_data))
        return storage_key

    def delete(self, storage_key):
        media_dir = self._get_media_dir()
        file_path = os.path.join(media_dir, storage_key)
        if os.path.exists(file_path):
            os.remove(file_path)
            _logger.info("Local storage: deleted %s", storage_key)

    def exists(self, storage_key):
        media_dir = self._get_media_dir()
        file_path = os.path.join(media_dir, storage_key)
        return os.path.exists(file_path)

    def get_url(self, storage_key):
        return f'/isd_media/file/{storage_key}'

    def delete_older_than(self, prefix, before):
        prefix = clean_prefix(prefix)
        folder = os.path.join(self._get_media_dir(), prefix)
        if not os.path.isdir(folder):
            return 0
        limit = before.timestamp()
        count = 0
        for current, _dirs, files in os.walk(folder, topdown=False):
            for name in files:
                path = os.path.join(current, name)
                try:
                    if os.path.getmtime(path) < limit:
                        os.remove(path)
                        count += 1
                except FileNotFoundError:
                    continue
            if current != folder and not os.listdir(current):
                os.rmdir(current)
        if count:
            _logger.info("Local storage: deleted %d old file(s) of %s/", count, prefix)
        return count
