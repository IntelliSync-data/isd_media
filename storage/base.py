import abc
import re

DEFAULT_PREFIX = 'media'
_PREFIX_RE = re.compile(r'^[a-z0-9][a-z0-9_\-]*(/[a-z0-9][a-z0-9_\-]*)*$')


def clean_prefix(prefix):
    """The folder of a file, without slashes around it.

    Only lower case letters, digits, '-', '_' and '/' between parts, so a
    prefix can never point outside the storage folder.
    """
    prefix = (prefix or '').strip().strip('/').lower()
    if not _PREFIX_RE.match(prefix):
        raise ValueError(f'Invalid storage prefix: {prefix!r}')
    return prefix


class StorageProvider(abc.ABC):
    """Abstract base class for storage providers."""

    def __init__(self, env):
        self.env = env
        self.ICP = env['ir.config_parameter'].sudo()

    @abc.abstractmethod
    def upload(self, file_data, file_name, mime_type, prefix=DEFAULT_PREFIX):
        """Upload file and return storage key.

        Args:
            file_data: Raw file bytes
            file_name: Original file name
            mime_type: MIME type string
            prefix: Folder of the file; the media library uses 'media'

        Returns:
            str: Storage key for the uploaded file
        """

    @abc.abstractmethod
    def delete(self, storage_key):
        """Delete file by storage key.

        Args:
            storage_key: The key returned by upload()
        """

    @abc.abstractmethod
    def exists(self, storage_key):
        """Check if file exists.

        Args:
            storage_key: The key returned by upload()

        Returns:
            bool: True if file exists
        """

    @abc.abstractmethod
    def get_url(self, storage_key):
        """Get public URL for file.

        Args:
            storage_key: The key returned by upload()

        Returns:
            str: Public URL to access the file
        """

    @abc.abstractmethod
    def delete_older_than(self, prefix, before):
        """Delete the files of a prefix folder written before a time.

        Args:
            prefix: Folder, as given to upload()
            before: Timezone-aware datetime

        Returns:
            int: Number of files deleted
        """
