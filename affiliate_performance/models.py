from django.db import models


class AffiliateCreatorDailyPerformance(models.Model):
    """
    Unmanaged model mapped to `affiliate_creator_daily_performance`.
    Composite natural PK in PostgreSQL: (report_date, brand, platform).
    `report_date` is marked primary_key=True solely to satisfy Django ORM.
    DO NOT create or run migrations for this model.
    """

    report_date = models.DateField(primary_key=True)
    brand = models.CharField(max_length=255)
    platform = models.CharField(max_length=100)

    affiliate_universe = models.BigIntegerField()
    affiliate_with_sale = models.BigIntegerField()
    active_rate = models.FloatField(null=True, blank=True)

    affiliate_gmv = models.DecimalField(max_digits=20, decimal_places=2)
    affiliate_commissions = models.DecimalField(max_digits=20, decimal_places=2)
    cps = models.FloatField(null=True, blank=True)
    roi = models.FloatField(null=True, blank=True)

    affiliate_orders = models.BigIntegerField()
    items_sold = models.BigIntegerField()
    total_buyers = models.BigIntegerField()

    # TikTok-specific content & showcase metrics
    affiliate_live_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_video_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_other_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_livestreams = models.BigIntegerField(null=True, blank=True)
    affiliate_videos = models.BigIntegerField(null=True, blank=True)
    affiliate_products_sold = models.BigIntegerField(null=True, blank=True)
    affiliate_product_showcase = models.BigIntegerField(null=True, blank=True)
    est_flat_fee = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)

    # TikTok-specific funnel, collab & refund metrics
    product_impressions = models.BigIntegerField(null=True, blank=True)
    ctr = models.FloatField(null=True, blank=True)
    target_collab_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    target_collab_commissions = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    open_collab_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    open_collab_commissions = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    refunded_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    items_refunded = models.BigIntegerField(null=True, blank=True)

    # Shopee-specific traffic & acquisition metrics
    clicks = models.BigIntegerField(null=True, blank=True)
    new_buyers = models.BigIntegerField(null=True, blank=True)

    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "affiliate_creator_daily_performance"
        ordering = ["-report_date", "brand", "platform"]

    def __str__(self) -> str:
        return f"{self.report_date} | {self.brand} | {self.platform}"


class AffiliateCreatorDetailPerformance(models.Model):
    """
    Unmanaged model mapped to `affiliate_creator_detail_performance` (~5.5M rows).
    Composite natural PK in PostgreSQL: (report_date, brand, platform, creator_key).
    For TikTok rows, `affiliate_id` and `affiliate_name` are NULL — `creator_key` is the unified handle/ID.
    Always query with `(brand, report_date)` / partial index `affiliate_gmv > 0` / `(platform, creator_key)`.
    DO NOT create or run migrations for this model.
    """

    report_date = models.DateField(primary_key=True)
    brand = models.CharField(max_length=255)
    platform = models.CharField(max_length=100)
    creator_key = models.CharField(max_length=255)

    affiliate_id = models.CharField(max_length=255, null=True, blank=True)
    affiliate_name = models.CharField(max_length=255, null=True, blank=True)

    affiliate_gmv = models.DecimalField(max_digits=20, decimal_places=2)
    affiliate_commissions = models.DecimalField(max_digits=20, decimal_places=2)
    cps = models.FloatField(null=True, blank=True)
    roi = models.FloatField(null=True, blank=True)

    affiliate_orders = models.BigIntegerField()
    items_sold = models.BigIntegerField()
    total_buyers = models.BigIntegerField()

    affiliate_live_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_video_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_other_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    affiliate_livestreams = models.BigIntegerField(null=True, blank=True)
    affiliate_videos = models.BigIntegerField(null=True, blank=True)
    affiliate_products_sold = models.BigIntegerField(null=True, blank=True)
    affiliate_product_showcase = models.BigIntegerField(null=True, blank=True)
    est_flat_fee = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    avg_order_value = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)

    product_impressions = models.BigIntegerField(null=True, blank=True)
    ctr = models.FloatField(null=True, blank=True)
    target_collab_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    target_collab_commissions = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    open_collab_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    open_collab_commissions = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    refunded_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    items_refunded = models.BigIntegerField(null=True, blank=True)

    affiliate_followers = models.BigIntegerField(null=True, blank=True)
    clicks = models.BigIntegerField(null=True, blank=True)
    new_buyers = models.BigIntegerField(null=True, blank=True)

    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "affiliate_creator_detail_performance"
        ordering = ["-report_date", "-affiliate_gmv"]

    def __str__(self) -> str:
        return f"{self.report_date} | {self.brand} | {self.platform} | {self.creator_key}"
