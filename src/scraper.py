"""
AppSumo Deals Scraper — core API client.

Pure HTTP client using httpx. No browser, no proxy, no anti-bot needed.
Uses AppSumo's public browse API + Next.js data endpoints + Reviews API.
"""

import asyncio
import logging
import re
from typing import AsyncGenerator
from urllib.parse import urljoin

import httpx

BASE_URL = "https://appsumo.com"
BROWSE_API = f"{BASE_URL}/api/v2/deals/esbrowse/"
REVIEWS_API_TEMPLATE = f"{BASE_URL}/api/v2/deals/{{deal_id}}/reviews/"

logger = logging.getLogger(__name__)

# --- helpers ---

def _clean_list(items: list | None) -> list[str]:
    """Flatten and clean a list that might contain nested arrays or None."""
    if not items:
        return []
    result = []
    for item in items:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, list) and item:
            # Some fields are [value, None, None]
            if item[0] and isinstance(item[0], str):
                result.append(item[0])
    return result


def _parse_deal_summary(deal: dict) -> dict:
    """Parse a deal from the browse API into a clean output dict."""
    price = deal.get("price") or deal.get("default_plan", {}).get("price")
    original_price = deal.get("original_price") or deal.get("default_plan", {}).get("original_price")

    discount_pct = 0
    if price and original_price and original_price > 0:
        discount_pct = round((1 - price / original_price) * 100)

    attrs = deal.get("attributes", {})
    taxonomy = deal.get("taxonomy", {})
    dates = deal.get("dates", {})
    review = deal.get("deal_review", {})
    story = deal.get("story_details", {})

    plan_types = deal.get("unique_plan_types", [])
    plan_type = ""
    if plan_types and isinstance(plan_types[0], list) and plan_types[0]:
        plan_type = plan_types[0][0] if isinstance(plan_types[0][0], str) else ""

    highlights = deal.get("story_highlights", [])
    highlight_texts = [h.get("highlight", "") for h in highlights if h.get("highlight")]

    def _safe_taxonomy(tax, key):
        val = tax.get(key, {})
        if not val:
            return ""
        sv = val.get("search_values", [])
        return sv[0] if sv else ""

    return {
        "id": deal.get("id"),
        "name": deal.get("public_name", ""),
        "slug": deal.get("slug", ""),
        "url": urljoin(BASE_URL, deal.get("get_absolute_url", "")),
        "description": deal.get("card_description", ""),
        "price": price,
        "originalPrice": original_price,
        "discountPercent": discount_pct,
        "plusDiscountPrice": deal.get("plus_discount_price"),
        "averageRating": review.get("average_rating"),
        "reviewCount": review.get("review_count", 0),
        "category": _safe_taxonomy(taxonomy, "category"),
        "subcategory": _safe_taxonomy(taxonomy, "subcategory"),
        "group": _safe_taxonomy(taxonomy, "group"),
        "alternativeTo": attrs.get("alternative_to", []),
        "integrations": attrs.get("integrations", []),
        "bestFor": attrs.get("best_for", []),
        "features": attrs.get("features", []),
        "os": attrs.get("os", []),
        "planType": plan_type,
        "listingType": deal.get("listing_type", ""),
        "status": deal.get("browse_deal_status", ""),
        "startDate": dates.get("start_date"),
        "endDate": dates.get("end_date"),
        "isFree": deal.get("is_free", False),
        "isMarketplace": deal.get("is_marketplace", False),
        "logoUrl": deal.get("product_logo"),
        "imageUrl": deal.get("featured_image_url"),
        "highlights": highlight_texts,
        "valueProp": story.get("value_prop", ""),
        "totalVotes": deal.get("total_votes_count", 0),
        # These will be filled in by detail fetch
        "productUrl": None,
        "trendingScore": None,
        "refundableDays": None,
        "plans": None,
        "coreFeatures": None,
        "faqs": None,
        "reviewsSummary": None,
        "reviewBreakdown": None,
    }


