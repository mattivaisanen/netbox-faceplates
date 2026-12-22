"""Layout pictures: the upload size limit, and small copies for rack elevations."""
import base64
import hashlib
import logging
from io import BytesIO

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext as _
from PIL import Image

from .settings import get_setting

logger = logging.getLogger(__name__)

# Rack elevations draw a device a few hundred pixels wide; this stays sharp when zoomed in.
SMALL_WIDTH = 1000
CACHE_SECONDS = 7 * 24 * 3600


def check_picture_size(picture):
    """
    Refuse a new upload over the max_image_size_mb setting. Used by the form and
    the REST API. A picture already saved is not checked again, so lowering the
    limit doesn't block editing its layout.
    """
    limit = get_setting('max_image_size_mb')
    if isinstance(picture, UploadedFile) and picture.size > limit * 1024 * 1024:
        raise ValidationError(_('The picture is larger than {limit} MB.').format(limit=limit))


def small_data_url(picture):
    """
    A scaled-down copy of a stored picture as a data: URL, or None if the file
    can't be read. Cached by name and modification time, so a replaced file
    gets a new copy.
    """
    try:
        changed = picture.storage.get_modified_time(picture.name)
        key = 'netbox_faceplates:picture:' + hashlib.sha256(f'{picture.name}|{changed}'.encode()).hexdigest()
        url = cache.get(key)
        if url is None:
            url = _shrink(picture)
            cache.set(key, url, CACHE_SECONDS)
        return url
    except Exception as e:  # a missing or broken picture must not break the elevation
        logger.warning('Faceplate picture %s could not be read: %s', picture.name, e)
        return None


def _shrink(picture):
    with picture.storage.open(picture.name, 'rb') as file, Image.open(file) as image:
        # WebP keeps transparency, and every browser NetBox supports shows it.
        small = image.convert('RGBA')
        small.thumbnail((SMALL_WIDTH, SMALL_WIDTH * 10))  # only ever scales down
        output = BytesIO()
        small.save(output, 'WEBP', quality=80)
    return 'data:image/webp;base64,' + base64.b64encode(output.getvalue()).decode()
