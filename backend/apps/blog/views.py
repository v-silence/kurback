from django.db.models import Count, F, Q
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from .models import Category, Comment, CommentLike, Favorite, Like, Post, Tag
from .permissions import IsAdminOrReadOnly, IsAuthorOrReadOnly, IsOwnerOrReadOnly
from .serializers import (
    CategorySerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = (IsAdminOrReadOnly,)
    lookup_field = "slug"


class TagViewSet(viewsets.ModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = (IsAdminOrReadOnly,)
    lookup_field = "slug"


class PostViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly)
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    lookup_field = "slug"

    def get_queryset(self):
        action = getattr(self, "action", None)
        queryset = (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags", "comments__author")
            .annotate(
                comments_count=Count("comments", filter=Q(comments__is_active=True), distinct=True),
                likes_count=Count("likes", distinct=True),
            )
        )

        user = self.request.user
        if action in ("my", "drafts"):
            if not user.is_authenticated:
                return queryset.none()
            queryset = queryset.filter(author=user)
            if action == "drafts":
                queryset = queryset.filter(status=Post.Status.DRAFT)
        elif action == "following":
            if not user.is_authenticated:
                return queryset.none()
            following_ids = user.following_relationships.values_list("following_id", flat=True)
            queryset = queryset.filter(status=Post.Status.PUBLISHED, author_id__in=following_ids)
        elif action == "list":
            if self.request.query_params.get("mine") == "true" and user.is_authenticated:
                queryset = queryset.filter(author=user)
            else:
                queryset = queryset.filter(status=Post.Status.PUBLISHED)
        elif not (user.is_authenticated and user.is_staff):
            if user.is_authenticated:
                queryset = queryset.filter(Q(status=Post.Status.PUBLISHED) | Q(author=user))
            else:
                queryset = queryset.filter(status=Post.Status.PUBLISHED)

        category = self.request.query_params.get("category")
        tag = self.request.query_params.get("tag")
        search = self.request.query_params.get("search")
        status_param = self.request.query_params.get("status")
        author = self.request.query_params.get("author")

        if category:
            queryset = queryset.filter(category__slug=category)
        if tag:
            queryset = queryset.filter(tags__slug=tag)
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(excerpt__icontains=search)
                | Q(content__icontains=search)
                | Q(author__username__icontains=search)
                | Q(tags__title__icontains=search)
            )
        if author:
            queryset = queryset.filter(author__username=author)
        if status_param and user.is_authenticated and action != "drafts":
            queryset = queryset.filter(status=status_param)

        return queryset.distinct().order_by("-published_at", "-created_at")

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return PostWriteSerializer
        if self.action == "retrieve":
            return PostDetailSerializer
        return PostListSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        post = self.get_object()
        Post.objects.filter(pk=post.pk).update(views_count=F("views_count") + 1)
        post.views_count = (post.views_count or 0) + 1
        serializer = self.get_serializer(post)
        return Response(serializer.data)

    def _list_response(self, queryset):
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PostListSerializer(page, many=True, context=self.get_serializer_context())
            return self.get_paginated_response(serializer.data)
        serializer = PostListSerializer(queryset, many=True, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=False, methods=("get",), permission_classes=(permissions.IsAuthenticated,))
    def my(self, request):
        return self._list_response(self.filter_queryset(self.get_queryset()))

    @action(detail=False, methods=("get",), permission_classes=(permissions.IsAuthenticated,))
    def drafts(self, request):
        return self._list_response(self.filter_queryset(self.get_queryset()))

    @action(detail=False, methods=("get",), permission_classes=(permissions.IsAuthenticated,))
    def following(self, request):
        return self._list_response(self.filter_queryset(self.get_queryset()))

    @action(detail=True, methods=("post",), permission_classes=(permissions.IsAuthenticated, IsAuthorOrReadOnly))
    def publish(self, request, slug=None):
        post = self.get_object()
        post.status = Post.Status.PUBLISHED
        post.save(update_fields=("status", "published_at", "updated_at"))
        serializer = PostDetailSerializer(post, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=True, methods=("post",), permission_classes=(permissions.IsAuthenticated,))
    def like(self, request, slug=None):
        post = self.get_object()
        like, created = Like.objects.get_or_create(post=post, user=request.user)
        if not created:
            like.delete()
        likes_count = Like.objects.filter(post=post).count()
        return Response({"is_liked": created, "likes_count": likes_count})

    @action(detail=True, methods=("post",), permission_classes=(permissions.IsAuthenticated,))
    def favorite(self, request, slug=None):
        post = self.get_object()
        favorite, created = Favorite.objects.get_or_create(post=post, user=request.user)
        if not created:
            favorite.delete()
        return Response({"is_favorite": created})


class CommentViewSet(mixins.CreateModelMixin, mixins.DestroyModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = CommentSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly)

    def get_queryset(self):
        queryset = Comment.objects.select_related("author", "post", "parent").filter(is_active=True)
        post_slug = self.request.query_params.get("post")
        parent_id = self.request.query_params.get("parent")
        if post_slug:
            queryset = queryset.filter(post__slug=post_slug)
        if parent_id:
            queryset = queryset.filter(parent_id=parent_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def destroy(self, request, *args, **kwargs):
        comment = self.get_object()
        comment.is_active = False
        comment.save(update_fields=("is_active", "updated_at"))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=("post",), permission_classes=(permissions.IsAuthenticated,))
    def like(self, request, pk=None):
        comment = self.get_object()
        like, created = CommentLike.objects.get_or_create(comment=comment, user=request.user)
        if not created:
            like.delete()
        likes_count = CommentLike.objects.filter(comment=comment).count()
        return Response({"is_liked": created, "likes_count": likes_count})
