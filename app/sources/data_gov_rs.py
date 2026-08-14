from __future__ import annotations

import json
import logging
import random
import time
from collections.abc import Callable
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, Tag

from app.sources.base import DatasetInfo, ResourceInfo, SourceError

log = logging.getLogger(__name__)


class DataGovRsProvider:
    """Discover current official price-list resources from the canonical reuse page."""

    USER_AGENT = "BrandPriceMonitor/1.0 (+official-open-data-client)"

    def __init__(self, reuse_url: str, timeout: float = 45, retries: int = 3, client: httpx.Client | None = None):
        self.reuse_url = reuse_url
        self.retries = retries
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=httpx.Timeout(timeout, connect=min(timeout, 20)),
            follow_redirects=True,
            headers={"User-Agent": self.USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def __enter__(self) -> "DataGovRsProvider":
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def _get(self, url: str) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(self.retries):
            try:
                response = self.client.get(url)
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else 0
                if status and status < 500 and status != 429:
                    break
                if attempt + 1 < self.retries:
                    time.sleep((2**attempt) + random.random() * 0.25)
        raise SourceError(f"Unable to download {url}: {last_error}") from last_error

    def discover_dataset_urls(self, html: str | None = None) -> list[str]:
        if html is None:
            html = self._get(self.reuse_url).text
        soup = BeautifulSoup(html, "html.parser")
        heading = soup.find(id="used-datasets")
        if heading is None:
            heading = next(
                (tag for tag in soup.find_all(["h2", "h3"]) if "скуп" in tag.get_text(" ", strip=True).lower() and "података" in tag.get_text(" ", strip=True).lower()),
                None,
            )
        if heading is None:
            raise SourceError("The canonical reuse page does not contain the used-datasets section")
        section = heading.find_parent("section") or heading.parent
        anchors = section.find_all("a", href=True) if section else []
        urls: list[str] = []
        seen: set[str] = set()
        for anchor in anchors:
            href = urljoin(self.reuse_url, str(anchor["href"]))
            parsed = urlparse(href)
            if parsed.netloc != "data.gov.rs" or "/datasets/" not in parsed.path or "/datasets/r/" in parsed.path:
                continue
            canonical = href.split("#", 1)[0].split("?", 1)[0]
            if canonical not in seen:
                seen.add(canonical)
                urls.append(canonical)
        if not urls:
            raise SourceError("No dataset links were found in the used-datasets section")
        return urls

    @staticmethod
    def _json_ld(soup: BeautifulSoup) -> dict:
        element = soup.find("script", id="json_ld", attrs={"type": "application/ld+json"})
        if element and element.string:
            try:
                value = json.loads(element.string)
                return value if isinstance(value, dict) else {}
            except json.JSONDecodeError:
                log.warning("Invalid JSON-LD on dataset page")
        return {}

    def parse_dataset_page(self, url: str, html: str | None = None) -> DatasetInfo:
        if html is None:
            html = self._get(url).text
        soup = BeautifulSoup(html, "html.parser")
        metadata = self._json_ld(soup)
        author = metadata.get("author") if isinstance(metadata.get("author"), dict) else {}
        dataset = DatasetInfo(
            url=url,
            title=str(metadata.get("name") or (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else "")),
            organization_name=str(author.get("name") or self._organization_fallback(soup)),
            portal_id=str(metadata.get("@id")) if metadata.get("@id") else None,
        )
        distributions = metadata.get("distribution", [])
        if isinstance(distributions, list):
            for item in distributions:
                if not isinstance(item, dict) or not item.get("contentUrl"):
                    continue
                dataset.resources.append(
                    ResourceInfo(
                        url=str(item["contentUrl"]),
                        filename=str(item.get("name") or str(item["contentUrl"]).rsplit("/", 1)[-1]),
                        mime_type=str(item.get("fileFormat") or item.get("encodingFormat") or "") or None,
                        size_bytes=int(item["contentSize"]) if str(item.get("contentSize", "")).isdigit() else None,
                        sha1=str(item.get("sha1") or "") or None,
                        permalink=str(item.get("url") or "") or None,
                        description=str(item.get("description") or ""),
                    )
                )
        if not dataset.resources:
            dataset.resources = self._resources_from_html(soup)
        if not dataset.resources:
            raise SourceError(f"Dataset page has no downloadable resources: {url}")
        return dataset

    @staticmethod
    def _organization_fallback(soup: BeautifulSoup) -> str:
        dataset_id = soup.find(attrs={"data-udata-dataset": True})
        root = dataset_id.find_parent("main") if isinstance(dataset_id, Tag) else soup
        for heading in root.find_all("h2") if root else []:
            anchor = heading.find("a", href=lambda href: href and "/organizations/" in href)
            if anchor:
                return anchor.get_text(" ", strip=True)
        return "Unknown retailer"

    @staticmethod
    def _resources_from_html(soup: BeautifulSoup) -> list[ResourceInfo]:
        resources: list[ResourceInfo] = []
        for card in soup.select("article.resource-card"):
            heading = card.find("h4")
            values: dict[str, str] = {}
            for entry in card.select("dl.description-list > div"):
                term, definition = entry.find("dt"), entry.find("dd")
                if term and definition:
                    values[term.get_text(" ", strip=True).lower()] = definition.get_text(" ", strip=True)
            url = next((value for key, value in values.items() if key == "url"), "")
            if not url:
                continue
            mime = next((value for key, value in values.items() if "mime" in key), None)
            permalink = next((value for key, value in values.items() if "пермалинк" in key.lower()), None)
            sha1 = next((value for key, value in values.items() if key == "sha1"), None)
            resources.append(ResourceInfo(url=url, filename=heading.get_text(" ", strip=True) if heading else url.rsplit("/", 1)[-1], mime_type=mime, sha1=sha1, permalink=permalink))
        return resources

    def discover(self, progress: Callable[[int, int, str], None] | None = None) -> list[DatasetInfo]:
        urls = self.discover_dataset_urls()
        results: list[DatasetInfo] = []
        for index, url in enumerate(urls, start=1):
            if progress:
                progress(index, len(urls), url)
            try:
                results.append(self.parse_dataset_page(url))
            except SourceError as exc:
                log.warning("Skipping incompatible dataset page %s: %s", url, exc)
        return results

