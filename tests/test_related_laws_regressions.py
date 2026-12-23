from unittest.mock import AsyncMock

import pytest

from mcp_boe.tools.legislation import LegislationTools


@pytest.fixture
def tools():
    client = AsyncMock()
    client.get_law_by_id.return_value = {
        "data": {
            "referencias": {
                "anteriores": [{
                    "anterior": [
                        {"id_norma": "BOE-A-1985-8402", "relacion": {"texto": "DEROGA"}, "texto": "arts. 8 y 9"},
                        {"id_norma": "BOE-A-1990-1234", "relacion": {"texto": "MODIFICA"}, "texto": "art. 1"},
                    ]
                }],
                "posteriores": [{
                    "posterior": [
                        {"id_norma": "BOE-A-2000-323", "relacion": {"texto": "SE DEROGA"}, "texto": "arts. 38 a 40"},
                        {"id_norma": "BOE-A-2023-12203", "relacion": {"texto": "SE MODIFICA"}, "texto": "art. 11"},
                    ]
                }],
            }
        }
    }
    return LegislationTools(client)


@pytest.mark.asyncio
async def test_find_related_laws_unwraps_boe_groups(tools):
    text = (await tools.find_related_laws({"law_id": "BOE-A-1994-26003"}))[0].text
    for law_id in ("BOE-A-1985-8402", "BOE-A-1990-1234", "BOE-A-2000-323", "BOE-A-2023-12203"):
        assert law_id in text
    assert "`N/A`" not in text
    tools.client.get_law_by_id.assert_awaited_once_with("BOE-A-1994-26003", "analisis")


@pytest.mark.asyncio
@pytest.mark.parametrize(("relation_type", "expected"), [
    ("derogates", "BOE-A-1985-8402"),
    ("modifies", "BOE-A-1990-1234"),
    ("derogated_by", "BOE-A-2000-323"),
    ("modified_by", "BOE-A-2023-12203"),
])
async def test_find_related_laws_filters_direction_and_kind(tools, relation_type, expected):
    text = (await tools.find_related_laws({
        "law_id": "BOE-A-1994-26003", "relation_type": relation_type,
    }))[0].text
    assert expected in text
    assert sum(law_id in text for law_id in (
        "BOE-A-1985-8402", "BOE-A-1990-1234", "BOE-A-2000-323", "BOE-A-2023-12203",
    )) == 1


@pytest.mark.asyncio
async def test_no_filtered_matches_is_reported_even_when_a_direction_exists(tools):
    tools.client.get_law_by_id.return_value["data"]["referencias"]["posteriores"] = [{
        "posterior": [{"id_norma": "BOE-A-2020-1234", "relacion": {"texto": "CITA"}}]
    }]
    text = (await tools.find_related_laws({
        "law_id": "BOE-A-1994-26003", "relation_type": "modified_by",
    }))[0].text
    assert "No se encontraron normas del tipo 'modified_by'" in text


@pytest.mark.asyncio
async def test_list_related_laws_unwraps_and_classifies_boe_groups(tools):
    text = (await tools.list_related_laws({
        "law_id": "BOE-A-1994-26003",
        "include_derogating": True,
        "include_development": False,
        "include_references": False,
    }))[0].text
    assert "BOE-A-1985-8402" in text
    assert "BOE-A-2000-323" in text
    assert "BOE-A-1990-1234" not in text
    assert "BOE-A-2023-12203" not in text
    assert "Total:** 2" in text


def test_single_objects_flat_entries_and_empty_groups(tools):
    data = {"referencias": {
        "anteriores": {"anterior": {"id_norma": "BOE-A-1985-8402"}},
        "posteriores": [{"id_norma": "BOE-A-2000-323"}, {"posterior": []}],
    }}
    assert tools._extract_relation_refs(data, "anteriores") == [{"id_norma": "BOE-A-1985-8402"}]
    assert tools._extract_relation_refs(data, "posteriores") == [{"id_norma": "BOE-A-2000-323"}]
    assert tools._extract_relation_refs({"referencias": None}, "anteriores") == []
