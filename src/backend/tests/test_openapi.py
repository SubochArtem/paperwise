import json

import pytest

from app.openapi import main


def test_openapi_uses_route_names_as_operation_ids(capsys: pytest.CaptureFixture[str]) -> None:
    main()

    schema = json.loads(capsys.readouterr().out)
    assert schema["paths"]["/api/health"]["get"]["operationId"] == "health"
