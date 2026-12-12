import json
from io import BytesIO

from django import forms
from PIL import Image, ImageOps, UnidentifiedImageError
from django.utils import timezone

from .models import (CommunityMethod, CompostApplication, CompostBatch, Crop, Feedback, GrowingCycle, GrowingSite,
                     Method, Source, Trial)
from .protocols import EDITABLE, FIELD_LABELS


class PersonalForm(forms.Form):
    title = forms.CharField(label="方法名称", max_length=255)
    crop = forms.ModelChoiceField(label="作物", queryset=Crop.objects.order_by("name"))
    region = forms.CharField(label="省级地区", max_length=120, required=False)
    description = forms.CharField(label="适用条件", max_length=2000, required=False, widget=forms.Textarea(attrs={"rows": 2}))
    notes = forms.CharField(label="这次修订说明", max_length=2000, required=False, widget=forms.Textarea(attrs={"rows": 2}))
    public = forms.BooleanField(label="共享我的种植法", required=False)
    copy_allowed = forms.BooleanField(label="允许其他人复制和修改我的种植法", required=False)
    data = forms.JSONField(label="OGP 参数和步骤", required=False, widget=forms.Textarea(attrs={"rows": 12, "spellcheck": "false"}),
                           help_text="可在这里编辑各组参数。未记录的值填写 null。")


class SupplementForm(forms.Form):
    field = forms.ChoiceField(label="补充字段")
    value = forms.JSONField(label="修改后的值（JSON）", widget=forms.Textarea(attrs={"rows": 4}),
                            help_text='文字用双引号包裹。范围和时间窗口沿用上方参数的结构。')
    reason = forms.CharField(label="补充原因与参考资料", max_length=4000, widget=forms.Textarea(attrs={"rows": 4}))

    def __init__(self, *args, base, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["field"].choices = [
            (f"{section}.{key}", FIELD_LABELS.get(key, key)) for section in EDITABLE[:-1]
            for key in base.document[section] if key not in {"latitude", "longitude"}
        ]


class ReviewForm(forms.Form):
    decision = forms.ChoiceField(label="审核决定", choices=[("accept", "采纳"), ("decline", "驳回")])
    note = forms.CharField(label="审核意见", max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))
    source = forms.ModelChoiceField(label="原文资料", queryset=Source.objects.exclude(kind="portal"), required=False)
    locator = forms.CharField(label="原文章节 / 页码", max_length=170, required=False)


class IntakeForm(forms.Form):
    source = forms.ModelChoiceField(label="来源索引", queryset=Source.objects.exclude(kind="portal"))
    file = forms.FileField(label="可合法处理的原文")
    authorized = forms.BooleanField(label="我有权保存并处理这份资料")


class StructuredForm(forms.Form):
    crop = forms.ModelChoiceField(label="作物", queryset=Crop.objects.order_by("name"))
    method = forms.ModelChoiceField(label="种植方法", queryset=Method.objects.filter(pk="scientific"))
    title = forms.CharField(label="协议标题", max_length=255)
    document = forms.JSONField(label="OGP 结构化内容", widget=forms.Textarea(attrs={"rows": 16, "spellcheck": "false"}))
    evidence = forms.JSONField(label="字段级证据", widget=forms.Textarea(attrs={"rows": 6, "spellcheck": "false"}),
        help_text='JSON 数组。每条包含 field、source_id、locator，可以附 note。')
    publish = forms.BooleanField(label="确认已完成农业专业审核并发布", required=False)

    def clean_evidence(self):
        items = self.cleaned_data["evidence"]
        if not isinstance(items, list) or not items:
            raise forms.ValidationError("请填写至少一条有效证据。")
        result = []
        for item in items:
            if not isinstance(item, dict) or any(not isinstance(item.get(k), str) or not item[k].strip()
                                                 for k in ("field", "source_id", "locator")):
                raise forms.ValidationError("每条证据必须包含字段路径、来源标识与原文定位。")
            source = Source.objects.filter(pk=item["source_id"]).exclude(kind="portal").first()
            note = item.get("note", "")
            if (not source or len(item["field"]) > 170 or len(item["locator"]) > 170
                    or not isinstance(note, str) or len(note) > 2000):
                raise forms.ValidationError("来源标识或证据内容无效。")
            result.append((source, item["field"], item["locator"], note))
        return result


class ObservationPhotoField(forms.FileField):
    def __init__(self):
        super().__init__(
            label="照片（选填）", required=False,
            help_text="可上传一张 JPEG 或 PNG，最大 5 MB。照片仅本人可见。",
            widget=forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png"}),
        )

    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not upload:
            return None
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("照片不能大于 5 MB。")
        try:
            with Image.open(upload, formats=("JPEG", "PNG")) as source:
                if source.width * source.height > 20_000_000:
                    raise forms.ValidationError("照片尺寸过大，请缩小后上传。")
                source.thumbnail((1600, 1600))
                corrected = ImageOps.exif_transpose(source).convert("RGB")
                # Copy only pixel data so that the output carries no original metadata.
                image = Image.new("RGB", corrected.size)
                image.paste(corrected)
                output = BytesIO()
                image.save(output, format="JPEG", quality=85)
                return output.getvalue()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
            raise forms.ValidationError("无法读取照片，请上传有效的 JPEG 或 PNG。") from error


