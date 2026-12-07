import uuid

from django.conf import settings
from django.db import models


class Crop(models.Model):
    key = models.SlugField(primary_key=True)
    name = models.CharField(max_length=60)
    category = models.CharField(max_length=40, db_index=True)
    aliases = models.JSONField(default=list, blank=True)
    botanical = models.CharField(max_length=140, blank=True)
    description = models.TextField(blank=True)
    image = models.URLField(blank=True)
    priority = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class ProtocolSourceScan(models.Model):
    crop = models.OneToOneField(Crop, on_delete=models.PROTECT, primary_key=True, related_name="protocol_source_scan")
    checked_on = models.DateField()
    registry_url = models.URLField()
    results_per_term_limit = models.PositiveSmallIntegerField()
    terms = models.JSONField(default=list)
    registry_candidates = models.JSONField(default=list)
    guides = models.JSONField(default=list)


class GardeningGuide(models.Model):
    key = models.SlugField(primary_key=True)
    title = models.CharField(max_length=160)
    markdown = models.TextField()
    vault_path = models.CharField(max_length=250)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class Method(models.Model):
    key = models.SlugField(primary_key=True)
    label = models.CharField(max_length=40)
    description = models.CharField(max_length=160)
    order = models.PositiveSmallIntegerField(unique=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.label


class Source(models.Model):
    class Scene(models.TextChoices):
        BALCONY = "balcony", "阳台/小院"
        FIELD = "field", "大田"

    key = models.SlugField(primary_key=True)
    title = models.CharField(max_length=255)
    kind = models.CharField(max_length=40, choices=[(x, y) for x, y in (
        ("portal", "资料门户"), ("guidance", "农业技术指导"), ("local_standard", "地方标准"),
        ("national_standard", "国家标准"), ("industry_standard", "行业标准"),
        ("research", "科研论文或试验"), ("practice", "农人实践"), ("tradition", "传统经验"),
        ("community", "社区补充"))])
    scene = models.CharField(max_length=12, choices=Scene.choices, default=Scene.BALCONY, blank=True)
    publisher = models.CharField(max_length=160, blank=True)
    authors = models.CharField(max_length=255, blank=True)
    url = models.URLField(max_length=600, unique=True)
    publication_date = models.DateField(null=True, blank=True)
    standard_number = models.CharField(max_length=100, blank=True)
    doi = models.CharField(max_length=120, blank=True)
    region = models.CharField(max_length=120, blank=True)
    license = models.CharField(max_length=160, default="待核实")
    access = models.CharField(max_length=40, default="index", choices=[
        ("index", "索引"), ("public", "公开可读"), ("restricted", "授权受限")])
    standard_status = models.CharField(max_length=40, blank=True, choices=[
        ("current", "现行"), ("withdrawn", "废止"), ("superseded", "已被替代")])
    status_checked_on = models.DateField(null=True, blank=True)
    replaced_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    notes = models.TextField(blank=True)

    def __str__(self):
        return self.title


class Intake(models.Model):
    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    name = models.CharField(max_length=255)
    digest = models.CharField(max_length=64)
    raw = models.BinaryField(editable=False)
    parsed = models.JSONField(default=list, editable=False)
    phase = models.CharField(max_length=25, default="received")
    attempts = models.PositiveIntegerField(default=0)
    history = models.JSONField(default=list, editable=False)
    error = models.TextField(blank=True, editable=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "digest"], name="unique_source_digest")]

    def __str__(self):
        return self.name


class Protocol(models.Model):
    class Scene(models.TextChoices):
        BALCONY = "balcony", "阳台/小院"
        FIELD = "field", "大田"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT)
    method = models.ForeignKey(Method, on_delete=models.PROTECT)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    parent = models.ForeignKey("Version", null=True, blank=True, on_delete=models.PROTECT, related_name="branches")
    scene = models.CharField(max_length=12, choices=Scene.choices, default=Scene.BALCONY, blank=True)
    visibility = models.CharField(max_length=12, choices=[
        ("private", "私密"), ("public", "公开"), ("preview", "来源样本")], default="private")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [("publish_protocol", "Can approve and publish growing protocols")]

    def __str__(self):
        return f"{self.crop} · {self.method} · {self.pk}"


