"""Rutas de una empresa. Todas cuelgan de `/api/t/<empresa>/`.

El slug de la empresa lo resuelve `tenants.middleware.TenantMiddleware` antes de
llegar a la vista; la pertenencia del usuario la comprueba `api.permissions`.
Lo que no pertenece a una empresa (estado y autenticación) está en `global_urls`.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .attendance import AttendanceViewSet
from .billing import BillingStatusView
from .dashboard import DashboardView
from .employees import EmployeeViewSet
from .geocode import AddressReverseView, AddressSearchView
from .legal import CompanyLegalParametersView
from .finance import ExpenseViewSet, FinanceOverviewView, IncomeViewSet, ProjectFinanceSummaryView
from .payroll import PayrollLineAdjustView, PayrollPeriodViewSet
from .manual_scan import ManualScanContextView, ManualScanView
from .novelties import NoveltyViewSet
from .projects import ProjectViewSet
from .assets import AssetViewSet
from .letterhead import LetterheadPreviewView, LetterheadView
from .ppe import PpeDeliveryViewSet
from .purchases import (
    PurchaseCategoryViewSet,
    PurchaseOverviewView,
    PurchaseViewSet,
    SupplierViewSet,
)
from .reports import (
    AttendanceReportView,
    BenefitsReportView,
    EmploymentCertificateView,
    FinanceLedgerReportView,
    FinanceReportView,
    PayrollReportView,
    PayslipBundleView,
    PayslipView,
)
from .scan import ScanContextView, ScanView
from .users import (
    SupervisorListView,
    UserDetailView,
    UserListCreateView,
    UserResetPasswordView,
)

router = DefaultRouter()
router.include_root_view = False
router.register("employees", EmployeeViewSet, basename="employee")
router.register("projects", ProjectViewSet, basename="project")
router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("payroll/periods", PayrollPeriodViewSet, basename="payroll-period")
router.register("payroll/novelties", NoveltyViewSet, basename="payroll-novelty")
router.register("purchases", PurchaseViewSet, basename="purchase")
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("purchase-categories", PurchaseCategoryViewSet, basename="purchase-category")
router.register("assets", AssetViewSet, basename="asset")
router.register("ppe-deliveries", PpeDeliveryViewSet, basename="ppe-delivery")
router.register("finance/incomes", IncomeViewSet, basename="finance-income")
router.register("finance/expenses", ExpenseViewSet, basename="finance-expense")

urlpatterns = [
    path("scan/<slug:slug>/", ScanView.as_view(), name="api-scan"),
    path("scan/<slug:slug>/context/", ScanContextView.as_view(), name="api-scan-context"),
    path("attendance/manual/context/", ManualScanContextView.as_view(), name="api-manual-context"),
    path("attendance/manual/", ManualScanView.as_view(), name="api-manual-scan"),
    path("payroll/lines/<int:pk>/adjust/", PayrollLineAdjustView.as_view(), name="payroll-line-adjust"),
    path("finance/overview/", FinanceOverviewView.as_view(), name="api-finance-overview"),
    path(
        "purchases/overview/",
        PurchaseOverviewView.as_view(),
        name="api-purchases-overview",
    ),
    path("projects/<int:pk>/finance/", ProjectFinanceSummaryView.as_view(), name="api-project-finance"),
    path("reports/payroll/<int:pk>/<str:fmt>/", PayrollReportView.as_view(), name="report-payroll"),
    path("reports/payslip/<int:pk>/", PayslipView.as_view(), name="report-payslip"),
    path(
        "reports/payslips/<int:pk>/",
        PayslipBundleView.as_view(),
        name="report-payslips",
    ),
    path("reports/attendance/<str:fmt>/", AttendanceReportView.as_view(), name="report-attendance"),
    path("reports/benefits/<str:fmt>/", BenefitsReportView.as_view(), name="report-benefits"),
    path(
        "reports/certificate/<int:pk>/",
        EmploymentCertificateView.as_view(),
        name="report-certificate",
    ),
    path("reports/finance/ledger/<str:fmt>/", FinanceLedgerReportView.as_view(), name="report-finance-ledger"),
    path("reports/finance/<int:pk>/<str:fmt>/", FinanceReportView.as_view(), name="report-finance"),
    path("geocode/search/", AddressSearchView.as_view(), name="api-geocode-search"),
    path("geocode/reverse/", AddressReverseView.as_view(), name="api-geocode-reverse"),
    path("dashboard/", DashboardView.as_view(), name="api-dashboard"),
    path("billing/status/", BillingStatusView.as_view(), name="api-billing-status"),
    path(
        "legal/parameters/",
        CompanyLegalParametersView.as_view(),
        name="api-legal-parameters",
    ),
    path("letterhead/", LetterheadView.as_view(), name="api-letterhead"),
    path(
        "letterhead/preview/",
        LetterheadPreviewView.as_view(),
        name="api-letterhead-preview",
    ),
    path("users/supervisors/", SupervisorListView.as_view(), name="api-supervisors"),
    path("users/", UserListCreateView.as_view(), name="api-users"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="api-user-detail"),
    path("users/<int:pk>/reset-password/", UserResetPasswordView.as_view(), name="api-user-reset"),
    path("", include(router.urls)),
]
