from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import HarvestBatch


class HarvestForm(forms.Form):
    submission = forms.UUIDField(widget=forms.HiddenInput)
    date = forms.DateField(label="实际采收日期", widget=forms.DateInput(attrs={"type": "date"}))
    variety = forms.CharField(label="品种", max_length=100, required=False)
    quantity = forms.IntegerField(label="实际采收数量", min_value=1, max_value=100000)
    unit = forms.ChoiceField(label="计量单位", choices=HarvestBatch.UNITS)
    harvested = forms.BooleanField(label="我已实际种植并采收这批作物")

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError("实际采收日期不能晚于今天。")
        return date


class ListingForm(forms.Form):
    title = forms.CharField(label="公开商品名称", max_length=120)
    region = forms.CharField(label="公开交付地区", max_length=100,
                             help_text="填写城市或区县。具体地址可在订单确认时告知买家。")
    description = forms.CharField(label="公开商品说明", required=False, max_length=2000,
                                  widget=forms.Textarea(attrs={"rows": 3}))
    quantity = forms.IntegerField(label="出售数量", min_value=1, max_value=100000)
    publish_growing_records = forms.BooleanField(
        label="公开这批作物的农事与试种记录", required=False,
        help_text="公开农事、用量和观察文字。提交前确认文字中没有私人信息。",
    )
    unit_price = forms.DecimalField(label="单价（元）", min_value=Decimal("0.01"), max_digits=9, decimal_places=2)


class OrderForm(forms.Form):
    quantity = forms.IntegerField(label="购买数量", min_value=1, max_value=100000)
    contact = forms.CharField(label="你的联系方式", max_length=160, help_text="仅你和种植者可见。")
    request_note = forms.CharField(label="交付备注", required=False, max_length=500,
                                  widget=forms.Textarea(attrs={"rows": 2}))
    submission = forms.UUIDField(widget=forms.HiddenInput)


class OrderActionForm(forms.Form):
    action = forms.ChoiceField(choices=[("confirm", "确认"), ("complete", "完成"), ("cancel", "取消")])
    handover = forms.CharField(required=False, max_length=500)

