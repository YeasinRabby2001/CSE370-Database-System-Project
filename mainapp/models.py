from django.db import models

# Create your models here.

class Authority(models.Model):
    designation = models.CharField(max_length=50, primary_key=True)
    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15, unique=True)
    password = models.CharField(max_length=128)

    class Meta:
        db_table = "authority"
        verbose_name_plural = "authorities"   # otherwise the admin shows "Authoritys"

    def __str__(self):
        return f"{self.name} ({self.designation})"