class Version(models.Model):
    protocol = models.ForeignKey(Protocol, on_delete=models.PROTECT, related_name="versions")
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    verify_evidence = models.JSONField(default=list, blank=True)
    number = models.PositiveIntegerField()
    previous = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT)
    document = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["protocol", "number"], name="unique_protocol_version")]

    def __str__(self):
        return f"{self.document.get('protocol_title', self.protocol_id)} · v{self.number}"


class Evidence(models.Model):
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="evidence")
    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    field = models.CharField(max_length=170)
    locator = models.CharField(max_length=170)
    note = models.TextField(blank=True)


class Contribution(models.Model):
    base = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="supplements")
    supplement = models.OneToOneField(Protocol, on_delete=models.PROTECT)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    patch = models.JSONField()
    reason = models.TextField()
    status = models.CharField(max_length=20, default="pending", choices=[
        ("pending", "待审核"), ("accepted", "已采纳"), ("declined", "已驳回")])
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    review_note = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True)
    result = models.ForeignKey(Version, null=True, on_delete=models.PROTECT, related_name="+")
    created = models.DateTimeField(auto_now_add=True)


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    protocol = models.ForeignKey(Protocol, on_delete=models.CASCADE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "protocol"], name="unique_favorite")]


class Trial(models.Model):
    class ObservationItem(models.TextChoices):
        SPROUTS = "sprouts", "看到出苗"
        NEW_LEAVES = "new-leaves", "长出新叶"
        BUDS = "buds", "出现花苞"
        FLOWERS = "flowers", "开花"
        FRUIT = "fruit", "结果或果实变色"
        HARVEST = "harvest", "已采收"
        WILTING = "wilting", "叶片持续萎蔫"
        LEAF_DAMAGE = "leaf-damage", "看到斑点、孔洞或虫体"
        NO_CHANGE = "no-change", "暂未看到明显变化"

    class Outcome(models.TextChoices):
        ONGOING = "ongoing", "还在观察"
        SUCCESS = "success", "成功"
        FAILURE = "failure", "失败"
        MIXED = "mixed", "结果不一"

    class FollowUp(models.TextChoices):
        IMPROVED = "improved", "好转"
        UNCHANGED = "unchanged", "没变化"
        WORSENED = "worsened", "变严重"

    @property
    def follow_up_options(self):
        return self.FollowUp.choices

    cycle = models.ForeignKey("GrowingCycle", on_delete=models.PROTECT, null=True, blank=True,
                              related_name="trials")
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="trials")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    date = models.DateField()
    observation_items = models.JSONField(default=list, blank=True)
    observation = models.TextField(blank=True)
    troubleshooting_choice = models.CharField(max_length=60, blank=True)
    follow_up = models.CharField(max_length=12, choices=FollowUp.choices, blank=True)
    worsened_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=16, choices=Outcome.choices, default=Outcome.ONGOING)
    created = models.DateTimeField(auto_now_add=True)

    @property
    def observation_labels(self):
        labels = dict(self.ObservationItem.choices)
        return [labels[item] for item in self.observation_items if item in labels]


class TrialPhoto(models.Model):
    trial = models.OneToOneField(Trial, on_delete=models.CASCADE, related_name="photo", primary_key=True)
    content = models.BinaryField()


class TrialWorseningDetail(models.Model):
    trial = models.ForeignKey(Trial, on_delete=models.CASCADE, related_name="worsening_details")
    observation_items = models.JSONField(default=list, blank=True)
    notes = models.TextField(blank=True)
    photo = models.BinaryField(default=bytes, blank=True)
    has_photo = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created", "-pk"]

    @property
    def observation_labels(self):
        labels = dict(Trial.ObservationItem.choices)
        return [labels[item] for item in self.observation_items if item in labels]


class CommunityHelpRequest(models.Model):
    trial = models.OneToOneField(Trial, on_delete=models.PROTECT, related_name="community_help")
    question = models.TextField()
    is_resolved = models.BooleanField(default=False)
    resolution_note = models.TextField(blank=True)
    contribution = models.OneToOneField(Contribution, on_delete=models.PROTECT, null=True, blank=True,
                                        related_name="community_help_origin")
    is_featured = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)


