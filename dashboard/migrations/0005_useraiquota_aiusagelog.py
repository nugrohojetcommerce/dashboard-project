from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('dashboard', '0004_useractivitylog'),
    ]

    operations = [
        migrations.CreateModel(
            name='UserAIQuota',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ai_enabled', models.BooleanField(default=True, help_text='Nonaktifkan untuk menyembunyikan & memblokir akses AI Insight user ini.', verbose_name='AI Enabled')),
                ('is_unlimited', models.BooleanField(default=False, help_text='Bebaskan user ini dari batas harian (superuser otomatis unlimited).', verbose_name='Unlimited Quota')),
                ('daily_limit', models.PositiveIntegerField(blank=True, help_text='Kosongkan untuk pakai default global (15 call/hari). Isi angka untuk override khusus user ini.', null=True, verbose_name='Daily Call Limit Override')),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='ai_quota', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'User AI Quota',
                'verbose_name_plural': 'User AI Quotas',
            },
        ),
        migrations.CreateModel(
            name='AIUsageLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('wib_date', models.DateField(db_index=True)),
                ('scope', models.CharField(db_index=True, max_length=64)),
                ('cached', models.BooleanField(default=False)),
                ('prompt_tokens', models.PositiveIntegerField(default=0)),
                ('output_tokens', models.PositiveIntegerField(default=0)),
                ('total_tokens', models.PositiveIntegerField(default=0)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='ai_usage_logs', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'AI Usage Log',
                'verbose_name_plural': 'AI Usage Logs',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='aiusagelog',
            index=models.Index(fields=['user', 'wib_date', 'cached'], name='ai_usage_user_day_idx'),
        ),
    ]
