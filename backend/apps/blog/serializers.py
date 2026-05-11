from rest_framework import serializers

from .models import Category, Comment, CommentLike, Favorite, Like, Post, Tag


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "title", "slug", "description", "created_at")
        read_only_fields = ("id", "slug", "created_at")


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "title", "slug", "created_at")
        read_only_fields = ("id", "slug", "created_at")


class AuthorSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    bio = serializers.CharField(required=False)
    avatar_url = serializers.CharField(required=False)


class CommentSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    post_id = serializers.PrimaryKeyRelatedField(
        queryset=Post.objects.all(),
        source="post",
        write_only=True,
    )
    parent_id = serializers.PrimaryKeyRelatedField(
        queryset=Comment.objects.filter(is_active=True),
        source="parent",
        write_only=True,
        required=False,
        allow_null=True,
    )
    replies = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = (
            "id",
            "post_id",
            "parent_id",
            "author",
            "text",
            "is_active",
            "created_at",
            "updated_at",
            "likes_count",
            "is_liked",
            "replies",
        )
        read_only_fields = ("id", "author", "is_active", "created_at", "updated_at", "likes_count", "is_liked", "replies")

    def validate(self, attrs):
        post = attrs.get("post")
        parent = attrs.get("parent")
        if post and parent and parent.post_id != post.id:
            raise serializers.ValidationError({"parent_id": "Нельзя ответить на комментарий из другой публикации."})
        return attrs

    def get_replies(self, obj):
        replies = obj.replies.filter(is_active=True).select_related("author").order_by("created_at")
        return CommentSerializer(replies, many=True, context=self.context).data

    def get_likes_count(self, obj):
        return obj.comment_likes.count()

    def get_is_liked(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return CommentLike.objects.filter(comment=obj, user=request.user).exists()


class PostListSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    comments_count = serializers.IntegerField(read_only=True)
    likes_count = serializers.IntegerField(read_only=True)
    cover_image_url = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()
    is_favorite = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = (
            "id",
            "author",
            "category",
            "tags",
            "title",
            "slug",
            "excerpt",
            "cover_url",
            "cover_image_url",
            "status",
            "published_at",
            "created_at",
            "views_count",
            "comments_count",
            "likes_count",
            "is_liked",
            "is_favorite",
        )

    def get_cover_image_url(self, obj):
        if not obj.cover_image:
            return ""
        request = self.context.get("request")
        url = obj.cover_image.url
        return request.build_absolute_uri(url) if request else url

    def get_is_liked(self, obj):
        user = self.context["request"].user
        return user.is_authenticated and Like.objects.filter(post=obj, user=user).exists()

    def get_is_favorite(self, obj):
        user = self.context["request"].user
        return user.is_authenticated and Favorite.objects.filter(post=obj, user=user).exists()


class PostDetailSerializer(PostListSerializer):
    comments = serializers.SerializerMethodField()

    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + ("content", "comments")

    def get_comments(self, obj):
        comments = obj.comments.filter(is_active=True, parent__isnull=True).select_related("author")
        return CommentSerializer(comments, many=True, context=self.context).data


class PostWriteSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        required=False,
        allow_null=True,
    )
    tag_ids = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        source="tags",
        many=True,
        required=False,
    )

    class Meta:
        model = Post
        fields = (
            "id",
            "category_id",
            "tag_ids",
            "title",
            "slug",
            "excerpt",
            "content",
            "cover_url",
            "cover_image",
            "status",
            "published_at",
            "created_at",
            "updated_at",
            "views_count",
        )
        read_only_fields = ("id", "slug", "published_at", "created_at", "updated_at", "views_count")

    def create(self, validated_data):
        tags = validated_data.pop("tags", [])
        post = Post.objects.create(**validated_data)
        post.tags.set(tags)
        return post

    def update(self, instance, validated_data):
        tags = validated_data.pop("tags", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if tags is not None:
            instance.tags.set(tags)
        return instance
