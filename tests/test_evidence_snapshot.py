import json

from scripts.build_evidence import OUTPUT, build


def test_browser_snapshot_tracks_public_records():
    published = json.loads(OUTPUT.read_text(encoding="utf-8"))
    assert published == build()
    assert sum(published["wins"].values()) == published["cases"]
    assert len(published["site"]["months"]) == 3
    assert "transcripts" not in str(published)