class CommunityHelpReply(models.Model):
    help_request = models.ForeignKey(CommunityHelpRequest, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    message = models.TextField()
    is_helpful = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created", "pk"]


class ImportReceipt(models.Model):
    identity = models.CharField(max_length=255, unique=True)
    digest = models.CharField(max_length=64)
    path = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)


class HarvestBatch(models.Model):
    UNITS = [("box", "盒"), ("bag", "袋"), ("bundle", "把"), ("pack", "份"),
             ("jin", "斤"), ("kg", "公斤"), ("piece", "个")]

    trial = models.ForeignKey(Trial, on_delete=models.PROTECT, related_name="harvests")
    date = models.DateField()
    submission = models.UUIDField(default=uuid.uuid4, editable=False)
    quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=12, choices=UNITS)
    variety = models.CharField(max_length=100, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="harvest_quantity_positive"),
            models.UniqueConstraint(fields=["trial", "submission"], name="unique_harvest_batch_submission"),
        ]


class HarvestListing(models.Model):
    batch = models.OneToOneField(HarvestBatch, on_delete=models.PROTECT, related_name="listing")
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    region = models.CharField(max_length=100)
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)
    quantity = models.PositiveIntegerField()
    remaining = models.PositiveIntegerField()
    is_open = models.BooleanField(default=True)
    publish_growing_records = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="listing_quantity_positive"),
            models.CheckConstraint(condition=models.Q(remaining__gte=0, remaining__lte=models.F("quantity")),
                                   name="listing_remaining_in_range"),
            models.CheckConstraint(condition=models.Q(unit_price__gt=0), name="listing_price_positive"),
        ]


class HarvestOrder(models.Model):
    STATUS = [("pending", "待确认"), ("confirmed", "待交付"),
              ("completed", "已交付"), ("cancelled", "已取消")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    listing = models.ForeignKey(HarvestListing, on_delete=models.PROTECT, related_name="orders")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="harvest_orders")
    submission = models.UUIDField(editable=False)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)
    contact = models.CharField(max_length=160)
    request_note = models.TextField(blank=True)
    handover = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=STATUS, default="pending")
    created = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["listing", "buyer", "submission"], name="unique_harvest_submission"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="order_quantity_positive"),
            models.CheckConstraint(condition=models.Q(unit_price__gt=0), name="order_price_positive"),
        ]

    @property
    def total(self):
        return self.unit_price * self.quantity


class LearningActivity(models.Model):
    class Audience(models.TextChoices):
        HOBBY = "hobby", "园艺爱好者"
        STUDENT = "student", "学生"
        FIELD_TRIP = "field-trip", "研学活动"

    key = models.SlugField(primary_key=True)
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, related_name="learning_activities")
    audience = models.CharField(max_length=16, choices=Audience.choices, db_index=True)
    title = models.CharField(max_length=120)
    setting = models.CharField(max_length=160)
    objective = models.CharField(max_length=220)
    steps = models.JSONField()
    record_prompt = models.CharField(max_length=250)
    facilitation = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["audience", "key"]


class LearningObservation(models.Model):
    activity = models.ForeignKey(LearningActivity, on_delete=models.PROTECT, related_name="observations")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    observed_on = models.DateField()
    notes = models.TextField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-observed_on", "-pk"]


class GrowingSite(models.Model):
    class Kind(models.TextChoices):
        BALCONY = "balcony", "阳台园艺"
        FARM = "farm", "农场"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="growing_sites")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    name = models.CharField(max_length=100)
    province = models.CharField(max_length=120)
    city = models.CharField(max_length=120, blank=True)
    county = models.CharField(max_length=120, blank=True)
    region_code = models.CharField(max_length=16, blank=True, db_index=True)
    geo_region = models.ForeignKey("GeoRegion", on_delete=models.PROTECT, null=True, blank=True,
                                   related_name="growing_sites")
    direct_sun_hours = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    area_m2 = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    has_rain_shelter = models.BooleanField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(direct_sun_hours__isnull=True) |
                                   models.Q(direct_sun_hours__gte=0, direct_sun_hours__lte=24),
                                   name="growing_site_sun_in_range"),
            models.CheckConstraint(condition=models.Q(area_m2__isnull=True) | models.Q(area_m2__gt=0),
                                   name="growing_site_positive_area"),
        ]


