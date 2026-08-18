from django.db import migrations, models
import uuid
class Migration(migrations.Migration):
    initial=True; dependencies=[]
    operations=[migrations.CreateModel(name="RequestRecord",fields=[
        ("id",models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True,serialize=False)),
        ("mode",models.CharField(choices=[("sync","Sync"),("async","Async")],max_length=10)),
        ("payload",models.JSONField()),("callback_url",models.URLField(blank=True,null=True)),
        ("status",models.CharField(default="queued",max_length=32)),("result",models.JSONField(blank=True,null=True)),
        ("error",models.TextField(blank=True,null=True)),("callback_attempts",models.PositiveIntegerField(default=0)),
        ("callback_status",models.CharField(blank=True,max_length=32,null=True)),("created_at",models.DateTimeField(auto_now_add=True)),
        ("started_at",models.DateTimeField(blank=True,null=True)),("completed_at",models.DateTimeField(blank=True,null=True)),
        ("callback_at",models.DateTimeField(blank=True,null=True))],options={"ordering":["-created_at"]})]
