import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from eval.charts import write_charts
from eval.scoring import score


def test_charts_distinguish_missing_variant_zero_and_undefined(tmp_path: Path) -> None:
    gold = [{"pair_id": "P", "units": [{"unit_id": "G", "status": "CONSISTENT"}]}]
    report = score(gold, [])
    score_path = tmp_path / "score.json"
    scope = "exploratory <draft> & not human gold"
    score_path.write_text(
        json.dumps({"scoring_status": scope, "variants": {"v2": report}})
    )

    outputs = write_charts(score_path, tmp_path / "first")
    copies = write_charts(score_path, tmp_path / "second")
    assert [x.name for x in outputs] == [
        "variant-metrics.svg",
        "confusion-matrix.svg",
        "error-distribution.svg",
    ]

    for path, copy in zip(outputs, copies, strict=True):
        assert path.read_bytes() == copy.read_bytes()
        svg = ET.parse(path).getroot()
        captions = list(svg.itertext())
        assert captions and any(scope in caption for caption in captions)
        assert "探索／未確認為正式人工評測" in captions
        assert not list(svg.iter("{http://www.w3.org/2000/svg}script"))
    metrics = outputs[0].read_text()
    assert "V0（未執行）" in metrics
    assert "N/A（0/0）" in metrics
    assert "0.0%（0/1）" in metrics
    assert "0.0%（1 類）" in metrics
    assert "漏列" in outputs[1].read_text()
    assert "多報" in outputs[1].read_text()
    assert "技術拒答可與狀態誤判重疊" in outputs[2].read_text()


def test_charts_validate_scope_and_preserve_formal_label(tmp_path: Path) -> None:
    score_path = tmp_path / "score.json"
    score_path.write_text(json.dumps({"variants": {"v2": score([], [])}}))
    with pytest.raises(ValueError, match="scoring_status"):
        write_charts(score_path, tmp_path / "bad")

    score_path.write_text(
        json.dumps(
            {
                "scoring_status": "human_adjudicated_primary",
                "variants": {"v0": score([], [])},
            }
        )
    )
    outputs = write_charts(score_path, tmp_path / "formal")
    assert all("正式評測｜人工裁決標註" in path.read_text() for path in outputs)