class SoilRecord(models.Model):
    class Kind(models.TextChoices):
        FERTILITY = "fertility", "肥力检测"
        RISK = "risk", "污染风险检测"
        CARE = "care", "土壤养护"

    site = models.ForeignKey(GrowingSite, on_delete=models.PROTECT, related_name="soil_records")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    recorded_on = models.DateField()
    source_or_material = models.CharField(max_length=200, blank=True)
    amount_and_unit = models.CharField(max_length=100, blank=True)
    details = models.TextField(max_length=3000)

    class Meta:
        ordering = ["-recorded_on", "-pk"]


class GrowingCycle(models.Model):
    SOIL_PRETREATMENT_CHOICES = (
        ("clear", "清园、除草、去残体"),
        ("till", "翻耕、晾晒、晒垡"),
        ("replace", "换土或更换基质"),
        ("sterilize", "消毒（物理/生物/化学）"),
        ("compost", "基肥、堆肥或有机肥"),
        ("test", "测土、调 pH 或补养分"),
        ("drainage", "排水、通气或抬高种植层"),
        ("other", "其他前置处理"),
    )

    site = models.ForeignKey(GrowingSite, on_delete=models.PROTECT, related_name="cycles")
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="growing_cycles")
    started_on = models.DateField()
    ended_on = models.DateField(null=True, blank=True)
    soil_pretreatment = models.JSONField(default=list, blank=True)  # 多选 key 列表
    soil_pretreatment_on = models.DateField(null=True, blank=True, verbose_name="前置处理日期")
    soil_pretreatment_notes = models.TextField(blank=True, default="", verbose_name="前置处理说明")

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(ended_on__isnull=True) |
                                              models.Q(ended_on__gte=models.F("started_on")),
                                              name="growing_cycle_dates_in_order")]

    @property
    def soil_pretreatment_labels(self):
        labels = dict(self.SOIL_PRETREATMENT_CHOICES)
        return [labels.get(key, key) for key in (self.soil_pretreatment or [])]


class GrowingOperation(models.Model):
    class Practice(models.TextChoices):
        COMPOST = "compost", "堆肥或土壤管理"
        PHYSICAL = "physical", "物理或栽培防治"
        BIOLOGICAL = "biological", "生物防治"
        CHEMICAL = "chemical", "化学防治"
        FERMENT_TRIAL = "ferment-trial", "自制发酵液观察"
        OTHER = "other", "其他农事"

    cycle = models.ForeignKey(GrowingCycle, on_delete=models.PROTECT, related_name="operations")
    practice = models.CharField(max_length=18, choices=Practice.choices)
    occurred_on = models.DateField()
    target = models.CharField(max_length=140, blank=True)
    input_name = models.CharField(max_length=160, blank=True)
    registration_code = models.CharField(max_length=80, blank=True)
    amount_and_unit = models.CharField(max_length=160, blank=True)
    earliest_harvest_on = models.DateField(null=True, blank=True)
    source = models.ForeignKey(Source, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    observation = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(practice="chemical") |
                                   (~models.Q(registration_code="") & ~models.Q(input_name="")),
                                   name="chemical_operation_has_product_and_registration"),
            models.CheckConstraint(condition=models.Q(earliest_harvest_on__isnull=True) |
                                   models.Q(earliest_harvest_on__gte=models.F("occurred_on")),
                                   name="operation_harvest_after_application"),
        ]


class GardenDiary(models.Model):
    """一条个人农事记录：种了什么、哪天种、照片与公开到知识共创。"""

    class Visibility(models.TextChoices):
        PUBLIC = "public", "公开到知识共创"
        PREVIEW = "preview", "仅登录可见"
        PRIVATE = "private", "仅自己可见"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="garden_diaries")
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, related_name="garden_diaries")
    province = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=120, blank=True)
    county = models.CharField(max_length=120, blank=True)
    region_code = models.CharField(max_length=16, blank=True)
    planted_on = models.DateField()
    setup = models.CharField(max_length=12, blank=True)
    scale = models.CharField(max_length=12, blank=True)
    notes = models.TextField(blank=True)
    plan_snapshot = models.JSONField(default=dict, blank=True)  # 从快速方案进入日记时保存的当时方案
    photo = models.BinaryField(blank=True, default=bytes)
    has_photo = models.BooleanField(default=False)
    visibility = models.CharField(max_length=12, choices=Visibility.choices, default=Visibility.PUBLIC)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-planted_on", "-pk"]

    def __str__(self):
        return f"{self.crop.name} · {self.planted_on}"