class TrialForm(forms.ModelForm):
    observation_items = forms.MultipleChoiceField(
        label="观察到了什么", choices=Trial.ObservationItem.choices,
        required=False, widget=forms.CheckboxSelectMultiple,
    )
    photo = ObservationPhotoField()

    class Meta:
        model = Trial
        fields = ["date", "observation_items", "observation", "photo", "outcome"]
        labels = {"date": "记录日期", "outcome": "种植结果", "observation": "补充文字（选填）"}
        widgets = {"date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
                   "observation": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["outcome"].required = False

    def clean_outcome(self):
        return self.cleaned_data["outcome"] or Trial.Outcome.ONGOING

    def clean(self):
        values = super().clean()
        if not self.errors and not (
            values.get("observation_items") or values.get("observation") or values.get("photo") or
            values.get("outcome") != Trial.Outcome.ONGOING
        ):
            raise forms.ValidationError("请勾选观察项，或补充文字、照片或种植结果。")
        return values

class WorseningDetailForm(forms.Form):
    observation_items = forms.MultipleChoiceField(
        label="现在出现的异常", required=False, widget=forms.CheckboxSelectMultiple,
        choices=[(Trial.ObservationItem.WILTING, Trial.ObservationItem.WILTING.label),
                 (Trial.ObservationItem.LEAF_DAMAGE, Trial.ObservationItem.LEAF_DAMAGE.label)],
    )
    notes = forms.CharField(
        label="新症状（选填）", required=False, max_length=2000, widget=forms.Textarea(attrs={"rows": 4}),
        help_text="例如斑点扩到新叶，或早晚都萎蔫。",
    )
    photo = ObservationPhotoField()

    def clean(self):
        values = super().clean()
        if not self.errors and not (values.get("observation_items") or values.get("notes") or values.get("photo")):
            raise forms.ValidationError("请勾选或描述新症状，或者上传一张新照片。")
        return values


class CommunityHelpForm(forms.Form):
    question = forms.CharField(
        label="要公开的求助内容", max_length=2000, widget=forms.Textarea(attrs={"rows": 5}),
    )


class CommunityHelpReplyForm(forms.Form):
    message = forms.CharField(
        label="公开回复", max_length=2000, widget=forms.Textarea(attrs={"rows": 3}),
    )


class CommunityHelpResolutionForm(forms.Form):
    resolution_note = forms.CharField(
        label="最后怎么解决的（选填）", required=False, max_length=2000,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="可以写用了什么办法、后来有什么变化。保存后，社区可以看到这段文字。",
    )


class CompostBatchForm(forms.ModelForm):
    class Meta:
        model = CompostBatch
        fields = ["site", "method", "status", "started_on", "ended_on", "materials", "green_kg", "brown_kg",
                  "water_liters", "turned_count", "last_turned_on", "max_temp_c", "finished_weight_kg",
                  "maturity_note", "notes"]
        widgets = {
            "started_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "ended_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "last_turned_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "materials": forms.Textarea(attrs={"rows": 3}),
            "maturity_note": forms.Textarea(attrs={"rows": 3}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        if owner is not None:
            self.fields["site"].queryset = GrowingSite.objects.filter(owner=owner).order_by("name")


class CompostApplicationForm(forms.ModelForm):
    class Meta:
        model = CompostApplication
        fields = ["site", "cycle", "applied_on", "amount_kg", "area_m2", "notes"]
        labels = {"site": "用到哪个地块", "cycle": "关联种植周期（可选）", "applied_on": "施用日期",
                  "amount_kg": "实际用量（kg）", "area_m2": "施用面积（㎡）", "notes": "备注"}
        widgets = {
            "applied_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, owner=None, batch=None, **kwargs):
        super().__init__(*args, **kwargs)
        if owner is not None:
            self.fields["site"].queryset = GrowingSite.objects.filter(owner=owner).order_by("name")
            self.fields["cycle"].queryset = GrowingCycle.objects.filter(site__owner=owner).select_related(
                "site", "version__protocol__crop").order_by("-started_on")
            if batch is not None:
                self.fields["site"].initial = batch.site_id

    def clean(self):
        values = super().clean()
        site = values.get("site")
        cycle = values.get("cycle")
        if not site and not cycle:
            raise forms.ValidationError("请选择施用的地块，或关联一个种植周期。")
        if site and cycle and cycle.site_id != site.pk:
            raise forms.ValidationError("关联种植周期属于另一个地块，请统一地块或周期。")
        if cycle and not site:
            values["site"] = cycle.site
        return values


class CommunityMethodForm(forms.ModelForm):
    months = forms.MultipleChoiceField(
        label="适用月份", required=False,
        choices=[(str(n), f"{n} 月") for n in range(1, 13)],
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = CommunityMethod
        fields = ["crop", "title", "summary", "region", "environment", "materials", "steps", "risks", "source_note", "visibility"]
        widgets = {
            "summary": forms.Textarea(attrs={"rows": 2}),
            "materials": forms.Textarea(attrs={"rows": 3}),
            "steps": forms.Textarea(attrs={"rows": 8}),
            "risks": forms.Textarea(attrs={"rows": 3}),
            "source_note": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["crop"].queryset = Crop.objects.order_by("name")
        if self.instance and self.instance.pk:
            self.initial["months"] = [str(month) for month in (self.instance.months or [])]

    def clean_months(self):
        return sorted(int(month) for month in self.cleaned_data["months"])

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.months = self.cleaned_data.get("months", [])
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class DiaryPhotoField(ObservationPhotoField):
    def __init__(self):
        super().__init__()
        self.label = "记录照片（选填）"
        self.help_text = "可上传一张 JPEG 或 PNG，最大 5 MB；公开到知识共创后其他人可见。"


class GardenDiaryForm(forms.ModelForm):
    photo = DiaryPhotoField()
    publish = forms.BooleanField(label="公开到知识共创", required=False, initial=False,
                                 help_text="默认仅自己可见；勾选后记录会出现在知识共创页。")

    class Meta:
        from .models import GardenDiary
        model = GardenDiary
        fields = ["planted_on", "notes"]
        labels = {"planted_on": "什么时候种的", "notes": "这一茬的记录"}
        widgets = {
            "planted_on": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 4, "placeholder": "例如：今天播种/定植，用了多少堆肥，天气如何……"}),
        }

    def clean_planted_on(self):
        value = self.cleaned_data["planted_on"]
        if value > timezone.localdate():
            raise forms.ValidationError("这里记录实际种植日期；未来日期请留在计划日历里。")
        return value

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.visibility = "public" if self.cleaned_data.get("publish") else "private"
        if commit:
            instance.save()
        return instance


class DiaryEntryForm(forms.Form):
    notes = forms.CharField(label="这一步记录了什么", required=False,
                            widget=forms.Textarea(attrs={"rows": 3, "placeholder": "例如：今天追肥，用了成熟堆肥 100g/盆；叶片颜色……"}))
    photo = DiaryPhotoField()
    publish = forms.BooleanField(label="同步上传到知识共创", required=False, initial=False,
                                 help_text="仅公开日记可用；私密日记不会公开这条记录。")

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("notes") or cleaned.get("photo")):
            raise forms.ValidationError("写一点记录或上传一张照片再保存。")
        return cleaned


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["kind", "message", "contact"]
        widgets = {
            "message": forms.Textarea(attrs={"rows": 5, "maxlength": 4000,
                                             "placeholder": "哪里不好用、哪条知识有误、你希望增加什么？"}),
            "contact": forms.TextInput(attrs={"placeholder": "选填，方便回访；不会公开"}),
        }
        labels = {"kind": "反馈类型", "message": "具体内容", "contact": "联系方式（选填）"}

    def clean_message(self):
        value = (self.cleaned_data.get("message") or "").strip()
        if len(value) < 5:
            raise forms.ValidationError("请至少写 5 个字，方便我们定位问题。")
        return value


class KeepAccountForm(forms.Form):
    """Turn the current guest session into a normal login without losing records."""
    username = forms.CharField(
        label="用户名", max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "username", "placeholder": "以后用来登录"}))
    password1 = forms.CharField(
        label="设置密码", min_length=8,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(
        label="再输一次", min_length=8,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_username(self):
        value = (self.cleaned_data.get("username") or "").strip()
        if len(value) < 3:
            raise forms.ValidationError("用户名至少 3 个字符。")
        from django.contrib.auth.validators import UnicodeUsernameValidator
        try:
            UnicodeUsernameValidator()(value)
        except forms.ValidationError as error:
            raise forms.ValidationError(error.messages) from error
        from django.contrib.auth import get_user_model
        if get_user_model().objects.exclude(pk=getattr(self.user, "pk", None)).filter(username=value).exists():
            raise forms.ValidationError("这个用户名已经被占用，换一个。")
        return value

    def clean(self):
        cleaned = super().clean()
        one, two = cleaned.get("password1"), cleaned.get("password2")
        if one and two and one != two:
            self.add_error("password2", "两次密码不一致。")
        if one:
            from django.contrib.auth.password_validation import validate_password
            try:
                validate_password(one, self.user)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned
