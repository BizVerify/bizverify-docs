"""Exercise the published example offline with Python SDK 0.4.0 installed."""
import ast
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

GUIDE = Path(__file__).resolve().parents[1] / "src/content/docs/guides/python-supplier-verification.mdx"
EXAMPLE = GUIDE.read_text().split("```python\n", 1)[1].split("```", 1)[0]
JOB = str(uuid4())
CHECK = str(uuid4())


class SupplierExample(unittest.TestCase):
    def invoke(self, status, payload, poll=False):
        env = dict(BIZVERIFY_API_KEY="demo", SUPPLIER_NAME="Example LLC",
                   SUPPLIER_STATE="us-fl", CHECK_ID=CHECK)
        args = ["supplier.py"] + (["status", JOB] if poll else ["submit"])
        output = io.StringIO()
        with patch.dict(os.environ, env), patch.object(sys, "argv", args), redirect_stdout(output), \
                patch.object(httpx.Client, "request", return_value=httpx.Response(status, json=payload)) as send:
            exec(compile(EXAMPLE, str(GUIDE), "exec"), {"__name__": "__main__"})
        send.assert_called_once()
        method, url = send.call_args.args
        if poll:
            self.assertEqual(method, "GET")
            self.assertTrue(url.endswith("/v1/verify/status/" + JOB))
        else:
            self.assertEqual(method, "POST")
            self.assertTrue(url.endswith("/v1/verify"))
            self.assertEqual(send.call_args.kwargs["headers"]["Idempotency-Key"], CHECK)
            self.assertEqual(json.loads(send.call_args.kwargs["content"]), {
                "jurisdiction": "us-fl", "entity_name": "Example LLC", "verification_level": "quick",
            })
        return ast.literal_eval(output.getvalue())

    def test_registration_status_is_separate_from_job_status(self):
        for poll in (False, True):
            record = self.invoke(200, {"status": "completed", "data": {
                "entity_name": "Example LLC", "status": "inactive",
            }}, poll)
            self.assertEqual(record["action"], "compare_record")
            self.assertEqual(record["registration_status"], "inactive")

    def test_resume_without_resubmitting(self):
        expected = {"action": "poll", "job_id": JOB}
        self.assertEqual(self.invoke(202, {"status": "pending", "job_id": JOB}), expected)
        self.assertEqual(self.invoke(200, {"status": "running"}, True), expected)
        self.assertEqual(self.invoke(202, {"status": "pending"})["action"], "review_incomplete_response")

    def test_no_match_is_distinct_from_missing_job_and_inconclusive_results(self):
        absent = {"error": {"code": "ENTITY_NOT_FOUND"}}
        self.assertEqual(self.invoke(404, absent)["action"], "confirm_name_and_state")
        self.assertEqual(self.invoke(404, absent, True)["action"], "review_poll_error")
        failed = {"status": "failed", "error_code": "ENTITY_NOT_FOUND"}
        self.assertEqual(self.invoke(200, failed, True)["action"], "confirm_name_and_state")
        self.assertEqual(self.invoke(200, {"status": "failed"}, True)["action"], "review_error")
        for code in ("ABSENCE_UNCONFIRMED", "TOO_MANY_MATCHES"):
            self.assertEqual(self.invoke(422, {"error": {"code": code}})["action"], "review_error")


if __name__ == "__main__":
    unittest.main()
