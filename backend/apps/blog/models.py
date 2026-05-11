from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class TimestampedModel(models.Model):
    created_at = models.DateTimeField("Дата создания", auto_now_add=True)
    updated_at = models.DateTimeField("Дата обновления", auto_now=True)

    class Meta:
        abstract = True


class Category(TimestampedModel):
    title = models.CharField("Название", max_length=120, unique=True)
    slug = models.SlugField("URL-идентификатор", max_length=140, unique=True, blank=True)
    description = models.TextField("Описание", blank=True)

    class Meta:
        ordering = ("title",)
        verbose_name = "Категория"
        verbose_name_plural = "Категории"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Tag(TimestampedModel):
    title = models.CharField("Название", max_length=80, unique=True)
    slug = models.SlugField("URL-идентификатор", max_length=100, unique=True, blank=True)

    class Meta:
        ordering = ("title",)
        verbose_name = "Тег"
        verbose_name_plural = "Теги"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Tag, self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Post(TimestampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        PUBLISHED = "published", "Опубликовано"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="Автор",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        related_name="posts",
        null=True,
        blank=True,
        verbose_name="Категория",
    )
    tags = models.ManyToManyField(Tag, related_name="posts", blank=True, verbose_name="Теги")
    title = models.CharField("Заголовок", max_length=220)
    slug = models.SlugField("URL-идентификатор", max_length=240, unique=True, blank=True)
    excerpt = models.CharField("Краткое описание", max_length=300, blank=True)
    content = models.TextField("Текст публикации")
    cover_url = models.URLField("Ссылка на обложку", blank=True)
    cover_image = models.ImageField("Загруженная обложка", upload_to="post_covers/", blank=True, null=True)
    status = models.CharField("Статус", max_length=20, choices=Status.choices, default=Status.DRAFT)
    published_at = models.DateTimeField("Дата публикации", null=True, blank=True)
    views_count = models.PositiveIntegerField("Количество просмотров", default=0)

    class Meta:
        ordering = ("-published_at", "-created_at")
        verbose_name = "Публикация"
        verbose_name_plural = "Публикации"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Post, self.title)
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
        if self.status == self.Status.DRAFT:
            self.published_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Comment(TimestampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments", verbose_name="Публикация")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="Автор",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        related_name="replies",
        null=True,
        blank=True,
        verbose_name="Родительский комментарий",
    )
    text = models.TextField("Комментарий")
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        ordering = ("created_at",)
        verbose_name = "Комментарий"
        verbose_name_plural = "Комментарии"

    def __str__(self):
        return f"{self.author} -> {self.post}"


class CommentLike(TimestampedModel):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name="comment_likes", verbose_name="Комментарий")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comment_likes")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("comment", "user"), name="unique_comment_like"),
        ]
        verbose_name = "Лайк комментария"
        verbose_name_plural = "Лайки комментариев"

    def __str__(self):
        return f"{self.user} likes comment {self.comment_id}"


class Like(TimestampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes", verbose_name="Публикация")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("post", "user"), name="unique_post_like"),
        ]
        verbose_name = "Лайк"
        verbose_name_plural = "Лайки"

    def __str__(self):
        return f"{self.user} likes {self.post}"


class Favorite(TimestampedModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="favorites", verbose_name="Публикация")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("post", "user"), name="unique_post_favorite"),
        ]
        verbose_name = "Избранное"
        verbose_name_plural = "Избранное"

    def __str__(self):
        return f"{self.user} saved {self.post}"


def unique_slug(model, value):
    base_slug = slugify(value, allow_unicode=True) or "item"
    slug = base_slug
    counter = 1
    while model.objects.filter(slug=slug).exists():
        counter += 1
        slug = f"{base_slug}-{counter}"
    return slug
