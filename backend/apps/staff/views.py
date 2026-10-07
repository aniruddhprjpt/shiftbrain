from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasBusiness

from .models import StaffMember
from .serializers import StaffMemberSerializer, StaffPortalSerializer


class StaffMemberViewSet(viewsets.ModelViewSet):
    """Owner/manager CRUD. Always scoped to the caller's business — other tenants 404."""

    permission_classes = [HasBusiness]
    serializer_class = StaffMemberSerializer
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        qs = StaffMember.objects.filter(business_id=self.request.user.business_id)
        if self.action == "list" and self.request.query_params.get("include_inactive") != "1":
            qs = qs.filter(is_active=True)
        return qs

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "business": self.request.user.business}

    def perform_create(self, serializer):
        serializer.save(business=self.request.user.business)

    def destroy(self, request, *args, **kwargs):
        self.get_object().deactivate()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="regenerate-link")
    def regenerate_link(self, request, pk=None):
        staff = self.get_object()
        staff.regenerate_magic_token()
        return Response(self.get_serializer(staff).data)


class PortalView(APIView):
    """Base for magic-link endpoints: the token in the URL is the credential. Sets `self.staff`."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "portal"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)  # throttles run before the token lookup
        self.staff = get_object_or_404(
            StaffMember.objects.select_related("business"), magic_token=kwargs["token"], is_active=True
        )


class StaffPortalView(PortalView):
    """Resolves a magic token to the staff member's identity."""

    def get(self, request, token):
        return Response(StaffPortalSerializer(self.staff).data)
