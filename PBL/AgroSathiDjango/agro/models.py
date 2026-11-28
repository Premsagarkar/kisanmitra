from django.contrib.auth.models import User
from django.db import models


class FarmerProfile(models.Model):
    """Extended profile for registered farmers."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="farmer_profile"
    )
    phone = models.CharField(max_length=15, blank=True)
    village = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    primary_crop = models.CharField(max_length=80, blank=True)
    farm_size_acres = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    is_verified = models.BooleanField(default=False)
    preferred_language = models.CharField(
        max_length=10,
        default="en",
        choices=[
            ("en", "English"),
            ("hi", "Hindi"),
            ("mr", "Marathi"),
            ("te", "Telugu"),
            ("kn", "Kannada"),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.user.username} — {self.district or "Farmer"}'


class CropHistory(models.Model):
    """Stores crop advisory requests per farmer."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="crop_history"
    )
    crop = models.CharField(max_length=80)
    soil_type = models.CharField(max_length=50, blank=True)
    season = models.CharField(max_length=30, blank=True)
    temperature = models.FloatField(null=True, blank=True)
    ph = models.FloatField(null=True, blank=True)
    rainfall = models.FloatField(null=True, blank=True)
    probability = models.FloatField(default=0.0)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Crop histories"

    def __str__(self):
        return f"{self.user.username}: {self.crop} ({self.probability:.0%})"


class DiseaseReport(models.Model):
    """Stores disease detection results per farmer."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="disease_reports"
    )
    disease = models.CharField(max_length=120)
    confidence = models.FloatField(default=0.0)
    image = models.ImageField(upload_to="disease_reports/%Y/%m/", blank=True, null=True)
    treatment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username}: {self.disease} ({self.confidence:.0%})"


class MarketSearchHistory(models.Model):
    """Farmer mandi price search history."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="market_searches"
    )
    crop = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=80, blank=True)
    market = models.CharField(max_length=120, blank=True)
    results_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Market search histories"

    def __str__(self):
        return (
            f'{self.user.username}: {self.crop or "all"} @ {self.created_at:%Y-%m-%d}'
        )


class CropWatchlist(models.Model):
    """Favorite crops for price monitoring."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="crop_watchlist"
    )
    crop = models.CharField(max_length=80)
    state = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["crop"]
        unique_together = [["user", "crop", "state"]]

    def __str__(self):
        return f"{self.user.username} → {self.crop}"


class GovernmentScheme(models.Model):
    """Central and state government farmer welfare schemes."""

    scheme_id = models.CharField(max_length=80, unique=True)
    title = models.CharField(max_length=255)
    short_description = models.CharField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=60, default="general")
    states = models.JSONField(default=list, blank=True)
    eligibility = models.TextField(blank=True)
    benefits = models.TextField(blank=True)
    application_steps = models.JSONField(default=list, blank=True)
    apply_url = models.URLField(max_length=500, blank=True)
    last_updated = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class ChatHistory(models.Model):
    """Stores farmer ↔ chatbot conversations."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="chat_history"
    )
    question = models.TextField()
    answer = models.TextField()
    language = models.CharField(max_length=10, default="en")
    provider = models.CharField(max_length=20, blank=True, default="")
    image = models.ImageField(upload_to="chat_images/%Y/%m/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "Chat histories"

    def __str__(self):
        preview = (
            (self.question[:50] + "…") if len(self.question) > 50 else self.question
        )
        return f"{self.user.username}: {preview}"


class YieldPredictionHistory(models.Model):
    """Stores farmer yield & profit prediction inputs and outputs."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="yield_predictions"
    )

    # Inputs
    crop_type = models.CharField(max_length=80)
    farm_size_acres = models.DecimalField(max_digits=8, decimal_places=2)
    soil_type = models.CharField(max_length=50)
    season = models.CharField(max_length=30)
    rainfall = models.FloatField()
    temperature = models.FloatField()
    seed_cost = models.DecimalField(max_digits=10, decimal_places=2)
    fertilizer_cost = models.DecimalField(max_digits=10, decimal_places=2)
    labor_cost = models.DecimalField(max_digits=10, decimal_places=2)

    # Outputs
    expected_yield_tonnes = models.FloatField()
    estimated_revenue = models.DecimalField(max_digits=12, decimal_places=2)
    estimated_expenses = models.DecimalField(max_digits=12, decimal_places=2)
    estimated_profit = models.DecimalField(max_digits=12, decimal_places=2)
    profit_margin_percent = models.FloatField()

    # Recommendations (stored as JSON)
    recommendations = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Yield prediction histories"

    def __str__(self):
        return f"{self.user.username}: {self.crop_type} ({self.created_at:%Y-%m-%d})"


class FavoriteScheme(models.Model):
    """Stores user's favorite government schemes."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="favorite_schemes"
    )
    scheme_id = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [["user", "scheme_id"]]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} ★ {self.scheme_id}"


