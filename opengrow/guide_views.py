from django.shortcuts import get_object_or_404, render

from .guides import render_markdown
from .models import GardeningGuide


def guide_list(request):
    guides = GardeningGuide.objects.all().order_by("key")
    return render(request, "guides.html", {"guides": guides})


def guide_detail(request, key):
    guide = get_object_or_404(GardeningGuide, key=key)
    return render(request, "guide.html", {"guide": guide, "body": render_markdown(guide.markdown)})
