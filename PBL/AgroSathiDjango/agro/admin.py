from django.contrib import admin

from .models import (
    ChatHistory,
    CropHistory,
    CropWatchlist,
    DiseaseReport,
    FarmerProfile,
    GovernmentScheme,
    MarketSearchHistory,
)


@admin.register(FarmerProfile)
class FarmerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "district", "state", "primary_crop", "phone")
    search_fields = ("user__username", "district", "village", "phone")


@admin.register(CropHistory)
class CropHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "crop", "soil_type", "season", "probability", "created_at")
    list_filter = ("season", "soil_type")
    search_fields = ("user__username", "crop")


@admin.register(DiseaseReport)
class DiseaseReportAdmin(admin.ModelAdmin):
    list_display = ("user", "disease", "confidence", "created_at")
    list_filter = ("disease",)
    search_fields = ("user__username", "disease")


@admin.register(MarketSearchHistory)
class MarketSearchHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "crop", "state", "district", "results_count", "created_at")
    search_fields = ("user__username", "crop", "state")


@admin.register(CropWatchlist)
class CropWatchlistAdmin(admin.ModelAdmin):
    list_display = ("user", "crop", "state", "created_at")
    search_fields = ("user__username", "crop")


@admin.register(GovernmentScheme)
class GovernmentSchemeAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "scheme_id", "is_active", "last_updated")
    list_filter = ("category", "is_active")
    search_fields = ("title", "scheme_id", "description")


@admin.register(ChatHistory)
class ChatHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "provider", "created_at")
    search_fields = ("user__username", "question", "answer")
    readonly_fields = ("created_at",)


from .models import (
    CartItem,
    Consultation,
    ConsultationImage,
    ConsultationMessage,
    CropActivity,
    Equipment,
    EquipmentImage,
    ExpertProfile,
    ForumComment,
    ForumPost,
    InsuranceApplication,
    InsurancePlan,
    LoanApplication,
    LoanDocument,
    LoanPlan,
    MarketImage,
    MarketListing,
    MarketOrder,
    MarketOrderItem,
    MarketPurchase,
    MarketReview,
    Notification,
    RentalBooking,
    RentalReview,
    RewardPointDetail,
    SavedLocation,
    Tutorial,
    Wallet,
    WalletTransaction,
    WeatherAlert,
    Wishlist,
)


@admin.register(CropActivity)
class CropActivityAdmin(admin.ModelAdmin):
    list_display = ("user", "crop_name", "activity_type", "scheduled_date", "completed")
    list_filter = ("completed", "activity_type")
    search_fields = ("user__username", "crop_name")


@admin.register(Tutorial)
class TutorialAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("title", "description")


@admin.register(ForumPost)
class ForumPostAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "created_at")
    search_fields = ("title", "author__username")


@admin.register(ForumComment)
class ForumCommentAdmin(admin.ModelAdmin):
    list_display = ("post", "author", "created_at")
    search_fields = ("author__username", "body")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "category", "is_read", "created_at")
    list_filter = ("is_read", "category")
    search_fields = ("user__username", "title", "message")


@admin.register(ExpertProfile)
class ExpertProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "specialization", "available", "rating")
    list_filter = ("available", "specialization")
    search_fields = ("user__username", "user__first_name", "specialization")


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ("title", "farmer", "expert", "status", "priority", "created_at")
    list_filter = ("status", "priority", "consultation_type")
    search_fields = ("title", "farmer__username", "expert__username")


@admin.register(ConsultationImage)
class ConsultationImageAdmin(admin.ModelAdmin):
    list_display = ("consultation", "created_at")


@admin.register(ConsultationMessage)
class ConsultationMessageAdmin(admin.ModelAdmin):
    list_display = ("consultation", "sender", "created_at")
    search_fields = ("consultation__title", "sender__username", "message")


@admin.register(MarketListing)
class MarketListingAdmin(admin.ModelAdmin):
    list_display = ("crop_name", "seller", "price", "status", "created_at")
    list_filter = ("status", "is_organic", "category")
    search_fields = ("crop_name", "seller__username", "location")


@admin.register(MarketImage)
class MarketImageAdmin(admin.ModelAdmin):
    list_display = ("listing", "created_at")


@admin.register(MarketPurchase)
class MarketPurchaseAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "buyer", "listing", "price", "created_at")


@admin.register(MarketReview)
class MarketReviewAdmin(admin.ModelAdmin):
    list_display = ("listing", "buyer", "rating", "created_at")


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "listing", "created_at")


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "category", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "owner__username")


@admin.register(EquipmentImage)
class EquipmentImageAdmin(admin.ModelAdmin):
    list_display = ("equipment",)


@admin.register(RentalBooking)
class RentalBookingAdmin(admin.ModelAdmin):
    list_display = (
        "equipment",
        "renter",
        "start_date",
        "end_date",
        "status",
        "total_price",
    )
    list_filter = ("status",)
    search_fields = ("equipment__name", "renter__username")


@admin.register(RentalReview)
class RentalReviewAdmin(admin.ModelAdmin):
    list_display = ("equipment", "renter", "rating", "created_at")


@admin.register(LoanPlan)
class LoanPlanAdmin(admin.ModelAdmin):
    list_display = ("bank", "category", "interest_rate", "max_amount", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("bank", "category")


@admin.register(LoanApplication)
class LoanApplicationAdmin(admin.ModelAdmin):
    list_display = ("tracking_id", "farmer", "plan", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("tracking_id", "farmer__username")


@admin.register(LoanDocument)
class LoanDocumentAdmin(admin.ModelAdmin):
    list_display = ("application", "document_type", "uploaded_at")


@admin.register(InsurancePlan)
class InsurancePlanAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "premium_rate", "category", "is_active")
    list_filter = ("is_active", "category")
    search_fields = ("name", "provider")


@admin.register(InsuranceApplication)
class InsuranceApplicationAdmin(admin.ModelAdmin):
    list_display = ("tracking_id", "farmer", "plan", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("tracking_id", "farmer__username")


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("user", "virtual_balance", "reward_points")
    search_fields = ("user__username",)


@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ("wallet", "amount", "transaction_type", "created_at")
    list_filter = ("transaction_type",)
    search_fields = ("wallet__user__username", "description")


@admin.register(RewardPointDetail)
class RewardPointDetailAdmin(admin.ModelAdmin):
    list_display = ("user", "points", "reason", "created_at")


@admin.register(SavedLocation)
class SavedLocationAdmin(admin.ModelAdmin):
    list_display = ("user", "name", "latitude", "longitude", "is_favorite")


@admin.register(WeatherAlert)
class WeatherAlertAdmin(admin.ModelAdmin):
    list_display = ("user", "alert_type", "severity", "location_name", "created_at")


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ("user", "listing", "quantity", "created_at")
    search_fields = ("user__username", "listing__crop_name")


@admin.register(MarketOrder)
class MarketOrderAdmin(admin.ModelAdmin):
    list_display = ("tracking_id", "buyer", "total_price", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("tracking_id", "buyer__username")


@admin.register(MarketOrderItem)
class MarketOrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "listing", "crop_name", "price", "quantity")
    search_fields = ("order__tracking_id", "crop_name")
