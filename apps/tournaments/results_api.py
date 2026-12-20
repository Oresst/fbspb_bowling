from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import DataError, IntegrityError
from django.http import JsonResponse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from pydantic import ValidationError

from .models import Tournament
from .result_import import Conflict, import_report
from .result_schema import Report


@csrf_exempt
def import_results(request, tournament_id):
    """Принимает протокол только для существующего турнира и с токеном импорта."""
    if request.method != "POST":
        return JsonResponse({"error": "Требуется POST."}, status=405, headers={"Allow": "POST"})

    token = settings.RESULTS_API_TOKEN
    if not token or not constant_time_compare(request.headers.get("Authorization", ""), f"Bearer {token}"):
        return JsonResponse({"error": "Требуется токен импорта результатов."}, status=401,
                            headers={"WWW-Authenticate": "Bearer"})

    if request.content_type != "application/json":
        return JsonResponse({"error": "Требуется application/json."}, status=415)

    try:
        if tournament_id > 2**63 - 1:
            raise Tournament.DoesNotExist

        report = Report.model_validate_json(request.body)
        result = import_report(tournament_id, report)
    except RequestDataTooBig:
        return JsonResponse({"error": "Слишком большой запрос."}, status=413)
    except Tournament.DoesNotExist:
        return JsonResponse({"error": "Турнир не найден."}, status=404)
    except Conflict as error:
        return JsonResponse(error.body, status=409)
    except ValidationError as error:
        return JsonResponse({"errors": error.errors(include_input=False, include_context=False, include_url=False)[:30]},
                            status=400)
    except ValueError as error:
        return JsonResponse({"error": str(error)}, status=400)
    except (IntegrityError, DataError):
        return JsonResponse({"error": "Нарушены ограничения БД. Весь импорт отменён."}, status=400)

    return JsonResponse(result, status=200 if report.dry_run else 201)
