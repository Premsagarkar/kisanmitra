from django import forms
from django.apps import apps
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import FarmerProfile


class FarmerRegistrationForm(UserCreationForm):
    """Registration with farmer-specific fields."""

    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=50, required=False, label="Full name")
    phone = forms.CharField(max_length=15, required=False, label="Mobile number")
    village = forms.CharField(max_length=100, required=False)
    district = forms.CharField(max_length=100, required=False)
    state = forms.CharField(max_length=100, required=False)
    primary_crop = forms.CharField(max_length=80, required=False, label="Main crop")

    class Meta:
        model = User
        fields = ("username", "first_name", "email", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Allow non-JS clients to omit hidden username; clean_username derives it
        self.fields["username"].required = False

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            email = (self.data.get("email") or "").strip()
            phone = (self.data.get("phone") or "").strip()
            username = email or phone
        if not username:
            raise forms.ValidationError("Please provide a mobile number or email.")
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("An account with this username already exists.")
        return username

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        # Reject duplicate mobile numbers so PhoneEmailBackend maps 1:1 to a user
        if phone and FarmerProfile.objects.filter(phone=phone).exists():
            raise forms.ValidationError(
                "An account with this mobile number already exists."
            )
        return phone

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip()
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data.get("first_name", "")
        if commit:
            user.save()
            FarmerProfile.objects.create(
                user=user,
                phone=self.cleaned_data.get("phone", ""),
                village=self.cleaned_data.get("village", ""),
                district=self.cleaned_data.get("district", ""),
                state=self.cleaned_data.get("state", ""),
                primary_crop=self.cleaned_data.get("primary_crop", ""),
            )
        return user


class FarmerProfileForm(forms.ModelForm):
    """Edit farmer profile."""

    first_name = forms.CharField(max_length=50, required=False, label="Full name")
    email = forms.EmailField(required=False)

    class Meta:
        model = FarmerProfile
        fields = (
            "phone",
            "village",
            "district",
            "state",
            "primary_crop",
            "farm_size_acres",
            "preferred_language",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["preferred_language"].widget = forms.Select(
            choices=getattr(settings, "LANGUAGES", [("en", "English")])
        )
        if self.instance and self.instance.user:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["email"].initial = self.instance.user.email

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.first_name = self.cleaned_data.get("first_name", user.first_name)
        user.email = self.cleaned_data.get("email", user.email)
        if commit:
            user.save()
            profile.save()
        return profile


from .models import Consultation


class ConsultationRequestForm(forms.ModelForm):
    """Form to request an expert consultation."""

    expert_id = forms.IntegerField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Consultation
        fields = [
            "crop_type",
            "priority",
            "title",
            "description",
            "preferred_date",
            "preferred_time_slot",
            "consultation_type",
        ]
        widgets = {
            "preferred_date": forms.DateInput(attrs={"type": "date"}),
        }


from .models import (
    Equipment,
    InsuranceApplication,
    InsurancePlan,
    LoanApplication,
    LoanDocument,
    LoanPlan,
    MarketListing,
    MarketReview,
    RentalBooking,
    RentalReview,
    WalletTransaction,
)


class MarketListingForm(forms.ModelForm):
    class Meta:
        model = MarketListing
        fields = [
            "crop_name",
            "quantity",
            "price",
            "location",
            "description",
            "category",
            "is_organic",
            "status",
            "contact_details",
            "stock",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_price(self):
        price = self.cleaned_data.get("price")
        if price is not None and price <= 0:
            raise forms.ValidationError("Price must be a positive number.")
        return price

    def clean_stock(self):
        stock = self.cleaned_data.get("stock")
        if stock is not None and stock < 0:
            raise forms.ValidationError("Stock cannot be negative.")
        return stock

    def clean_category(self):
        category = self.cleaned_data.get("category")
        valid_categories = {
            "Seeds",
            "Fertilizers",
            "Pesticides",
            "Grains",
            "Vegetables",
            "Fruits",
        }
        if category not in valid_categories:
            raise forms.ValidationError(
                f"Invalid category. Must be one of: {', '.join(valid_categories)}."
            )
        return category


class MarketReviewForm(forms.ModelForm):
    class Meta:
        model = MarketReview
        fields = ["rating", "comment"]


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = [
            "name",
            "category",
            "daily_rate",
            "security_deposit",
            "description",
            "location",
            "is_active",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }


class RentalBookingForm(forms.ModelForm):
    class Meta:
        model = RentalBooking
        fields = ["start_date", "end_date"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class RentalReviewForm(forms.ModelForm):
    class Meta:
        model = RentalReview
        fields = ["rating", "comment"]


class LoanApplicationForm(forms.ModelForm):
    class Meta:
        model = LoanApplication
        fields = ["plan"]


class LoanDocumentForm(forms.ModelForm):
    class Meta:
        model = LoanDocument
        fields = ["file", "document_type"]


class InsuranceApplicationForm(forms.ModelForm):
    class Meta:
        model = InsuranceApplication
        fields = ["plan"]


class InsurancePlanForm(forms.ModelForm):
    class Meta:
        model = InsurancePlan
        fields = [
            "provider",
            "name",
            "premium_rate",
            "category",
            "coverage",
            "benefits",
            "eligibility",
            "claim_process",
            "is_active",
        ]
        widgets = {
            "coverage": forms.Textarea(attrs={"rows": 3}),
            "benefits": forms.Textarea(attrs={"rows": 3}),
            "eligibility": forms.Textarea(attrs={"rows": 3}),
            "claim_process": forms.Textarea(attrs={"rows": 3}),
        }


class WalletDepositForm(forms.Form):
    amount = forms.DecimalField(max_digits=10, decimal_places=2, min_value=1.00)
    description = forms.CharField(
        max_length=255, required=False, initial="Simulated Deposit"
    )


from .models import SavedLocation


class SavedLocationForm(forms.ModelForm):
    class Meta:
        model = SavedLocation
        fields = [
            "name",
            "latitude",
            "longitude",
            "state",
            "district",
            "village",
            "is_favorite",
        ]
