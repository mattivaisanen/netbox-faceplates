"""
Deletes a layout's picture file from storage when the layout is deleted,
or when a new picture replaces it. (Layouts themselves go away with their
device type or device through the database's cascade.)
"""
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import FaceplateLayout


@receiver(post_delete, sender=FaceplateLayout)
def delete_picture(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)


@receiver(pre_save, sender=FaceplateLayout)
def delete_replaced_picture(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = FaceplateLayout.objects.filter(pk=instance.pk).values_list('image', flat=True).first()
    if old and old != instance.image.name:
        instance.image.storage.delete(old)
