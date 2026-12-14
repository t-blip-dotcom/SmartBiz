from datetime import date
from decimal import Decimal

from rest_framework.response import Response
from rest_framework.views import APIView

from core.dates import date_range, parse_date

from . import analytics as A
from .rules import build_insights


def jsonable(x):
    if isinstance(x, Decimal):
        return float(x)
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, list):
        return [jsonable(v) for v in x]
    return x


def month_to_date():
    today = date.today()
    return today.replace(day=1), today


class DashboardView(APIView):
    required_perms = {"*": "view_finances"}

    def get(self, request):
        b = request.business
        f, t, _, _ = date_range(request, *month_to_date())
        group = A.pick_group(f, t, request.query_params.get("group"))
        return Response(jsonable({
            "period": {"from": f.isoformat(), "to": t.isoformat(), "group": group, "label": A.period_label(f, t)},
            "summary": A.summary(b, f, t),
            "series": A.time_series(b, f, t, group),
            "revenue_by_service": A.revenue_by_service(b, f, t),
            "expenses_by_category": A.expenses_by_category(b, f, t),
            "payment_methods": A.payment_methods(b, f, t),
        }))


class InsightsView(APIView):
    required_perms = {"*": "view_insights"}

    def get(self, request):
        b = request.business
        f, t, _, _ = date_range(request, *month_to_date())
        data = build_insights(b, f, t)
        data["monthly"] = A.monthly_profitability(b, t)
        return Response(jsonable(data))
