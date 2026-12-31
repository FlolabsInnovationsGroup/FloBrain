"""The owner's spaces (areas of life): list for the review screen, rename for all their memories."""
from rest_framework.response import Response

from universal_memory.api.serializers.candidates import SpaceRenameSerializer, SpaceSerializer
from universal_memory.api.views.candidates import _CandidateView
from universal_memory.services import authz, categories


class SpaceListView(_CandidateView):
    required_scope = {"GET": authz.READ}

    def get(self, request, org_id=None):
        return Response({"results": SpaceSerializer(categories.list_spaces(self.ctx), many=True).data})


class SpaceDetailView(_CandidateView):
    required_scope = {"PATCH": authz.ADMIN}

    def patch(self, request, category_id, org_id=None):
        changes = self.body(SpaceRenameSerializer)
        categories.rename(self.ctx, category_id, **changes)
        space = categories.list_spaces(self.ctx).get(id=category_id)
        return Response(SpaceSerializer(space).data)