class VoiceCache(models.Model):
    """Temporary server-side cache for generated Text-to-Speech audio clips."""

    response_text = models.TextField()
    language = models.CharField(max_length=10)
    generated_audio = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["response_text", "language"]),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.language}: {self.response_text[:30]}…"


class CropActivity(models.Model):
    """Stores farmer crop calendar activities."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="crop_activities"
    )
    crop_name = models.CharField(max_length=80)
    activity_type = models.CharField(
        max_length=50,
        choices=[
            ("sowing", "Sowing"),
            ("irrigation", "Irrigation"),
            ("fertilizer", "Fertilizer"),
            ("pesticide", "Pesticide"),
            ("harvest", "Harvest"),
            ("other", "Other"),
        ],
    )
    scheduled_date = models.DateField()
    completed = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_date"]
        verbose_name_plural = "Crop activities"

    def __str__(self):
        return f"{self.user.username} - {self.crop_name} - {self.activity_type}"


class Tutorial(models.Model):
    """Farming tips and video tutorials."""

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    video_url = models.URLField(max_length=500)
    category = models.CharField(max_length=100)
    thumbnail_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def video_id(self):
        """Extracts the unique video ID for YouTube or Vimeo."""
        import re
        from urllib.parse import parse_qs, urlparse

        url = self.video_url
        if "youtube.com" in url or "youtu.be" in url:
            if "youtube.com/watch?v=" in url:
                parsed = urlparse(url)
                return parse_qs(parsed.query).get("v", [None])[0]
            elif "youtu.be/" in url:
                return url.split("youtu.be/")[1].split("?")[0].split("&")[0]
            elif "youtube.com/shorts/" in url:
                return url.split("/shorts/")[1].split("?")[0].split("&")[0]
            elif "youtube.com/embed/" in url:
                return url.split("/embed/")[1].split("?")[0].split("&")[0]
        elif "vimeo.com" in url:
            match = re.search(r"(?:vimeo\.com/|video/)([0-9]+)", url)
            if match:
                return match.group(1)
        return None

    @property
    def video_type(self):
        """Detects the video source type with validation."""
        from urllib.parse import urlparse

        try:
            parsed = urlparse(self.video_url)
            if not parsed.scheme or not parsed.netloc:
                return "invalid"
            domain = parsed.netloc.lower()
            url = self.video_url.lower()

            is_youtube = any(
                d == domain or domain.endswith("." + d)
                for d in ["youtube.com", "youtu.be"]
            )
            is_vimeo = any(
                d == domain or domain.endswith("." + d)
                for d in ["vimeo.com", "player.vimeo.com"]
            )

            if is_youtube:
                return "youtube"
            elif is_vimeo:
                return "vimeo"
            elif (
                url.endswith(".mp4")
                or ".mp4?" in url
                or "/mp4" in url
                or parsed.path.lower().endswith(".mp4")
            ):
                return "mp4"
        except Exception:
            return "invalid"
        return "invalid"

    @property
    def original_url(self):
        """Returns the clean original URL."""
        return self.video_url

    @property
    def embed_url(self):
        """Generates a secure embed URL for YouTube, Vimeo, or returns video_url for MP4."""
        if self.video_type == "youtube":
            vid = self.video_id
            if vid:
                return f"https://www.youtube.com/embed/{vid}"
        elif self.video_type == "vimeo":
            vid = self.video_id
            if vid:
                return f"https://player.vimeo.com/video/{vid}"
        elif self.video_type == "mp4":
            return self.video_url
        return ""

    @property
    def thumbnail_url(self):
        """Gets the database thumbnail URL or computes YouTube fallback."""
        db_val = self.__dict__.get("thumbnail_url", "")
        if db_val:
            return db_val
        if self.video_type == "youtube":
            vid = self.video_id
            if vid:
                return f"https://img.youtube.com/vi/{vid}/hqdefault.jpg"
        return ""

    @thumbnail_url.setter
    def thumbnail_url(self, value):
        """Setter so Django model loader and saves can assign thumbnail_url."""
        self.__dict__["thumbnail_url"] = value


class ForumPost(models.Model):
    """Community forum posts."""

    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="forum_posts"
    )
    title = models.CharField(max_length=255)
    body = models.TextField(max_length=5000)
    image = models.ImageField(upload_to="forum_images/%Y/%m/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ForumComment(models.Model):
    """Comments on forum posts."""

    post = models.ForeignKey(
        ForumPost, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="forum_comments"
    )
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.author.username} on {self.post.title}"


class Notification(models.Model):
    """In-app notifications for farmers."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    category = models.CharField(
        max_length=50,
        choices=[
            ("weather", "Weather"),
            ("scheme", "Scheme"),
            ("price", "Price"),
            ("system", "System"),
            ("community", "Community"),
        ],
        default="system",
    )
    is_read = models.BooleanField(default=False)
    link_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"To {self.user.username}: {self.title}"


