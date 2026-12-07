from django.db import models


class VideoDailyPerformance(models.Model):
    """
    Unmanaged read-only model mapped to PostgreSQL table `video_daily_performance`.
    Stores daily aggregated short-video performance across TikTok and Shopee.
    """

    id = models.BigAutoField(primary_key=True)
    report_date = models.DateField()
    brand = models.CharField(max_length=255)
    platform = models.CharField(max_length=100)
    channel_type = models.CharField(max_length=100, default="Official")

    # Core cross-platform sales & engagement metrics
    video_gmv = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    video_sku_orders = models.BigIntegerField(default=0)
    video_items_sold = models.BigIntegerField(default=0)
    unique_customers = models.BigIntegerField(default=0)
    gpm = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)

    views = models.BigIntegerField(default=0)
    likes = models.BigIntegerField(default=0)
    comments = models.BigIntegerField(default=0)
    shares = models.BigIntegerField(default=0)
    new_followers = models.BigIntegerField(default=0)
    video_with_sales = models.BigIntegerField(default=0)

    # Rate & weighted numerator columns (use weighted numerators for accurate rollups)
    ctr = models.FloatField(null=True, blank=True)
    ctor = models.FloatField(null=True, blank=True)
    finish_rate = models.FloatField(null=True, blank=True)
    weighted_ctr_num = models.FloatField(default=0)
    weighted_ctor_num = models.FloatField(default=0)
    weighted_finish_views = models.FloatField(null=True, blank=True)

    # Shopee-specific daily metrics
    placed_sales = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    placed_orders = models.BigIntegerField(null=True, blank=True)
    placed_items_sold = models.BigIntegerField(null=True, blank=True)
    placed_buyers = models.BigIntegerField(null=True, blank=True)
    placed_gpm = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    confirmed_abs = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    placed_abs = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    placed_ctor = models.FloatField(null=True, blank=True)
    add_to_cart = models.BigIntegerField(null=True, blank=True)
    effective_views = models.BigIntegerField(null=True, blank=True)
    viewers = models.BigIntegerField(null=True, blank=True)
    avg_view_duration_sec = models.FloatField(null=True, blank=True)
    weighted_view_duration_sec = models.FloatField(null=True, blank=True)
    video_with_products = models.BigIntegerField(null=True, blank=True)
    placed_video_with_sales = models.BigIntegerField(null=True, blank=True)

    # TikTok-specific daily metrics
    active_videos = models.BigIntegerField(null=True, blank=True)
    active_creators = models.BigIntegerField(null=True, blank=True)
    v_to_l_clicks = models.BigIntegerField(null=True, blank=True)
    product_impressions = models.BigIntegerField(null=True, blank=True)
    product_clicks = models.BigIntegerField(null=True, blank=True)
    video_attributed_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    video_indirect_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    shoppable_video_attributed_gmv = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)

    ingested_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "video_daily_performance"

    def __str__(self) -> str:
        return f"{self.brand} ({self.platform}/{self.channel_type}) - {self.report_date}"


class TikTokVideoCreatorPerformance(models.Model):
    """
    Unmanaged read-only model mapped to PostgreSQL table `tiktok_video_creator_performance`.
    Stores granular daily TikTok performance at (brand, channel_type, creator_id, video_id) level.
    """

    id = models.BigAutoField(primary_key=True)
    report_date = models.DateField()
    brand = models.CharField(max_length=255)
    platform = models.CharField(max_length=100, default="TikTok")
    channel_type = models.CharField(max_length=100, default="Official")

    creator_id = models.CharField(max_length=128)
    video_id = models.CharField(max_length=128)
    creator_name = models.CharField(max_length=255, null=True, blank=True)
    video_info = models.TextField(null=True, blank=True)
    time_created = models.DateTimeField(null=True, blank=True)

    product_id = models.TextField(null=True, blank=True)
    products = models.TextField(null=True, blank=True)
    linked_product_performance = models.TextField(null=True, blank=True)
    diagnosis = models.TextField(null=True, blank=True)

    views = models.BigIntegerField(default=0)
    likes = models.BigIntegerField(default=0)
    comments = models.BigIntegerField(default=0)
    shares = models.BigIntegerField(default=0)
    new_followers = models.BigIntegerField(default=0)
    v_to_l_clicks = models.BigIntegerField(default=0)
    product_impressions = models.BigIntegerField(default=0)
    product_clicks = models.BigIntegerField(default=0)
    unique_customers = models.BigIntegerField(default=0)

    attributed_sku_orders = models.BigIntegerField(default=0)
    video_sku_orders = models.BigIntegerField(default=0)
    video_indirect_sku_orders = models.BigIntegerField(default=0)
    video_attributed_items_sold = models.BigIntegerField(default=0)
    video_items_sold = models.BigIntegerField(default=0)
    video_indirect_items_sold = models.BigIntegerField(default=0)

    video_gmv = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    video_attributed_gmv = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    video_indirect_gmv = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    shoppable_video_attributed_gmv = models.DecimalField(max_digits=20, decimal_places=2, default=0)

    gpm = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    finish_rate = models.FloatField(null=True, blank=True)
    ctr = models.FloatField(null=True, blank=True)
    ctor = models.FloatField(null=True, blank=True)
    v_to_l_rate = models.FloatField(null=True, blank=True)
    weighted_finish_views = models.FloatField(null=True, blank=True)

    source_file = models.CharField(max_length=255, null=True, blank=True)
    ingested_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "tiktok_video_creator_performance"

    def __str__(self) -> str:
        return f"{self.creator_name or self.creator_id} / {self.video_id} - {self.report_date}"
