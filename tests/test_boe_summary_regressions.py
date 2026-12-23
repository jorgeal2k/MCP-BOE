"""Regression tests for the daily BOE summary."""

import copy
import unittest
from unittest.mock import AsyncMock, MagicMock

from mcp_boe.models.boe_models import APIError
from mcp_boe.tools.summaries import SummaryTools


def _document(number):
    return {
        "identificador": f"BOE-A-2024-{number}",
        "titulo": f"Documento {number}",
        "url_pdf": {"texto": f"https://www.boe.es/{number}.pdf", "szKBytes": "10"},
    }


def _summary():
    return {
        "diario": [
            {
                "numero": "1",
                "seccion": [
                    {
                        "codigo": "1",
                        "nombre": "Sección 1",
                        "departamento": [
                            {
                                "codigo": "A",
                                "nombre": "Departamento A",
                                "item": _document(1),
                                "epigrafe": {
                                    "nombre": "Epígrafe",
                                    "item": [_document(2), _document(3)],
                                },
                            },
                            {
                                "codigo": "B",
                                "nombre": "Departamento B",
                                "item": _document(4),
                            },
                        ],
                    },
                    {
                        "codigo": "3",
                        "nombre": "Sección 3",
                        "departamento": {
                            "codigo": "A",
                            "nombre": "Departamento A",
                            "item": _document(5),
                        },
                    },
                ],
            },
            {
                "numero": "2",
                "seccion": {
                    "codigo": "1",
                    "nombre": "Sección 1",
                    "departamento": {
                        "codigo": "A",
                        "nombre": "Departamento A",
                        "item": _document(6),
                    },
                },
            },
        ]
    }


class BOESummaryFormattingTests(unittest.TestCase):
    def setUp(self):
        self.tools = SummaryTools(None)
        self.data = _summary()

    def render(self, limit, section="all", department=None, pdf=True):
        return self.tools._format_boe_summary(
            self.data, "20240529", section, department, pdf, limit
        )

    def test_limit_counts_complete_documents_and_omissions(self):
        for limit in (1, 2, 3, 4, 5):
            with self.subTest(limit=limit):
                text = self.render(limit)
                self.assertEqual(text.count("  - ID: "), limit)
                self.assertIn(f"**Total mostrado:** {limit} documento(s)", text)
                self.assertIn(f"Se omitieron {6 - limit} documentos", text)
                for number in range(1, limit + 1):
                    self.assertIn(f"BOE-A-2024-{number}", text)
                    self.assertIn(f"https://www.boe.es/{number}.pdf", text)
                self.assertNotIn(f"BOE-A-2024-{limit + 1}", text)

    def test_exact_limit_and_unlimited_results_do_not_claim_omissions(self):
        for limit in (6, 10):
            with self.subTest(limit=limit):
                text = self.render(limit)
                self.assertEqual(text.count("  - ID: "), 6)
                self.assertIn("**Total mostrado:** 6 documento(s)", text)
                self.assertNotIn("Se omitieron", text)

    def test_filters_apply_before_counting_and_limiting(self):
        text = self.render(2, section="1", department="A", pdf=False)
        self.assertEqual(text.count("  - ID: "), 2)
        self.assertIn("Se omitieron 2 documentos", text)
        self.assertNotIn("Departamento B", text)
        self.assertNotIn("Sección 3", text)
        self.assertNotIn("  - PDF:", text)
        self.assertIn("Epígrafe: Epígrafe", text)

    def test_department_filter_reports_no_matches(self):
        text = self.render(10, department="missing")
        self.assertIn("No se encontraron documentos del departamento missing", text)
        self.assertNotIn("Total mostrado", text)

    def test_formatter_does_not_modify_source_documents(self):
        original = copy.deepcopy(self.data)
        self.render(10)
        self.assertEqual(self.data, original)

    def test_empty_summary(self):
        text = self.tools._format_boe_summary(
            {"diario": []}, "20240529", "all", None, False, 10
        )
        self.assertIn("No se encontraron documentos en este BOE.", text)


class BOESummaryErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_404_explains_unavailable_date_without_claiming_certainty(self):
        client = MagicMock()
        client.get_boe_summary = AsyncMock(
            side_effect=APIError(codigo=404, mensaje="Error HTTP 404")
        )
        result = await SummaryTools(client).get_boe_summary({"date": "20261211"})
        self.assertIn("20261211", result[0].text)
        self.assertIn("HTTP 404", result[0].text)
        self.assertIn("Puede que", result[0].text)
        client.get_boe_summary.assert_awaited_once_with("20261211")

    async def test_other_http_errors_are_not_described_as_unpublished(self):
        client = MagicMock()
        client.get_boe_summary = AsyncMock(
            side_effect=APIError(codigo=503, mensaje="Error HTTP 503")
        )
        result = await SummaryTools(client).get_boe_summary({"date": "20261211"})
        self.assertIn("Error HTTP 503", result[0].text)
        self.assertNotIn("Puede que", result[0].text)


if __name__ == "__main__":
    unittest.main()
