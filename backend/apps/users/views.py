from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Follow
from .serializers import AuthorProfileSerializer, RegistrationSerializer, UserSerializer


User = get_user_model()


class RegistrationView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = (permissions.AllowAny,)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user


class AuthorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuthorProfileSerializer
    lookup_field = "username"

    def get_queryset(self):
        return User.objects.filter(is_active=True).order_by("username")

    @action(detail=True, methods=("post",), permission_classes=(permissions.IsAuthenticated,))
    def follow(self, request, username=None):
        author = self.get_object()
        if author == request.user:
            return Response({"detail": "Нельзя подписаться на самого себя."}, status=status.HTTP_400_BAD_REQUEST)

        follow, created = Follow.objects.get_or_create(follower=request.user, following=author)
        if not created:
            follow.delete()

        return Response(
            {
                "is_following": created,
                "followers_count": author.follower_relationships.count(),
            }
        )