class DiaryEntry(models.Model):
    """某一天的农事记录（点日历按钮后填写）。"""

    diary = models.ForeignKey(GardenDiary, on_delete=models.CASCADE, related_name="entries")
    occurred_on = models.DateField()
    task_title = models.CharField(max_length=80)
    notes = models.TextField(blank=True)
    photo = models.BinaryField(blank=True, default=bytes)
    has_photo = models.BooleanField(default=False)
    publish = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["occurred_on", "pk"]

    def __str__(self):
        return f"{self.diary.crop.name} · {self.occurred_on} · {self.task_title}"


class GeoDataset(models.Model):
    class Kind(models.TextChoices):
        MAP = "map", "底图及区划"
        FORECAST = "forecast", "数值预报"
        REANALYSIS = "reanalysis", "再分析数据"
        TERRAIN = "terrain", "地形数据"
        SOIL_MODEL = "soil-model", "土壤估算"
        STATISTICS = "statistics", "农业统计"
        REMOTE_SENSING = "remote-sensing", "遥感估算"

    key = models.SlugField(primary_key=True)
    name = models.CharField(max_length=120)
    provider = models.CharField(max_length=120)
    documentation_url = models.URLField(max_length=600)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    integration_status = models.CharField(max_length=16, default="candidate", choices=[
        ("candidate", "待核实接入"), ("active", "已接入"), ("paused", "暂停")])
    license = models.CharField(max_length=200, blank=True)
    usage_notes = models.TextField(blank=True)

    def __str__(self):
        return self.name


class GeoRegion(models.Model):
    code = models.CharField(max_length=16, db_index=True)
    name = models.CharField(max_length=120)
    level = models.CharField(max_length=12, choices=[
        ("province", "省级"), ("city", "市级"), ("county", "县级"), ("town", "乡镇级")])
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    dataset = models.ForeignKey(GeoDataset, on_delete=models.PROTECT)
    edition = models.CharField(max_length=80)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["dataset", "edition", "code"], name="georegion_edition_code")]


class GeoObservation(models.Model):
    # External geography and environment facts. Private site details stay in GrowingSite.
    dataset = models.ForeignKey(GeoDataset, on_delete=models.PROTECT, related_name="observations")
    region = models.ForeignKey(GeoRegion, null=True, blank=True, on_delete=models.PROTECT)
    latitude = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    longitude = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    coordinate_system = models.CharField(max_length=20, blank=True)
    metric = models.SlugField(max_length=80)
    value = models.JSONField()
    unit = models.CharField(max_length=40, blank=True)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    fetched_at = models.DateTimeField(auto_now_add=True)
    data_version = models.CharField(max_length=80, blank=True)
    source_url = models.URLField(max_length=600, blank=True)
    resolution = models.CharField(max_length=80, blank=True)
    methodology = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["dataset", "metric", "valid_from"], name="geo_dataset_metric_time")]
        constraints = [
            models.CheckConstraint(condition=(
                models.Q(latitude__isnull=True, longitude__isnull=True, region__isnull=False) |
                (models.Q(latitude__isnull=False, longitude__isnull=False, latitude__gte=-90, latitude__lte=90,
                          longitude__gte=-180, longitude__lte=180) & ~models.Q(coordinate_system=""))),
                name="geo_observation_has_area_or_point"),
            models.CheckConstraint(condition=models.Q(valid_to__isnull=True) | models.Q(valid_from__isnull=True) |
                                   models.Q(valid_to__gte=models.F("valid_from")), name="geo_valid_range_order"),
        ]


