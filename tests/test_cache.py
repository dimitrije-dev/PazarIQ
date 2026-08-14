from app.ingestion.downloader import ResourceDownloader
from app.sources.base import ResourceInfo


def test_local_fixture_cache_path(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("a,b\n1,2\n")
    result = ResourceDownloader(tmp_path / "cache").download(ResourceInfo(url=str(source), filename="cene-proizvoda.csv"))
    assert result.from_cache
    assert result.path == source
    assert result.sha256