def _merge_deal_detail(deal: dict, detail: dict) -> dict:
    """Merge detail page data into the deal summary."""
    review = detail.get("deal_review", {})

    # Star breakdown
    breakdown = None
    if review.get("review_count_1_tacos") is not None:
        breakdown = {
            "1_star": review.get("review_count_1_tacos", 0),
            "2_star": review.get("review_count_2_tacos", 0),
            "3_star": review.get("review_count_3_tacos", 0),
            "4_star": review.get("review_count_4_tacos", 0),
            "5_star": review.get("review_count_5_tacos", 0),
        }

    # Plans
    plans = None
    raw_plans = detail.get("plans", [])
    if raw_plans:
        plans = []
        for p in raw_plans:
            plan_features = [f.get("feature", "") for f in p.get("plan_features", [])]
            # Strip HTML tags from features
            plan_features = [re.sub(r"<[^>]+>", "", f) for f in plan_features]
            plan_terms = [t.get("term", "") for t in p.get("terms", [])]
            plans.append({
                "tier": p.get("tier"),
                "name": p.get("public_name", ""),
                "planType": p.get("plan_type", ""),
                "price": float(p["price"]) if p.get("price") else None,
                "originalPrice": float(p["original_price"]) if p.get("original_price") else None,
                "terms": plan_terms,
                "features": plan_features,
            })

    # Core features
    core_feats = detail.get("core_features", [])
    core_features = [f.get("feature", "") for f in core_feats if f.get("feature")]

    # FAQs
    raw_faqs = detail.get("faqs", [])
    faqs = [{"question": f.get("question", ""), "answer": f.get("answer", "")} for f in raw_faqs] if raw_faqs else None

    deal["productUrl"] = detail.get("product_url")
    deal["trendingScore"] = detail.get("trending_score")
    deal["refundableDays"] = detail.get("refundable_days")
    deal["plans"] = plans
    deal["coreFeatures"] = core_features if core_features else None
    deal["faqs"] = faqs
    deal["reviewsSummary"] = detail.get("reviews_summary") or None
    deal["reviewBreakdown"] = breakdown

    # Update rating with more precise detail value if available
    if review.get("average_rating") is not None:
        try:
            deal["averageRating"] = float(review["average_rating"])
        except (ValueError, TypeError):
            pass
    if review.get("review_count") is not None:
        deal["reviewCount"] = review["review_count"]

    return deal


def _parse_review(raw: dict) -> dict:
    """Parse a single review from the Reviews API."""
    user = raw.get("user", {})
    return {
        "id": raw.get("id"),
        "dealId": raw.get("deal_id"),
        "rating": raw.get("rating"),
        "title": raw.get("title", ""),
        "comment": raw.get("comment", ""),
        "created": raw.get("created"),
        "modified": raw.get("modified"),
        "upVotes": raw.get("up_votes", 0),
        "downVotes": raw.get("down_votes", 0),
        "approved": raw.get("approved"),
        "purchased": raw.get("purchased"),
        "resolved": raw.get("resolved"),
        "username": user.get("username", ""),
        "userId": user.get("id"),
        "userDealsPurchased": user.get("deals_purchased"),
        "url": urljoin(BASE_URL, raw.get("display_path", "")),
    }


# --- API client ---

