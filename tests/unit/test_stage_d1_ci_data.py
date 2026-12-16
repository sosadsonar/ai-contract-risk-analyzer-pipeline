import csv
import io

import pytest

from scripts.stage_d1_ci_data import D1_IDS, D1_ROWS, copy_prefix


@pytest.mark.parametrize("non_dev_in_prefix", [False, True])
def test_d1_profile_reads_only_validated_prefix(non_dev_in_prefix):
    def source():
        yield "contract_id,offset_quality\n"
        for index in range(D1_ROWS):
            doc = "HDLD005" if non_dev_in_prefix and index == 0 else D1_IDS[index % len(D1_IDS)]
            quality = "CONTEXT" if index < 9 else "EXACT"
            yield f"{doc},{quality}\n"
        pytest.fail("Read outside the approved Dev prefix")

    output = io.StringIO()
    if non_dev_in_prefix:
        with pytest.raises(ValueError, match="D1 CSV prefix changed"):
            copy_prefix(source(), output, check_offsets=True)
        assert not output.getvalue()
    else:
        copy_prefix(source(), output, check_offsets=True)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        assert len(rows) == D1_ROWS
        assert {row["contract_id"] for row in rows} == set(D1_IDS)


def test_ci_fixture_profile_matches_release_and_workflow():
    from pathlib import Path

    from scripts.freeze_ms3_release_pins import PINNED_DATA_SUBMODULE_COMMIT
    from scripts.stage_d1_ci_data import D1_PIN

    assert D1_PIN == PINNED_DATA_SUBMODULE_COMMIT
    workflow = Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml"
    assert f'if [ "$pin" != "{D1_PIN}" ]' in workflow.read_text(encoding="utf8")
