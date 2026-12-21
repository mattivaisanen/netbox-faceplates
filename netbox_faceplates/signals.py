"""
Deletes a layout's picture file from storage when the layout is deleted,
or when a new picture replaces it. (Layouts themselves go away with their
device type or device through the database's cascade.)

Files can't be rolled back, so they are deleted only after the database
transaction commits. If NetBox undoes the change, the picture stays.
"""
from functools import partial

from django.db import transaction
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import FaceplateLayout


def delete_file_on_commit(storage, name, using):
    # robust: the change is already saved by then, so a storage error is
    # logged instead of failing the request.
    transaction.on_commit(partial(storage.delete, name), using=using, robust=True)


@receiver(post_delete, sender=FaceplateLayout)
def delete_picture(sender, instance, using, **kwargs):
    if instance.image:
        delete_file_on_commit(instance.image.storage, instance.image.name, using)


@receiver(pre_save, sender=FaceplateLayout)
def delete_replaced_picture(sender, instance, using, **kwargs):
    if not instance.pk:
        return
    old = FaceplateLayout.objects.filter(pk=instance.pk).values_list('image', flat=True).first()
    if old and old != instance.image.name:
        delete_file_on_commit(instance.image.storage, old, using)
