from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CompostApplicationForm, CompostBatchForm
from .models import CompostBatch, GrowingOperation


@login_required
def batch_list(request):
    batches = request.user.compost_batches.prefetch_related("applications").select_related("site")
    rows = []
    for batch in batches:
        applied = sum((row.amount_kg for row in batch.applications.all()), start=0)
        input_kg = (batch.green_kg or 0) + (batch.brown_kg or 0)
        rows.append({"batch": batch, "applied_kg": applied, "input_kg": input_kg})
    return render(request, "compost_list.html", {"rows": rows})


@login_required
def batch_edit(request, pk=None):
    batch = get_object_or_404(CompostBatch, pk=pk, owner=request.user) if pk else CompostBatch(owner=request.user)
    form = CompostBatchForm(request.POST or None, instance=batch, owner=request.user)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, "已保存堆肥批次。")
        return redirect("compost_detail", pk=saved.pk)
    return render(request, "form.html", {"form": form, "title": "编辑堆肥批次" if pk else "新建堆肥批次",
                                         "submit": "保存批次"})


@login_required
def batch_detail(request, pk):
    batch = get_object_or_404(CompostBatch.objects.select_related("site"), pk=pk, owner=request.user)
    form = CompostApplicationForm(request.POST or None, owner=request.user, batch=batch,
                                  initial={"applied_on": batch.started_on})
    if request.method == "POST" and form.is_valid():
        application = form.save(commit=False)
        application.batch = batch
        if application.cycle and not application.site:
            application.site = application.cycle.site
        application.save()
        if application.cycle:
            operation = GrowingOperation.objects.create(
                cycle=application.cycle, practice=GrowingOperation.Practice.COMPOST,
                occurred_on=application.applied_on,
                target=application.cycle.version.protocol.crop.name,
                input_name=f"堆肥批次 #{batch.pk} · {batch.get_method_display()}",
                amount_and_unit=f"{application.amount_kg} kg",
                observation=application.notes or f"来自堆肥批次 #{batch.pk}",
            )
            application.operation = operation
            application.save(update_fields=["operation"])
        messages.success(request, "已登记这次堆肥使用，并写入种植周期的农事记录。")
        return redirect("compost_detail", pk=batch.pk)
    applications = batch.applications.select_related("site", "cycle__version__protocol__crop").order_by("-applied_on")
    applied = sum((row.amount_kg for row in applications), start=0)
    input_kg = (batch.green_kg or 0) + (batch.brown_kg or 0)
    return render(request, "compost_detail.html", {
        "batch": batch, "form": form, "applications": applications,
        "applied_kg": applied, "input_kg": input_kg,
    })


def method_match(request):
    """先选材料，再推方法；不需要登录，先服务教学。"""
    from .compost_match import (MATERIAL_GROUPS, MATERIAL_LABELS, SMELL_LABELS, SPACE_LABELS,
                                TIME_LABELS, match)
    materials = [key for key in request.GET.getlist("materials")]
    space = request.GET.get("space", "balcony")
    time = request.GET.get("time", "1month")
    smell = request.GET.get("smell", "low")
    if space not in SPACE_LABELS:
        space = "balcony"
    if time not in TIME_LABELS:
        time = "1month"
    if smell not in SMELL_LABELS:
        smell = "low"
    submitted = any(key in request.GET for key in ("materials", "space", "time", "smell"))
    result = match(materials, space, time, smell) if submitted else None
    selected_labels = [MATERIAL_LABELS.get(key, key) for key in materials]
    return render(request, "compost_match.html", {
        "groups": MATERIAL_GROUPS, "materials": materials, "selected_labels": selected_labels,
        "space": space, "time": time, "smell": smell,
        "spaces": SPACE_LABELS, "times": TIME_LABELS, "smells": SMELL_LABELS,
        "result": result, "submitted": submitted,
    })