class Issue(models.Model):
    """田间问题反馈：绑定到具体协议版本，不是修订建议。"""

    class Status(models.TextChoices):
        OPEN = "open", "待观察"
        RESOLVED = "resolved", "已解决"
        UNRESOLVED = "unresolved", "未解决"
        INVALID = "invalid", "不成立"

    protocol = models.ForeignKey(Protocol, on_delete=models.PROTECT, related_name="issues")
    version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="issues")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    is_anonymous = models.BooleanField(default=False)
    stage = models.CharField(max_length=40, blank=True)
    symptom = models.TextField()
    treatment = models.TextField(blank=True)
    conclusion = models.TextField(blank=True)
    field_paths = models.JSONField(default=list, blank=True)
    photos = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created"]
        indexes = [models.Index(fields=["protocol", "status"], name="issue_protocol_status")]


class Fork(models.Model):
    child = models.OneToOneField(Protocol, on_delete=models.PROTECT, related_name="fork_origin")
    parent_version = models.ForeignKey(Version, on_delete=models.PROTECT, related_name="forks")
    diff_summary = models.JSONField(default=dict, blank=True)
    created = models.DateTimeField(auto_now_add=True)


class ContributorLedger(models.Model):
    class Action(models.TextChoices):
        FORK = "fork", "复制改编"
        ISSUE = "issue", "问题反馈"
        CONTRIBUTION = "contribution", "补充提交"
        REVIEW = "review", "审核"
        TRIAL = "trial", "田间实践"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ledger")
    action = models.CharField(max_length=16, choices=Action.choices)
    target_kind = models.CharField(max_length=24)
    target_id = models.CharField(max_length=64)
    points = models.PositiveSmallIntegerField(default=1)
    note = models.CharField(max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        indexes = [models.Index(fields=["user", "-created"], name="ledger_user_time")]


class BalconyCrop(models.Model):
    """阳台选种的作物适配元数据：三维标签 + 日照/容器门槛 + 地区季节窗口。"""

    class Trait(models.TextChoices):
        TASTE = "taste", "好吃"
        FUN = "fun", "好玩"
        BEAUTY = "beauty", "好看"

    crop = models.OneToOneField(Crop, on_delete=models.PROTECT, related_name="balcony")
    traits = models.JSONField(default=list)  # ["taste","beauty"]
    sun_hours_min = models.PositiveSmallIntegerField(default=2)  # 0/2/6
    needs_support = models.BooleanField(default=False)
    reason = models.CharField(max_length=200, blank=True)
    recommendation = models.JSONField(default=dict, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(sun_hours_min__gte=0, sun_hours_min__lte=24),
                name="balcony_sun_in_range",
            ),
        ]

    def __str__(self):
        return f"{self.crop.name} · 阳台"


class BalconyWindow(models.Model):
    """阳台作物的季节窗口，可按省份覆盖；default 为全国通用。"""

    class Source(models.TextChoices):
        CHECKED = "checked", "有查证依据"
        CLIMATE = "climate-zone", "按气候带推算"
        DEFAULT = "default", "全国通用"

    balcony = models.ForeignKey(BalconyCrop, on_delete=models.PROTECT, related_name="windows")
    region = models.CharField(max_length=120, default="default")  # "default" 或省名
    months = models.JSONField(default=list)  # [3,4,5]
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.DEFAULT)
    source_note = models.CharField(max_length=300, blank=True, default="")  # 出处：标准/指导标题
    source_url = models.URLField(max_length=500, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["balcony", "region"], name="balcony_window_unique_region"),
        ]

    def __str__(self):
        return f"{self.balcony.crop.name} · {self.region} · {self.months}"


class XjdaoIdentity(models.Model):
    """乡建 DAO（xjdao）外部身份与短期访问令牌。"""

    user = models.OneToOneField("auth.User", on_delete=models.CASCADE, related_name="xjdao_identity")
    issuer = models.CharField(max_length=200)
    sub = models.CharField(max_length=200)  # 稳定 Rice 用户 ID
    handle = models.CharField(max_length=200, blank=True, default="")
    scope = models.CharField(max_length=200, blank=True, default="")
    access_token = models.TextField(blank=True, default="")
    token_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["issuer", "sub"], name="xjdao_identity_issuer_sub"),
        ]

    def __str__(self):
        return f"{self.handle or self.sub} · {self.issuer}"


