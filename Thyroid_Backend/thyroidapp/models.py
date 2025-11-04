from django.db import models

class ThyroidRecord(models.Model):
    record_id = models.CharField(max_length=32, unique=True)
    age = models.FloatField(null=True, blank=True)
    sex = models.CharField(max_length=1, null=True, blank=True)

    on_thyroxine = models.BooleanField(null=True, blank=True)
    query_on_thyroxine = models.BooleanField(null=True, blank=True)
    on_antithyroid_medication = models.BooleanField(null=True, blank=True)
    sick = models.BooleanField(null=True, blank=True)
    pregnant = models.BooleanField(null=True, blank=True)
    thyroid_surgery = models.BooleanField(null=True, blank=True)
    i131_treatment = models.BooleanField(null=True, blank=True)
    query_hypothyroid = models.BooleanField(null=True, blank=True)
    query_hyperthyroid = models.BooleanField(null=True, blank=True)
    lithium = models.BooleanField(null=True, blank=True)
    goitre = models.BooleanField(null=True, blank=True)
    tumor = models.BooleanField(null=True, blank=True)
    hypopituitary = models.BooleanField(null=True, blank=True)
    psych = models.BooleanField(null=True, blank=True)

    tsh_measured = models.BooleanField(null=True, blank=True)
    tsh = models.FloatField(null=True, blank=True)
    t3_measured = models.BooleanField(null=True, blank=True)
    t3 = models.FloatField(null=True, blank=True)
    tt4_measured = models.BooleanField(null=True, blank=True)
    tt4 = models.FloatField(null=True, blank=True)
    t4u_measured = models.BooleanField(null=True, blank=True)
    t4u = models.FloatField(null=True, blank=True)
    fti_measured = models.BooleanField(null=True, blank=True)
    fti = models.FloatField(null=True, blank=True)
    tbg_measured = models.BooleanField(null=True, blank=True)
    tbg = models.FloatField(null=True, blank=True)

    referral_source = models.CharField(max_length=10, null=True, blank=True)
    diagnosis = models.CharField(max_length=32)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "thyroid_record"
        indexes = [
            models.Index(fields=["record_id"]),
            models.Index(fields=["diagnosis"]),
        ]
        verbose_name = "Thyroid Record"
        verbose_name_plural = "Thyroid Records"

    def __str__(self):
        return f"{self.record_id} / {self.diagnosis}"
