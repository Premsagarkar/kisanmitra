from django.urls import path

from . import views

urlpatterns = [
    # Public
    path("", views.home, name="home"),
    path("api/public/preview/", views.public_preview, name="public_preview"),
    path("i18n/set-language/", views.set_language, name="set_language"),
    # Authentication
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    # Protected pages
    path("dashboard/", views.dashboard, name="dashboard"),
    path("smart/", views.smart_advisory, name="smart_advisory"),
    path("disease/", views.disease_detection_page, name="disease_detection_page"),
    path("soil/", views.soil_analysis_page, name="soil_analysis_page"),
    path("weather/", views.weather_page, name="weather_page"),
    path("weather/location/add/", views.add_saved_location, name="add_saved_location"),
    path(
        "weather/location/<int:pk>/edit/",
        views.edit_saved_location,
        name="edit_saved_location",
    ),
    path(
        "weather/location/<int:pk>/delete/",
        views.delete_saved_location,
        name="delete_saved_location",
    ),
    path(
        "weather/location/<int:pk>/default/",
        views.set_default_location,
        name="set_default_location",
    ),
    path(
        "weather/alerts/<int:pk>/delete/",
        views.delete_weather_alert,
        name="delete_weather_alert",
    ),
    path(
        "weather/alerts/<int:pk>/read/",
        views.mark_weather_alert_read,
        name="mark_weather_alert_read",
    ),
    path("market/", views.market_page, name="market_page"),
    path("chatbot/", views.chatbot_page, name="chatbot_page"),
    path("schemes/", views.schemes_page, name="schemes_page"),
    path("reports/", views.reports_page, name="reports_page"),
    path("settings/", views.settings_page, name="settings_page"),
    # New Features
    path("location/", views.farm_location, name="farm_location"),
    path("calendar/", views.calendar_page, name="calendar_page"),
    path("tutorials/", views.tutorials_page, name="tutorials_page"),
    path("tutorials/<int:pk>/", views.tutorial_detail, name="tutorial_detail"),
    path("community/", views.community_feed, name="community_feed"),
    path("community/<int:pk>/", views.post_detail, name="post_detail"),
    path("notifications/", views.notifications_page, name="notifications_page"),
    path("api/migrate/", views.trigger_migrations, name="trigger_migrations"),
    path("api/fix_videos/", views.fix_videos, name="fix_videos"),
    path(
        "consultation/request/", views.consultation_request, name="consultation_request"
    ),
    path(
        "consultation/history/", views.consultation_history, name="consultation_history"
    ),
    path(
        "consultation/<int:pk>/", views.consultation_detail, name="consultation_detl"
    ),  # Matching 'consultation_detl' template usage
    path(
        "consultation/<int:pk>/message/",
        views.send_consultation_message,
        name="send_consultation_message",
    ),
    path(
        "consultation/<int:pk>/resolve/",
        views.resolve_consultation,
        name="resolve_consultation",
    ),
    path("expert/dashboard/", views.expert_dashboard, name="expert_dashboard"),
    path(
        "expert/action/<int:pk>/<str:action>/",
        views.expert_consultation_action,
        name="expert_consultation_action",
    ),
    # Enterprise Modules
    path("marketplace/", views.marketplace_list, name="marketplace_list"),
    path("marketplace/create/", views.marketplace_create, name="marketplace_create"),
    path("marketplace/cart/", views.marketplace_cart, name="marketplace_cart"),
    path("marketplace/cart/add/<int:pk>/", views.cart_add, name="cart_add"),
    path("marketplace/cart/remove/<int:pk>/", views.cart_remove, name="cart_remove"),
    path("marketplace/cart/update/<int:pk>/", views.cart_update, name="cart_update"),
    path(
        "marketplace/checkout/", views.marketplace_checkout, name="marketplace_checkout"
    ),
    path(
        "marketplace/my-listings/",
        views.marketplace_my_listings,
        name="marketplace_my_listings",
    ),
    path(
        "marketplace/my-orders/",
        views.marketplace_my_orders,
        name="marketplace_my_orders",
    ),
    path("marketplace/orders/<int:pk>/", views.track_order, name="track_order"),
    path("marketplace/<int:pk>/", views.marketplace_detail, name="marketplace_detail"),
    path("marketplace/<int:pk>/edit/", views.marketplace_edit, name="marketplace_edit"),
    path(
        "marketplace/<int:pk>/delete/",
        views.marketplace_delete,
        name="marketplace_delete",
    ),
    path(
        "marketplace/<int:pk>/deactivate/",
        views.marketplace_deactivate,
        name="marketplace_deactivate",
    ),
    path(
        "marketplace/<int:pk>/activate/",
        views.marketplace_activate,
        name="marketplace_activate",
    ),
    path(
        "marketplace/<int:pk>/out-of-stock/",
        views.marketplace_out_of_stock,
        name="marketplace_out_of_stock",
    ),
    path("marketplace/<int:pk>/buy/", views.marketplace_buy, name="marketplace_buy"),
    path(
        "marketplace/<int:pk>/wishlist/", views.toggle_wishlist, name="toggle_wishlist"
    ),
    path("equipment/", views.equipment_list, name="equipment_list"),
    path("equipment/create/", views.equipment_create, name="equipment_create"),
    path("equipment/<int:pk>/", views.equipment_detail, name="equipment_detail"),
    path(
        "equipment/booking/<int:pk>/approve/",
        views.approve_booking,
        name="approve_booking",
    ),
    path(
        "equipment/booking/<int:pk>/reject/",
        views.reject_booking,
        name="reject_booking",
    ),
    path("loans/", views.loan_center, name="loan_center"),
    path("loans/<int:pk>/emi/", views.download_emi_pdf, name="download_emi_pdf"),
    path("insurance/", views.insurance_center, name="insurance_center"),
    path("insurance/claim/", views.file_insurance_claim, name="file_insurance_claim"),
    path(
        "insurance/<int:pk>/policy/",
        views.download_policy_pdf,
        name="download_policy_pdf",
    ),
    path("wallet/", views.wallet_dashboard, name="wallet_dashboard"),
    path("wallet/set-pin/", views.wallet_set_pin, name="wallet_set_pin"),
    path("wallet/withdraw/", views.wallet_withdraw, name="wallet_withdraw"),
    path("wallet/transfer/", views.wallet_transfer, name="wallet_transfer"),
    path("wallet/redeem/", views.wallet_redeem_rewards, name="wallet_redeem_rewards"),
    path(
        "wallet/statement/<str:fmt>/",
        views.download_wallet_statement,
        name="download_wallet_statement",
    ),
    path("orders/", views.unified_orders, name="unified_orders"),
    path("notifications/", views.notifications_page, name="notifications_page"),
    path(
        "notifications/<int:pk>/read/",
        views.mark_notification_read,
        name="mark_notification_read",
    ),
    path("notifications/read-all/", views.mark_all_read, name="mark_all_read"),
    path(
        "notifications/<int:pk>/delete/",
        views.delete_notification,
        name="delete_notification",
    ),
    path(
        "api/notifications/unread/",
        views.api_unread_notifications,
        name="api_unread_notifications",
    ),
    path(
        "enterprise-admin/",
        views.enterprise_admin_dashboard,
        name="enterprise_admin_dashboard",
    ),
    # API (trailing slashes — avoids POST redirect issues)
    path("api/run-migrations/", views.temp_run_migrations, name="temp_run_migrations"),
    path("api/save-location/", views.save_farm_location, name="save_farm_location"),
    path("api/schemes/", views.schemes, name="schemes"),
    path("api/schemes", views.schemes),
    path("api/crop-advisory/", views.crop_advisory, name="crop_advisory"),
    path("api/crop-advisory", views.crop_advisory),
    path("api/detect-disease/", views.detect_disease, name="detect_disease"),
    path("api/detect-disease", views.detect_disease),
    path("api/soil-analysis/", views.soil_analysis, name="soil_analysis"),
    path("api/soil-analysis", views.soil_analysis),
    path("api/weather/", views.weather_api, name="weather_api"),
    path("api/market-prices/", views.market_prices_api, name="market_prices_api"),
    path("api/market-prices", views.market_prices_api),
    path(
        "api/market-prices/export/", views.market_export_csv, name="market_export_csv"
    ),
    path(
        "api/market-watchlist/", views.market_watchlist_api, name="market_watchlist_api"
    ),
    path("api/chat/", views.chat_api, name="chat_api"),
    path("api/chatbot/", views.chatbot_api, name="chatbot_api"),
    path("api/chatbot", views.chatbot_api),
    path("api/chat/history/", views.chat_history_api, name="chat_history_api"),
    path("api/tts/", views.tts_api, name="tts_api"),
    path("yield/", views.yield_prediction_page, name="yield_prediction_page"),
    path(
        "api/yield-prediction/", views.api_yield_prediction, name="api_yield_prediction"
    ),
    path(
        "schemes/eligibility/",
        views.scheme_eligibility_page,
        name="scheme_eligibility_page",
    ),
    path(
        "api/schemes/eligibility/",
        views.api_scheme_eligibility,
        name="api_scheme_eligibility",
    ),
    path(
        "api/schemes/favorite/",
        views.toggle_favorite_scheme,
        name="toggle_favorite_scheme",
    ),
    path("api/status/", views.api_status, name="api_status"),
    path("pricing/", views.pricing_view, name="pricing"),
    path(
        "api/razorpay/create-order/",
        views.create_razorpay_order_api,
        name="create_razorpay_order_api",
    ),
    path(
        "api/razorpay/verify-payment/",
        views.verify_razorpay_payment_api,
        name="verify_razorpay_payment_api",
    ),
    path("privacy/", views.privacy_view, name="privacy"),
    path("terms/", views.terms_view, name="terms"),
    path("about/", views.about_view, name="about"),
    path("how-it-works/", views.how_it_works_view, name="how_it_works"),
    path("contact/", views.contact_view, name="contact_page"),
    path(
        "admin/loans/<int:pk>/status/",
        views.admin_update_loan_status,
        name="admin_update_loan_status",
    ),
    path(
        "admin/insurance/<int:pk>/status/",
        views.admin_update_insurance_status,
        name="admin_update_insurance_status",
    ),
    path(
        "admin/claims/<int:pk>/status/",
        views.admin_update_claim_status,
        name="admin_update_claim_status",
    ),
    path(
        "admin/insurance/plan/create/",
        views.admin_create_insurance_plan,
        name="admin_create_insurance_plan",
    ),
    path(
        "admin/insurance/plan/<int:pk>/edit/",
        views.admin_edit_insurance_plan,
        name="admin_edit_insurance_plan",
    ),
    path(
        "admin/insurance/plan/<int:pk>/delete/",
        views.admin_delete_insurance_plan,
        name="admin_delete_insurance_plan",
    ),
    path(
        "consultations/<int:pk>/prescription/",
        views.download_prescription_pdf,
        name="download_prescription_pdf",
    ),
    path(
        "consultations/<int:pk>/review/",
        views.submit_consultation_review,
        name="submit_consultation_review",
    ),
]