class ExpertProfile(models.Model):
    """Profile for agricultural experts/advisors."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="expert_profile"
    )
    specialization = models.CharField(max_length=100)
    photo = models.ImageField(upload_to="expert_photos/", blank=True, null=True)
    available = models.BooleanField(default=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=5.0)

    # New Expert Fields
    qualification = models.CharField(max_length=200, blank=True, null=True)
    experience_years = models.PositiveIntegerField(default=0)
    languages = models.CharField(max_length=200, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    district = models.CharField(max_length=100, blank=True, null=True)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    is_online = models.BooleanField(default=False)

    def __str__(self):
        return f"Dr. {self.user.get_full_name() or self.user.username}"


class Consultation(models.Model):
    """Expert consultation requests."""

    farmer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="consultations"
    )
    expert = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expert_consultations",
    )
    crop_type = models.CharField(max_length=50)

    priority = models.CharField(
        max_length=20,
        choices=[("normal", "Normal"), ("high", "High"), ("emergency", "Emergency")],
        default="normal",
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=[
            ("submitted", "Submitted"),
            ("assigned", "Assigned"),
            ("under_review", "Under Review"),
            ("responded", "Responded"),
            ("solved", "Solved"),
            ("closed", "Closed"),
            ("Pending", "Pending"),
            ("Accepted", "Accepted"),
            ("In Progress", "In Progress"),
            ("Resolved", "Resolved"),
            ("Closed", "Closed"),
        ],
        default="Pending",
    )
    recommendation_text = models.TextField(blank=True, null=True)
    recommendation_file = models.FileField(
        upload_to="prescriptions/%Y/%m/", blank=True, null=True
    )

    # Review & Rating
    rating = models.IntegerField(null=True, blank=True)
    review_text = models.TextField(blank=True, null=True)

    preferred_date = models.DateField(null=True, blank=True)
    preferred_time_slot = models.CharField(max_length=50, blank=True)
    consultation_type = models.CharField(
        max_length=20,
        choices=[
            ("chat", "Chat"),
            ("voice_call", "Voice Call"),
            ("video_call", "Video Call"),
            ("in_person", "In Person"),
        ],
        default="chat",
    )

    # Video Call Fields
    meeting_link = models.URLField(max_length=500, blank=True, null=True)
    meeting_id = models.CharField(max_length=100, blank=True, null=True)
    meeting_password = models.CharField(max_length=100, blank=True, null=True)
    meeting_notes = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Consultation #{self.id} - {self.title}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            try:
                old_status = Consultation.objects.get(pk=self.pk).status
            except Exception:
                pass

        super().save(*args, **kwargs)

        if is_new or old_status != self.status:
            from .models import ConsultationStatusLog

            changed_by = getattr(self, "_changed_by", None)
            ConsultationStatusLog.objects.create(
                consultation=self, status=self.status, changed_by=changed_by
            )


class ConsultationImage(models.Model):
    """Images attached to a consultation."""

    consultation = models.ForeignKey(
        Consultation, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="consultation_images/%Y/%m/")
    created_at = models.DateTimeField(auto_now_add=True)


class ConsultationMessage(models.Model):
    """Chat thread messages for a consultation."""

    consultation = models.ForeignKey(
        Consultation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="sent_messages"
    )
    message = models.TextField(max_length=2000)
    attachment = models.FileField(
        upload_to="consultation_chat_attachments/%Y/%m/", blank=True, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message by {self.sender.username} on {self.created_at}"


class ConsultationStatusLog(models.Model):
    consultation = models.ForeignKey(
        Consultation, on_delete=models.CASCADE, related_name="status_logs"
    )
    status = models.CharField(max_length=50)
    changed_at = models.DateTimeField(auto_now_add=True)
    changed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["changed_at"]

    def __str__(self):
        return f"Consultation #{self.consultation.id} status changed to {self.status} at {self.changed_at}"


# 2. MARKETPLACE


class MarketListing(models.Model):
    seller = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="market_listings"
    )
    crop_name = models.CharField(max_length=200)
    quantity = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    location = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)
    is_organic = models.BooleanField(default=False)
    harvest_date = models.DateField(blank=True, null=True)
    status = models.CharField(
        max_length=50,
        choices=[
            ("Available", "Available"),
            ("Reserved", "Reserved"),
            ("Sold", "Sold"),
            ("Expired", "Expired"),
        ],
        default="Available",
    )
    contact_details = models.CharField(max_length=200, blank=True, null=True)
    stock = models.PositiveIntegerField(default=10)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class MarketImage(models.Model):
    listing = models.ForeignKey(
        MarketListing, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="market_images/%Y/%m/")
    created_at = models.DateTimeField(auto_now_add=True)


# 3. FARM EQUIPMENT RENTAL


class Equipment(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="equipments")
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    hourly_rate = models.DecimalField(
        max_digits=8, decimal_places=2, blank=True, null=True
    )
    daily_rate = models.DecimalField(
        max_digits=8, decimal_places=2, blank=True, null=True
    )
    weekly_rate = models.DecimalField(
        max_digits=8, decimal_places=2, blank=True, null=True
    )
    monthly_rate = models.DecimalField(
        max_digits=8, decimal_places=2, blank=True, null=True
    )
    security_deposit = models.DecimalField(
        max_digits=10, decimal_places=2, default=0.00
    )
    description = models.TextField(blank=True, null=True)
    location = models.CharField(max_length=200, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class EquipmentImage(models.Model):
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="equipment_images/%Y/%m/")


class RentalBooking(models.Model):
    renter = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="rental_bookings"
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name="bookings"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=50,
        choices=[
            ("Pending", "Pending"),
            ("Approved", "Approved"),
            ("Rejected", "Rejected"),
            ("Completed", "Completed"),
            ("Cancelled", "Cancelled"),
        ],
        default="Pending",
    )
    created_at = models.DateTimeField(auto_now_add=True)


# 4. LOAN CENTER


class LoanPlan(models.Model):
    bank = models.CharField(max_length=200)
    category = models.CharField(max_length=100)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2)
    eligibility = models.TextField()
    documents_required = models.TextField()
    processing_time = models.CharField(max_length=100)
    max_amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)


class LoanApplication(models.Model):
    farmer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="loan_applications"
    )
    plan = models.ForeignKey(LoanPlan, on_delete=models.CASCADE)
    status = models.CharField(max_length=50, default="Submitted")
    tracking_id = models.CharField(max_length=50, unique=True)
    income = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    credit_score = models.IntegerField(null=True, blank=True)
    farm_size_acres = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )
    crop_type = models.CharField(max_length=80, blank=True)
    aadhaar_no = models.CharField(max_length=12, blank=True)
    pan_no = models.CharField(max_length=10, blank=True)
    approved_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    approved_tenure_months = models.IntegerField(null=True, blank=True)
    approved_interest_rate = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)


# 5. CROP INSURANCE CENTER


class InsurancePlan(models.Model):
    provider = models.CharField(max_length=200)
    name = models.CharField(max_length=200)
    premium_rate = models.DecimalField(max_digits=5, decimal_places=2)
    coverage = models.TextField()
    benefits = models.TextField()
    eligibility = models.TextField()
    claim_process = models.TextField()
    category = models.CharField(
        max_length=50,
        default="crop",
        choices=[
            ("crop", "Crop Insurance"),
            ("weather", "Weather-Based Insurance"),
            ("horticultural", "Horticultural Insurance"),
            ("livestock", "Livestock/Animal Insurance"),
            ("other", "Other Plans"),
        ],
    )
    is_active = models.BooleanField(default=True)


class InsuranceApplication(models.Model):
    farmer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="insurance_applications"
    )
    plan = models.ForeignKey(InsurancePlan, on_delete=models.CASCADE)
    status = models.CharField(max_length=50, default="Pending")
    tracking_id = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)


# 6. DIGITAL WALLET


class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="wallet")
    virtual_balance = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    reward_points = models.PositiveIntegerField(default=0)
    pin_hash = models.CharField(max_length=128, blank=True, null=True)


class WalletTransaction(models.Model):
    wallet = models.ForeignKey(
        Wallet, on_delete=models.CASCADE, related_name="transactions"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    transaction_type = models.CharField(
        max_length=20,
        choices=[
            ("Credit", "Credit"),
            ("Debit", "Debit"),
            ("Reward", "Reward"),
            ("Refund", "Refund"),
            ("Transfer", "Transfer"),
            ("Withdraw", "Withdraw"),
        ],
    )
    description = models.CharField(max_length=255)
    recipient = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_wallet_trans",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class MarketPurchase(models.Model):
    buyer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="market_purchases"
    )
    listing = models.ForeignKey(
        MarketListing, on_delete=models.CASCADE, related_name="purchases"
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    invoice_number = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Purchase {self.invoice_number} of {self.listing.crop_name}"


class MarketReview(models.Model):
    buyer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="market_reviews"
    )
    listing = models.ForeignKey(
        MarketListing, on_delete=models.CASCADE, related_name="reviews"
    )
    rating = models.PositiveIntegerField(default=5)
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Wishlist(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="wishlist_items"
    )
    listing = models.ForeignKey(
        MarketListing, on_delete=models.CASCADE, related_name="wishlisted_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [["user", "listing"]]


class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="cart_items")
    listing = models.ForeignKey(MarketListing, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total_price(self):
        return self.listing.price * self.quantity

    def __str__(self):
        return f"{self.user.username} - {self.listing.crop_name} ({self.quantity})"


class MarketOrder(models.Model):
    buyer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="market_orders"
    )
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=50,
        choices=[
            ("Pending", "Pending"),
            ("Confirmed", "Confirmed"),
            ("Shipped", "Shipped"),
            ("Delivered", "Delivered"),
            ("Cancelled", "Cancelled"),
        ],
        default="Pending",
    )
    tracking_id = models.CharField(max_length=50, unique=True)
    shipping_address = models.TextField()
    payment_method = models.CharField(
        max_length=50,
        choices=[
            ("Wallet", "Wallet"),
            ("COD", "Cash on Delivery / Pay on Pickup"),
            ("Online", "Online Payment"),
        ],
        default="Wallet",
    )
    payment_status = models.CharField(
        max_length=50,
        choices=[("Pending", "Pending"), ("Paid", "Paid"), ("Failed", "Failed")],
        default="Pending",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {self.tracking_id} - {self.buyer.username}"


class MarketOrderItem(models.Model):
    order = models.ForeignKey(
        MarketOrder, on_delete=models.CASCADE, related_name="items"
    )
    listing = models.ForeignKey(
        MarketListing, on_delete=models.SET_NULL, null=True, blank=True
    )
    crop_name = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.crop_name} (Order {self.order.tracking_id})"


class RentalReview(models.Model):
    renter = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="rental_reviews"
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.CASCADE, related_name="reviews"
    )
    rating = models.PositiveIntegerField(default=5)
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class LoanDocument(models.Model):
    application = models.ForeignKey(
        LoanApplication, on_delete=models.CASCADE, related_name="documents"
    )
    file = models.FileField(upload_to="loan_documents/%Y/%m/")
    document_type = models.CharField(max_length=100)
    uploaded_at = models.DateTimeField(auto_now_add=True)


class RewardPointDetail(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="reward_point_details"
    )
    points = models.IntegerField()
    reason = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SavedLocation(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="saved_locations"
    )
    name = models.CharField(max_length=200)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    state = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    village = models.CharField(max_length=100, blank=True)
    is_favorite = models.BooleanField(default=False)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_favorite", "name"]

    def __str__(self):
        return f"{self.name} ({self.user.username})"


class WeatherAlert(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="weather_alerts"
    )
    alert_type = models.CharField(max_length=100)
    severity = models.CharField(
        max_length=20,
        choices=[("info", "Info"), ("warning", "Warning"), ("danger", "Danger")],
        default="info",
    )
    temperature = models.FloatField(null=True, blank=True)
    rain_alert = models.BooleanField(default=False)
    wind_speed = models.FloatField(null=True, blank=True)
    humidity = models.FloatField(null=True, blank=True)
    location_name = models.CharField(max_length=200)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.alert_type} for {self.location_name}"


class FarmLocation(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="farm_location"
    )
    latitude = models.FloatField()
    longitude = models.FloatField()
    address = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s Farm: {self.latitude}, {self.longitude}"


class InsuranceClaim(models.Model):
    application = models.ForeignKey(
        InsuranceApplication, on_delete=models.CASCADE, related_name="claims"
    )
    farmer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="insurance_claims"
    )
    date_of_damage = models.DateField()
    latitude = models.FloatField()
    longitude = models.FloatField()
    description = models.TextField()
    status = models.CharField(
        max_length=50,
        choices=[
            ("Submitted", "Submitted"),
            ("Expert Review", "Expert Review"),
            ("Approved", "Approved"),
            ("Rejected", "Rejected"),
            ("Settled", "Settled"),
        ],
        default="Submitted",
    )
    expert_notes = models.TextField(blank=True, null=True)
    payout_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Claim #{self.id} — Application #{self.application.tracking_id}"


class ClaimImage(models.Model):
    claim = models.ForeignKey(
        InsuranceClaim, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="insurance_claims/%Y/%m/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for Claim #{self.claim.id}"
