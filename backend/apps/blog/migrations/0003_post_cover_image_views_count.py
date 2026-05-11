# Generated for the blog platform coursework project.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0002_comment_parent_commentlike"),
    ]

    operations = [
        migrations.AddField(
            model_name="post",
            name="cover_image",
            field=models.ImageField(blank=True, null=True, upload_to="post_covers/", verbose_name="Загруженная обложка"),
        ),
        migrations.AddField(
            model_name="post",
            name="views_count",
            field=models.PositiveIntegerField(default=0, verbose_name="Количество просмотров"),
        ),
    ]