class XjdaoPost(models.Model):
    """发布到乡建 DAO 的记录，按幂等键保存，避免重复发帖。"""

    class Status(models.TextChoices):
        PENDING = "pending", "待发送"
        SUCCEEDED = "succeeded", "已发布"
        FAILED = "failed", "失败"

    user = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="xjdao_posts")
    protocol = models.ForeignKey(Protocol, on_delete=models.SET_NULL, null=True, blank=True, related_name="xjdao_posts")
    version = models.ForeignKey(Version, on_delete=models.SET_NULL, null=True, blank=True, related_name="xjdao_posts")
    kind = models.CharField(max_length=20, default="protocol")  # protocol / issue / contribution
    idempotency_key = models.CharField(max_length=128, unique=True)
    text = models.TextField(blank=True, default="")
    article_url = models.URLField(max_length=2048, blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    post_uri = models.CharField(max_length=500, blank=True, default="")
    cid = models.CharField(max_length=200, blank=True, default="")
    post_url = models.URLField(max_length=2048, blank=True, default="")
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_status_display()} · {self.post_url or self.idempotency_key}"


class CompostBatch(models.Model):
    """一批堆肥的制作与熟化记录，可链接到地块和种植周期。"""

    class Method(models.TextChoices):
        BOX = "box", "家庭通气堆肥箱"
        BERKELEY = "berkeley", "伯克利式热堆肥"
        WORM_BIN = "worm-bin", "蚯蚓箱"
        WORM_TOWER = "worm-tower", "蚯蚓塔/浴缸蚯蚓床"
        BOKASHI = "bokashi", "波卡西密封发酵"
        OTHER = "other", "其他方法"

    class Status(models.TextChoices):
        ACTIVE = "active", "进行中"
        CURING = "curing", "熟化中"
        DONE = "done", "已完成"
        FAILED = "failed", "失败/停用"

    owner = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="compost_batches")
    site = models.ForeignKey(GrowingSite, on_delete=models.SET_NULL, null=True, blank=True, related_name="compost_batches")
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.BOX)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    started_on = models.DateField()
    ended_on = models.DateField(null=True, blank=True)
    materials = models.TextField(blank=True, default="", help_text="干料、湿料来源；避免生粪、肉和油脂。")
    green_kg = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="湿料鲜重（kg）")
    brown_kg = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="干料重量（kg）")
    water_liters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="加水量（L）")
    turned_count = models.PositiveSmallIntegerField(default=0, verbose_name="翻堆次数")
    last_turned_on = models.DateField(null=True, blank=True)
    max_temp_c = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True, verbose_name="记录到的最高堆温（℃）")
    finished_weight_kg = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="成品重量（kg）")
    maturity_note = models.TextField(blank=True, default="", help_text="是否不再升温、无明显残渣、呈深色松散土味。")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-started_on", "-pk"]

    def __str__(self):
        return f"{self.get_method_display()} · {self.started_on}"


class CompostApplication(models.Model):
    """把一批堆肥用到地块或种植周期上，并生成对应的农事记录。"""

    batch = models.ForeignKey(CompostBatch, on_delete=models.CASCADE, related_name="applications")
    site = models.ForeignKey(GrowingSite, on_delete=models.SET_NULL, null=True, blank=True, related_name="compost_applications")
    cycle = models.ForeignKey(GrowingCycle, on_delete=models.SET_NULL, null=True, blank=True, related_name="compost_applications")
    applied_on = models.DateField()
    amount_kg = models.DecimalField(max_digits=8, decimal_places=2, verbose_name="实际用量（kg）")
    area_m2 = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, verbose_name="施用面积（㎡）")
    operation = models.OneToOneField(GrowingOperation, on_delete=models.SET_NULL, null=True, blank=True, related_name="compost_application")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-applied_on", "-pk"]


