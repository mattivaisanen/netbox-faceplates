"""Picture files: deleted only once the database change is final, limited in size, scaled down for elevations."""
import tempfile
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import TestCase, override_settings
from PIL import Image

from netbox_faceplates.models import FaceplateLayout
from netbox_faceplates.pictures import check_picture_size, small_data_url


def picture(name):
    buffer = BytesIO()
    Image.new('RGB', (2, 2)).save(buffer, 'PNG')
    return ContentFile(buffer.getvalue(), name=name)


class PictureCleanupTest(TestCase):
    def setUp(self):
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.layout = FaceplateLayout.objects.create(name='Template', image=picture('old.png'))
        self.storage = self.layout.image.storage
        self.old = self.layout.image.name

    def replace(self):
        layout = FaceplateLayout.objects.get(pk=self.layout.pk)
        layout.image = picture('new.png')
        layout.save()
        return layout.image.name

    def delete(self):
        FaceplateLayout.objects.get(pk=self.layout.pk).delete()

    def test_undone_change_keeps_the_picture(self):
        for change in (self.replace, self.delete):
            with self.subTest(change.__name__), self.captureOnCommitCallbacks(execute=True):
                with transaction.atomic():
                    change()
                    transaction.set_rollback(True)
            self.assertTrue(self.storage.exists(self.old))

    def test_saved_change_removes_the_old_picture(self):
        with self.captureOnCommitCallbacks(execute=True):
            new = self.replace()
        self.assertFalse(self.storage.exists(self.old))
        self.assertTrue(self.storage.exists(new))
        with self.captureOnCommitCallbacks(execute=True):
            self.delete()
        self.assertFalse(self.storage.exists(new))

    def test_size_limit_and_small_copy(self):
        with self.assertRaises(ValidationError):
            check_picture_size(SimpleUploadedFile('big.png', b'0' * (5 * 1024 * 1024 + 1)))
        self.assertTrue(small_data_url(self.layout.image).startswith('data:image/webp;base64,'))
        self.storage.delete(self.old)
        self.assertIsNone(small_data_url(self.layout.image))
