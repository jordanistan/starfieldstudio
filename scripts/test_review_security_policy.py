#!/usr/bin/env python3
"""Offline policy checks for the Starfield review-security workflow."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/review-security.yml"
CHECKOUT_SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
GITLEAKS_SHA = "e0c47f4f8be36e29cdc102c57e68cb5cbf0e8d1e"
CODEQL_SHA = "915412ff23e8b7659517e607487dbeae018f2934"
EXPECTED_WORKFLOW = f"""name: Domain studio security
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
  workflow_dispatch:
  schedule:
    - cron: '41 1 * * 2'
permissions:
  contents: read
jobs:
  secrets:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA} # v7
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Scan repository history for secrets
        uses: gitleaks/gitleaks-action@{GITLEAKS_SHA} # v3.0.0
        env:
          GITHUB_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
          GITLEAKS_ENABLE_COMMENTS: 'false'
          GITLEAKS_ENABLE_UPLOAD_ARTIFACT: 'false'
  codeql:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    permissions:
      contents: read
      security-events: write
      actions: read
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA} # v7
        with:
          persist-credentials: false
      - uses: github/codeql-action/init@{CODEQL_SHA} # v4.39.5
        with:
          languages: javascript-typescript, python
          build-mode: none
      - uses: github/codeql-action/analyze@{CODEQL_SHA} # v4.39.5
"""


class ReviewSecurityPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_complete_workflow_contract_is_exact(self) -> None:
        self.assertEqual(WORKFLOW.read_bytes(), EXPECTED_WORKFLOW.encode("utf-8"))

    def test_triggers_are_bounded(self) -> None:
        triggers = self.workflow.split("on:\n", 1)[1].split("\npermissions:\n", 1)[0]
        self.assertEqual(
            triggers,
            "  pull_request:\n"
            "    branches: [main]\n"
            "  push:\n"
            "    branches: [main]\n"
            "  workflow_dispatch:\n"
            "  schedule:\n"
            "    - cron: '41 1 * * 2'",
        )
        self.assertNotIn("pull_request_target", self.workflow)

    def test_actions_are_immutable_and_checkouts_are_safe(self) -> None:
        self.assertEqual(
            self.workflow.count(f"uses: actions/checkout@{CHECKOUT_SHA}"), 2
        )
        self.assertEqual(self.workflow.count("persist-credentials: false"), 2)
        self.assertEqual(
            self.workflow.count(f"uses: gitleaks/gitleaks-action@{GITLEAKS_SHA}"), 1
        )
        self.assertEqual(
            self.workflow.count(f"uses: github/codeql-action/init@{CODEQL_SHA}"), 1
        )
        self.assertEqual(
            self.workflow.count(f"uses: github/codeql-action/analyze@{CODEQL_SHA}"), 1
        )
        uses = re.findall(
            r"^[ \t]*(?:- )?uses:[ \t]*([^\s#]+)", self.workflow, re.MULTILINE
        )
        self.assertEqual(len(uses), 5)
        self.assertTrue(all(re.search(r"@[0-9a-f]{40}$", use) for use in uses))

    def test_permissions_and_outputs_are_bounded(self) -> None:
        self.assertEqual(self.workflow.count("permissions:\n  contents: read"), 1)
        self.assertNotRegex(
            self.workflow, re.compile(r"\b(?:contents|actions): write\b")
        )
        self.assertEqual(self.workflow.count("security-events: write"), 1)
        self.assertEqual(self.workflow.count("GITLEAKS_ENABLE_COMMENTS: 'false'"), 1)
        self.assertEqual(
            self.workflow.count("GITLEAKS_ENABLE_UPLOAD_ARTIFACT: 'false'"), 1
        )

    def test_jobs_are_time_bounded_and_analysis_scope_is_explicit(self) -> None:
        self.assertEqual(self.workflow.count("timeout-minutes: 10"), 1)
        self.assertEqual(self.workflow.count("timeout-minutes: 20"), 1)
        self.assertEqual(
            self.workflow.count("languages: javascript-typescript, python"), 1
        )
        self.assertEqual(self.workflow.count("build-mode: none"), 1)


if __name__ == "__main__":
    unittest.main()
