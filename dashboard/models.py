from django.db import models, connection
from django.db.models.functions import Cast
from django.contrib.auth.models import User

class Brand(models.Model):
    name = models.CharField(max_length=100, unique=True)
    users = models.ManyToManyField(User, through='UserBrand', related_name='brands', blank=True)
    
    def __str__(self):
        return self.name

class UserBrand(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('user', 'brand')

    def __str__(self):
        return f"{self.user.username} - {self.brand.name}"

class OrderMartDashboardBrandDF(models.Model):
    # Text / Character Fields (Menggunakan CharField atau TextField)
    brand = models.TextField(null=True, blank=True)
    brand_group = models.TextField(null=True, blank=True)
    category = models.TextField(null=True, blank=True)
    platform = models.TextField(null=True, blank=True)
    province = models.TextField(null=True, blank=True)
    shipping_company = models.TextField(null=True, blank=True)
    delivery_option = models.TextField(null=True, blank=True)
    payment_method = models.TextField(null=True, blank=True)
    cod_status = models.TextField(null=True, blank=True)
    username = models.TextField(null=True, blank=True)
    order_number = models.TextField(null=True, blank=True)
    order_status = models.TextField(null=True, blank=True)
    return_status = models.TextField(null=True, blank=True)
    product_name = models.TextField(null=True, blank=True)
    user_access = models.TextField(null=True, blank=True)
    sku_reference_no = models.TextField(null=True, blank=True)
    parent_sku_no = models.TextField(null=True, blank=True)
    campaign_name = models.TextField(null=True, blank=True)
    campaign_type = models.TextField(null=True, blank=True)
    payment_type = models.TextField(null=True, blank=True)
    extracted_sku = models.TextField(null=True, blank=True)
    product_name_margins = models.TextField(null=True, blank=True)
    product_type_alt = models.TextField(db_column='Product_Type', null=True, blank=True) # Pakai db_column karena CamelCase
    sku = models.TextField(null=True, blank=True)
    sub_brand = models.TextField(null=True, blank=True)
    rrp = models.TextField(null=True, blank=True)
    sku_match = models.TextField(null=True, blank=True)
    date_update = models.TextField(null=True, blank=True)

    # Date & Timestamp Fields
    # Jika tabel lu gak punya primary key 'id', kita pasang primary_key=True di filter_date atau date 
    # agar Django tidak komplain. Di sini gua asumsikan filter_date aman jadi jangkar primary key.
    filter_date = models.DateField(null=True,blank=True)
    key_id = models.SmallIntegerField(primary_key=True) 
    date = models.DateField(null=True, blank=True)
    first_transaction = models.DateTimeField(null=True, blank=True)
    prev_transaction = models.DateTimeField(null=True, blank=True)

    # BigInt Fields (Cocok untuk nominal uang besar / IDR di Postgres)
    rsp = models.BigIntegerField(null=True, blank=True)
    selling_price = models.BigIntegerField(null=True, blank=True)
    quantity = models.BigIntegerField(null=True, blank=True)
    is_nmv = models.BigIntegerField(null=True, blank=True) # Karena di data lu bigint, bukan boolean
    voucher_paid_by_seller = models.BigIntegerField(null=True, blank=True)
    voucher_paid = models.BigIntegerField(null=True, blank=True)
    rbp = models.BigIntegerField(null=True, blank=True)
    rsp_jetcom = models.BigIntegerField(null=True, blank=True)
    nmv = models.BigIntegerField(null=True, blank=True)
    gmv = models.BigIntegerField(null=True, blank=True)

    # Integer Fields
    is_new_buyer = models.IntegerField(null=True, blank=True)
    is_new_buyer_in_year = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'order_mart_dashboard_brand_df' # Nama tabel asli di PostgreSQL
    

class OrderMartUnionDWSDF(models.Model):
    key_id = models.SmallIntegerField(primary_key=True)
    # Text Fields
    brand = models.TextField(null=True, blank=True)
    platform = models.TextField(null=True, blank=True)
    category = models.TextField(null=True, blank=True)
    brand_group = models.TextField(null=True, blank=True)
    # dateMonth = models.TextField(db_column='dateMonth', null=True, blank=True) # Pakai db_column karena camelCase
    user_access = models.TextField(null=True, blank=True)

    # Date & Timestamp Fields
    # Dijadikan primary_key agar Django tidak error karena tabel tidak punya kolom 'id'
    # date_column = models.DateTimeField(primary_key=True) 
    date_time = models.DateTimeField(null=True, blank=True)
    # date = models.GeneratedField(
    #         expression=Cast('date_time', output_field=models.DateField()),
    #         output_field=models.DateField(),
    #         db_persist=True,
    #     )
    # date = models.DateField(null=True, blank=True)

    # BigInt Fields (int8)
    gmv = models.BigIntegerField(null=True, blank=True)
    gross_order_qty = models.BigIntegerField(null=True, blank=True)
    gross_sales_qty = models.BigIntegerField(null=True, blank=True)
    nmv = models.BigIntegerField(null=True, blank=True)
    net_order_qty = models.BigIntegerField(null=True, blank=True)
    net_sales_qty = models.BigIntegerField(null=True, blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'postgre_order_mart_union_dws_df' # Nama tabel asli di PostgreSQL

class TargetData(models.Model):

    Order_Date = models.IntegerField(null=True, blank=True)
    Category = models.TextField(null=True,blank=True)
    Brand_Group = models.TextField(null=True,blank=True)
    Target = models.BigIntegerField(null=True,blank=True)
    Year = models.IntegerField(null=True,blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'postgre_others_target' # Nama tabel asli di PostgreSQL


class AdsMart(models.Model):

    key_id = models.IntegerField(primary_key=True)
    platform = models.TextField(null=True,blank=True)
    date = models.DateTimeField(null=True,blank=True)
    brand = models.TextField(null=True,blank=True)
    category = models.TextField(null=True,blank=True)
    brand_group = models.TextField(null=True,blank=True)
    group_name = models.TextField(null=True,blank=True)
    status = models.TextField(null=True,blank=True)
    ads_id = models.TextField(null=True,blank=True)
    ads_type = models.TextField(null=True,blank=True)
    impression = models.IntegerField(null=True,blank=True)
    clicks = models.IntegerField(null=True,blank=True)
    conversions = models.IntegerField(null=True,blank=True)
    item_sold = models.IntegerField(null=True,blank=True)
    gmv = models.IntegerField(null=True,blank=True)
    direct_gmv = models.IntegerField(null=True,blank=True)
    expense = models.IntegerField(null=True,blank=True)
    product_name = models.TextField(null=True,blank=True)
    roas = models.DecimalField(max_digits=8,decimal_places=2,null=True,blank=True)
    ctr = models.DecimalField(max_digits=8,decimal_places=2,null=True,blank=True)
    index_level_0 = models.BigIntegerField(db_column='__index_level_0__',null=True,blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'postgre_ads_mart_dwd_df' # Nama tabel asli di PostgreSQL


class OrderMartDashboardInsight(models.Model):

    key_id = models.IntegerField(primary_key=True)

    platform = models.TextField(null=True,blank=True)
    brand = models.TextField(null=True,blank=True)
    category = models.TextField(null=True,blank=True)
    brand_group = models.TextField(null=True,blank=True)

    date_time = models.DateField(null=True,blank=True)

    gmv = models.IntegerField(null=True,blank=True)
    gross_order_qty = models.IntegerField(null=True,blank=True)
    gross_sales_qty = models.IntegerField(null=True,blank=True)
    nmv = models.IntegerField(null=True,blank=True)
    net_order_qty = models.IntegerField(null=True,blank=True)
    net_sales_qty = models.IntegerField(null=True,blank=True)
    page_views = models.IntegerField(null=True,blank=True)
    visitors = models.IntegerField(null=True,blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'postgre_order_mart_dashboard_insights_df' # Nama tabel asli di PostgreSQL


class ProductInsight(models.Model):

    key_id = models.IntegerField(primary_key=True)
    
    platform = models.TextField(null=True,blank=True)
    date = models.DateField(null=True,blank=True)
    brand = models.TextField(null=True,blank=True)
    category = models.TextField(null=True,blank=True)
    brand_group = models.TextField(null=True,blank=True)
    product_id = models.TextField(null=True,blank=True)
    product_name = models.TextField(null=True,blank=True)
    parent_sku = models.TextField(null=True,blank=True)

    product_visitors = models.IntegerField(null=True,blank=True)
    product_page_views = models.IntegerField(null=True,blank=True)
    product_bounce_visitors = models.IntegerField(null=True,blank=True)
    product_bounce_rate = models.IntegerField(null=True,blank=True)
    add_to_cart_units = models.IntegerField(null=True,blank=True)

    class Meta:
        managed = False  # WAJIB: Biar Django ga bikin file migrasi/ngubah isi database asli
        db_table = 'postgre_product_insight_mart_dwd_df' # Nama tabel asli di PostgreSQL


class UserActivityLog(models.Model):
    username = models.CharField(max_length=150)
    url = models.TextField()
    ip_address = models.CharField(max_length=50, null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'User Activity Log'
        verbose_name_plural = 'User Activity Logs'

    def __str__(self):
        return f"{self.username} -> {self.url} [{self.timestamp}]"


class UserAIQuota(models.Model):
    """Per-user AI Insight daily quota override managed in Django Admin."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='ai_quota')
    ai_enabled = models.BooleanField(
        default=True,
        verbose_name='AI Enabled',
        help_text='Nonaktifkan untuk menyembunyikan & memblokir akses AI Insight user ini.',
    )
    is_unlimited = models.BooleanField(
        default=False,
        verbose_name='Unlimited Quota',
        help_text='Bebaskan user ini dari batas harian (superuser otomatis unlimited).',
    )
    daily_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Daily Call Limit Override',
        help_text='Kosongkan untuk pakai default global (15 call/hari). Isi angka untuk override khusus user ini.',
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User AI Quota'
        verbose_name_plural = 'User AI Quotas'

    def __str__(self):
        if not self.ai_enabled:
            return f"{self.user.username} (AI Disabled)"
        if self.is_unlimited or self.user.is_superuser:
            return f"{self.user.username} (Unlimited)"
        lim = self.daily_limit if self.daily_limit is not None else 15
        return f"{self.user.username} ({lim} calls/day)"


class AIUsageLog(models.Model):
    """Persistent log of AI Insight calls per WIB day (resets 00:00 WIB)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_usage_logs')
    wib_date = models.DateField(db_index=True)
    scope = models.CharField(max_length=64, db_index=True)
    cached = models.BooleanField(default=False)
    prompt_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    total_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'AI Usage Log'
        verbose_name_plural = 'AI Usage Logs'
        indexes = [
            models.Index(fields=['user', 'wib_date', 'cached'], name='ai_usage_user_day_idx'),
        ]

    def __str__(self):
        tag = 'cached' if self.cached else 'live'
        return f"{self.user.username} | {self.scope} | {self.wib_date} ({tag})"


