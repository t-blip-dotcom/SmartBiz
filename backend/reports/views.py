from rest_framework.response import Response
from rest_framework.views import APIView

from core.dates import date_range
from core.exceptions import DomainError
from insights.views import jsonable, month_to_date

from .builders import REPORTS
from .renderers import to_pdf, to_xlsx


class ReportView(APIView):
    required_perms = {"*": "view_reports"}

    def get(self, request, name):
        if name not in REPORTS:
            raise DomainError("Unknown report.")
        f, t, _, _ = date_range(request, *month_to_date())
        rep = REPORTS[name](request.business, f, t)
        fmt = request.query_params.get("format", "json")
        fname = f"{request.business.slug}-{name}-{f}-to-{t}"
        if fmt == "pdf":
            return to_pdf(rep, request.business.name, fname)
        if fmt == "xlsx":
            return to_xlsx(rep, request.business.name, fname)
        return Response(jsonable(rep))
