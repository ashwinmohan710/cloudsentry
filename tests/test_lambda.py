import importlib.util
import os
from pathlib import Path
from unittest import mock


def test_alert_is_archived_to_s3():
    path = Path(__file__).parents[1] / "infra" / "lambda" / "archive_alert.py"
    spec = importlib.util.spec_from_file_location("archive_alert", path)
    module = importlib.util.module_from_spec(spec)
    with mock.patch("boto3.client") as client:
        spec.loader.exec_module(module)
        with mock.patch.dict(os.environ, {"ARCHIVE_BUCKET": "bucket"}):
            event = {"Records": [{"Sns": {"MessageId": "m1", "Message": "{}"}}]}
            assert module.handler(event, None) == {"archived": 1}
    stored = client.return_value.put_object.call_args.kwargs
    assert stored["Bucket"] == "bucket" and stored["Key"].endswith("/m1.json")
