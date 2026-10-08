from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .permissions import HasBusiness, IsOwnerOrReadOnly
from .throttles import LoginEmailThrottle
from .serializers import BusinessSerializer, RegisterSerializer, UserSerializer


class RegisterView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = RegisterSerializer
    throttle_scope = "auth"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {"user": UserSerializer(user).data, "access": str(refresh.access_token), "refresh": str(refresh)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    throttle_scope = "auth"
    throttle_classes = [UserRateThrottle, ScopedRateThrottle, LoginEmailThrottle]


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class OnboardingView(generics.GenericAPIView):
    """Progress towards a first published rota — drives the "Getting started" checklist."""

    permission_classes = [HasBusiness]

    def get(self, request):
        from apps.availability.models import Availability
        from apps.scheduling.models import Schedule

        business = request.user.business
        schedules = Schedule.objects.filter(business=business)
        return Response(
            {
                "staff": business.staff_members.filter(is_active=True).count(),
                "shifts_set_up": business.shift_templates.exists(),
                "availability_replies": Availability.objects.filter(staff__business=business).values("staff").distinct().count(),
                "generated": schedules.exists(),
                "published": schedules.filter(status=Schedule.Status.PUBLISHED).exists(),
            }
        )


class BusinessView(generics.RetrieveUpdateAPIView):
    permission_classes = [HasBusiness, IsOwnerOrReadOnly]
    serializer_class = BusinessSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user.business