class AppSumoClient:
    """Async HTTP client for AppSumo's public APIs."""

    def __init__(self):
        self.client: httpx.AsyncClient | None = None
        self._build_id: str | None = None

    async def _ensure_client(self):
        if self.client is None or self.client.is_closed:
            self.client = httpx.AsyncClient(
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
                    "Accept": "application/json",
                },
                follow_redirects=True,
            )

    async def close(self):
        if self.client and not self.client.is_closed:
            await self.client.aclose()

    async def _get_build_id(self) -> str:
        """Extract Next.js build ID from the homepage."""
        if self._build_id:
            return self._build_id

        await self._ensure_client()
        resp = await self.client.get(BASE_URL)
        resp.raise_for_status()
        html = resp.text

        # Look for __NEXT_DATA__ with buildId
        match = re.search(r'"buildId"\s*:\s*"([^"]+)"', html)
        if match:
            self._build_id = match.group(1)
            logger.info(f"Found Next.js buildId: {self._build_id}")
            return self._build_id

        raise RuntimeError("Could not extract Next.js buildId from homepage")

    # --- Browse API ---

    async def browse_deals(
        self,
        *,
        search: str | None = None,
        category: str | None = None,
        subcategory: str | None = None,
        sort: str = "recommended",
        page: int = 1,
        per_page: int = 20,
    ) -> tuple[list[dict], dict]:
        """
        Fetch deals from the browse API.
        Returns (deals_list, meta_dict).
        """
        await self._ensure_client()

        params: dict = {
            "__cache": "a",
            "include_aggs": "false",
            "status": "current",
            "sort": sort,
            "per_page": str(per_page),
            "page": str(page),
            "attribute[group]": "software",
        }
        if search:
            params["search"] = search
        if category:
            params["attribute[category]"] = category
        if subcategory:
            params["attribute[subcategory]"] = subcategory

        resp = await self.client.get(BROWSE_API, params=params)
        resp.raise_for_status()
        data = resp.json()

        deals = data.get("deals", [])
        meta = data.get("meta", {})
        return deals, meta

    async def iter_all_deals(
        self,
        *,
        search: str | None = None,
        category: str | None = None,
        subcategory: str | None = None,
        sort: str = "recommended",
        max_items: int = 0,
    ) -> AsyncGenerator[dict, None]:
        """Yield parsed deal summaries from all browse pages."""
        page = 1
        yielded = 0

        while True:
            raw_deals, meta = await self.browse_deals(
                search=search, category=category, subcategory=subcategory,
                sort=sort, page=page, per_page=20,
            )

            if not raw_deals:
                break

            for deal in raw_deals:
                if max_items > 0 and yielded >= max_items:
                    return
                yield _parse_deal_summary(deal)
                yielded += 1

            total_pages = meta.get("total_pages", 1)
            if page >= total_pages:
                break
            page += 1
            await asyncio.sleep(0.3)

    # --- Deal Detail ---

    async def fetch_deal_detail(self, slug: str) -> dict | None:
        """Fetch full deal details via Next.js data endpoint."""
        await self._ensure_client()
        build_id = await self._get_build_id()

        url = f"{BASE_URL}/_next/data/{build_id}/products/{slug}.json"
        params = {"slug": slug}

        try:
            resp = await self.client.get(url, params=params)
            if resp.status_code == 404:
                logger.warning(f"Deal not found: {slug}")
                return None
            resp.raise_for_status()
            data = resp.json()
            return data.get("pageProps", {}).get("deal") or data.get("pageProps", {}).get("fallbackData", {})
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching detail for {slug}: {e}")
            return None

    # --- Reviews ---

    async def fetch_reviews(
        self,
        deal_id: int,
        *,
        max_reviews: int = 100,
    ) -> list[dict]:
        """Fetch reviews for a deal, paginating up to max_reviews."""
        await self._ensure_client()
        reviews = []
        page = 1
        per_page = 20

        while len(reviews) < max_reviews:
            url = REVIEWS_API_TEMPLATE.format(deal_id=deal_id)
            params = {
                "page": str(page),
                "sort": "date",
                "order": "desc",
                "from": str(len(reviews)),
                "items_per_page": str(per_page),
            }

            try:
                resp = await self.client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"HTTP error fetching reviews for deal {deal_id}: {e}")
                break

            comments = data.get("comments", [])
            if not comments:
                break

            for raw in comments:
                if len(reviews) >= max_reviews:
                    break
                reviews.append(_parse_review(raw))

            total = data.get("meta", {}).get("total", 0)
            if len(reviews) >= total:
                break

            page += 1
            await asyncio.sleep(0.2)

        return reviews

    # --- URL parsing ---

    @staticmethod
    def parse_url(url: str) -> dict | None:
        """
        Parse an AppSumo URL into a structured dict.
        Returns None if not a recognized AppSumo URL.
        """
        url = url.strip().rstrip("/")

        # Product/deal page
        m = re.match(r"https?://(?:www\.)?appsumo\.com/products/([^/]+)/?", url)
        if m:
            return {"type": "product", "slug": m.group(1)}

        # Subcategory page
        m = re.match(r"https?://(?:www\.)?appsumo\.com/software/([^/]+)/([^/]+)/?", url)
        if m:
            return {"type": "subcategory", "category": m.group(1), "subcategory": m.group(2)}

        # Category page
        m = re.match(r"https?://(?:www\.)?appsumo\.com/software/([^/]+)/?$", url)
        if m:
            return {"type": "category", "category": m.group(1)}

        # Browse page
        if "appsumo.com/software" in url or url.endswith("appsumo.com"):
            return {"type": "browse"}

        return None
