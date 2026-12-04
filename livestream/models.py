from django.db import models


class LivestreamMartDailySummary(models.Model):
    key_id = models.BigIntegerField(primary_key=True)
    date = models.DateField(null=True, blank=True)
    brand = models.TextField(null=True, blank=True)
    platform = models.TextField(null=True, blank=True)
    active_creators = models.BigIntegerField(null=True, blank=True)
    live_duration_min = models.FloatField(null=True, blank=True)
    live_hours = models.FloatField(null=True, blank=True)
    gmv = models.BigIntegerField(null=True, blank=True)
    gross_orders = models.BigIntegerField(null=True, blank=True)
    net_orders = models.BigIntegerField(null=True, blank=True)
    items_sold = models.BigIntegerField(null=True, blank=True)
    buyers = models.BigIntegerField(null=True, blank=True)
    aov = models.FloatField(null=True, blank=True)
    viewers = models.BigIntegerField(null=True, blank=True)
    views = models.BigIntegerField(null=True, blank=True)
    avg_viewing_duration_sec = models.FloatField(null=True, blank=True)
    comments = models.BigIntegerField(null=True, blank=True)
    shares = models.BigIntegerField(null=True, blank=True)
    likes = models.BigIntegerField(null=True, blank=True)
    new_followers = models.BigIntegerField(null=True, blank=True)
    gmv_per_hour = models.FloatField(null=True, blank=True)
    gpm = models.FloatField(null=True, blank=True)
    ctr = models.FloatField(null=True, blank=True)
    ctor = models.FloatField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'livestream_mart_daily_summary'
        ordering = ['date', 'brand', 'platform']

    def __str__(self) -> str:
        return f"{self.brand} ({self.platform}) - {self.date}"


class LivestreamMartCreatorDaily(models.Model):
    key_id = models.BigIntegerField(primary_key=True)
    date = models.DateField(null=True, blank=True)
    brand = models.TextField(null=True, blank=True)
    platform = models.TextField(null=True, blank=True)
    creator_type = models.TextField(null=True, blank=True)
    creator_id = models.TextField(null=True, blank=True)
    creator_name = models.TextField(null=True, blank=True)
    live_duration_min = models.FloatField(null=True, blank=True)
    live_hours = models.FloatField(null=True, blank=True)
    gmv = models.BigIntegerField(null=True, blank=True)
    gross_orders = models.BigIntegerField(null=True, blank=True)
    net_orders = models.BigIntegerField(null=True, blank=True)
    items_sold = models.BigIntegerField(null=True, blank=True)
    buyers = models.BigIntegerField(null=True, blank=True)
    aov = models.FloatField(null=True, blank=True)
    viewers = models.BigIntegerField(null=True, blank=True)
    views = models.BigIntegerField(null=True, blank=True)
    avg_viewing_duration_sec = models.FloatField(null=True, blank=True)
    comments = models.BigIntegerField(null=True, blank=True)
    shares = models.BigIntegerField(null=True, blank=True)
    likes = models.BigIntegerField(null=True, blank=True)
    new_followers = models.BigIntegerField(null=True, blank=True)
    gmv_per_hour = models.FloatField(null=True, blank=True)
    gpm = models.FloatField(null=True, blank=True)
    ctr = models.FloatField(null=True, blank=True)
    ctor = models.FloatField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'livestream_mart_creator_daily'
        ordering = ['date', 'brand', 'platform', 'creator_name']

    def __str__(self) -> str:
        return f"{self.creator_name} [{self.brand} / {self.platform}] - {self.date}"
