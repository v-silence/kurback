from django.contrib import admin

from .models import Category, Comment, CommentLike, Favorite, Like, Post, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "created_at")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title",)


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "created_at")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title",)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "status", "views_count", "published_at", "created_at")
    list_filter = ("status", "category", "tags")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "content", "author__username")
    autocomplete_fields = ("author", "category", "tags")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("post", "author", "parent", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("text", "author__username", "post__title")
    autocomplete_fields = ("post", "author", "parent")


admin.site.register(Like)
admin.site.register(Favorite)
admin.site.register(CommentLike)