class CommunityMethod(models.Model):
    """补充法：社区成员直接发布的一整份种植方法。"""

    class Visibility(models.TextChoices):
        PUBLIC = "public", "公开"
        PREVIEW = "preview", "仅登录可见"
        PRIVATE = "private", "仅自己可见"

    crop = models.ForeignKey(Crop, on_delete=models.PROTECT, related_name="community_methods")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_methods")
    title = models.CharField(max_length=120, verbose_name="方法标题")
    summary = models.TextField(verbose_name="一句话说明")
    region = models.CharField(max_length=80, blank=True, verbose_name="适用地区")
    environment = models.CharField(max_length=160, blank=True, verbose_name="适用环境")
    months = models.JSONField(default=list, blank=True, verbose_name="适用月份")
    materials = models.TextField(blank=True, verbose_name="材料与准备")
    steps = models.TextField(verbose_name="具体步骤")
    risks = models.TextField(blank=True, verbose_name="风险与失败点")
    source_note = models.TextField(blank=True, verbose_name="经验来源 / 依据")
    visibility = models.CharField(max_length=12, choices=Visibility.choices, default=Visibility.PUBLIC)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated", "-pk"]

    def __str__(self):
        return f"{self.crop.name} · {self.title}"


class CropNutrientProfile(models.Model):
    """作物元素需求初版：来源见 sources，需求等级不是施肥量。"""

    crop = models.OneToOneField(Crop, on_delete=models.CASCADE, related_name="nutrient_profile")
    elements = models.JSONField(default=list)
    note = models.TextField(blank=True)
    basis = models.TextField(blank=True)
    sources = models.JSONField(default=list, blank=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.crop.name} · 元素需求"


class KnowledgeBlock(models.Model):
    """可编辑、可导出的知识内容块，便于用外部工具重写后再回写。"""

    class Kind(models.TextChoices):
        CROPS = "crops", "作物"
        PROTOCOLS = "protocols", "协议与版本"
        SOURCES = "sources", "资料来源"
        METHODS = "methods", "种法变体"
        COMPOST = "compost", "堆肥"
        PEST = "pest", "病虫害"
        GUIDES = "guides", "种植步骤"
        TOPICS = "topics", "知识专题"

    slug = models.SlugField(primary_key=True)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    title = models.CharField(max_length=120)
    payload = models.JSONField(default=dict)
    source = models.CharField(max_length=200, blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["kind", "slug"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.title}"


class GuestProfile(models.Model):
    """一次性体验账号：每个浏览器会话独立，不能复用或串改别人的记录。"""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="guest_profile")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    last_seen_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "公测体验账号"
        verbose_name_plural = "公测体验账号"

    def __str__(self):
        return self.user.username


class Feedback(models.Model):
    """公测反馈、知识纠错和功能建议；不要求填写真实姓名。"""
    class Kind(models.TextChoices):
        FEEDBACK = "feedback", "使用反馈"
        CORRECTION = "correction", "知识纠错"
        SUGGESTION = "suggestion", "功能建议"
        ACCESSIBILITY = "accessibility", "手机/无障碍问题"

    class Status(models.TextChoices):
        NEW = "new", "待处理"
        TRIAGED = "triaged", "已分类"
        RESOLVED = "resolved", "已处理"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="feedback_entries")
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.FEEDBACK, db_index=True)
    message = models.TextField(max_length=4000)
    page_url = models.CharField(max_length=300, blank=True)
    contact = models.CharField(max_length=160, blank=True, help_text="选填，方便回访；不会公开展示。")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "公测反馈"
        verbose_name_plural = "公测反馈"

    def __str__(self):
        return f"{self.get_kind_display()} · {self.created_at:%Y-%m-%d}"


class AnalyticsEvent(models.Model):
    """匿名计数：只记录事件、页面路径、作物 key 和随机访客哈希，不存 IP/UA/账号。"""
    class Kind(models.TextChoices):
        PAGE_VIEW = "page_view", "页面访问"
        CROP_VIEW = "crop_view", "作物浏览"
        MAP_VIEW = "map_view", "地图使用"
        REGISTRATION = "registration", "注册"
        GUEST_START = "guest_start", "一键体验"
        PLAN_GENERATED = "plan_generated", "种植方案生成"
        FEEDBACK = "feedback", "反馈提交"

    kind = models.CharField(max_length=24, choices=Kind.choices, db_index=True)
    path = models.CharField(max_length=300, blank=True)
    crop_key = models.CharField(max_length=80, blank=True, db_index=True)
    visitor_hash = models.CharField(max_length=64, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["kind", "created_at"], name="analytics_kind_created")]
        permissions = [("view_ops_stats", "Can view public beta operations statistics")]
        verbose_name = "匿名统计事件"
        verbose_name_plural = "匿名统计事件"
