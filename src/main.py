"""
AppSumo Deals Scraper — Apify SDK wrapper.

Thin wrapper around scraper.py that uses the Apify SDK for input/output.
"""

import asyncio
import logging
from typing import Any, Awaitable, Callable

from apify import Actor

from scraper import AppSumoClient


def _clean_none(d: dict) -> dict:
    """Remove None values and empty lists/dicts from output to prevent schema validation errors."""
    cleaned = {}
    for k, v in d.items():
        if v is None:
            continue
        if isinstance(v, list) and len(v) == 0:
            continue
        if isinstance(v, dict) and len(v) == 0:
            continue
        cleaned[k] = v
    return cleaned


logger = logging.getLogger(__name__)


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        start_urls = actor_input.get("startUrls", [])
        search_query = actor_input.get("searchQuery", "")
        category = actor_input.get("category", "")
        sort = actor_input.get("sort", "recommended")
        fetch_details = actor_input.get("fetchDealDetails", True)
        max_reviews = actor_input.get("maxReviews", 0)
        max_items = actor_input.get("maxItems", 100)

        client = AppSumoClient()
        pushed = 0

        try:
            if start_urls:
                # Mode 1: specific URLs provided
                for url_obj in start_urls:
                    url = url_obj.get("url", "") if isinstance(url_obj, dict) else str(url_obj)
                    parsed = client.parse_url(url)
                    if not parsed:
                        logger.warning(f"Unrecognized URL: {url}")
                        continue

                    if parsed["type"] == "product":
                        # Single product — fetch directly
                        slug = parsed["slug"]
                        logger.info(f"Fetching deal: {slug}")

                        detail = await client.fetch_deal_detail(slug)
                        if detail:
                            deal = _parse_detail_as_summary(detail)
                            if fetch_details:
                                deal = _merge_detail(deal, detail)
                            await Actor.push_data(_clean_none(deal))
                            pushed += 1

                            if max_reviews > 0 and detail.get("id"):
                                await _push_reviews(client, detail["id"], max_reviews)

                    elif parsed["type"] in ("category", "subcategory", "browse"):
                        cat = parsed.get("category", category)
                        subcat = parsed.get("subcategory")
                        async for deal in client.iter_all_deals(
                            search=search_query or None,
                            category=cat or None,
                            subcategory=subcat,
                            sort=sort,
                            max_items=max_items,
                        ):
                            if fetch_details and deal.get("slug"):
                                detail = await client.fetch_deal_detail(deal["slug"])
                                if detail:
                                    deal = _merge_detail(deal, detail)
                                await asyncio.sleep(0.3)

                            await Actor.push_data(_clean_none(deal))
                            pushed += 1

                            if max_reviews > 0 and deal.get("id"):
                                await _push_reviews(client, deal["id"], max_reviews)

                    if max_items > 0 and pushed >= max_items:
                        break

            elif search_query:
                # Mode 2: search
                logger.info(f"Searching for: {search_query}")
                async for deal in client.iter_all_deals(
                    search=search_query, sort=sort, max_items=max_items
                ):
                    if fetch_details and deal.get("slug"):
                        detail = await client.fetch_deal_detail(deal["slug"])
                        if detail:
                            deal = _merge_detail(deal, detail)
                        await asyncio.sleep(0.3)

                    await Actor.push_data(_clean_none(deal))
                    pushed += 1

                    if max_reviews > 0 and deal.get("id"):
                        await _push_reviews(client, deal["id"], max_reviews)

            else:
                # Mode 3: browse all (optionally filtered by category)
                cat_filter = category if category else None
                if cat_filter:
                    logger.info(f"Browsing deals in category: {cat_filter}")
                else:
                    logger.info("Browsing all current deals")

                async for deal in client.iter_all_deals(
                    category=cat_filter, sort=sort, max_items=max_items
                ):
                    if fetch_details and deal.get("slug"):
                        detail = await client.fetch_deal_detail(deal["slug"])
                        if detail:
                            deal = _merge_detail(deal, detail)
                        await asyncio.sleep(0.3)

                    await Actor.push_data(_clean_none(deal))
                    pushed += 1

                    if max_reviews > 0 and deal.get("id"):
                        await _push_reviews(client, deal["id"], max_reviews)

            logger.info(f"Done. Pushed {pushed} deals.")

        finally:
            await client.close()


def _parse_detail_as_summary(detail: dict) -> dict:
    """When starting from a product URL, build a summary from detail data."""
    from scraper import _parse_deal_summary

    # Build a minimal browse-like deal dict from the detail data
    browse_deal = {
        "id": detail.get("id"),
        "public_name": detail.get("public_name", ""),
        "slug": detail.get("slug", ""),
        "get_absolute_url": detail.get("get_absolute_url", ""),
        "card_description": detail.get("card_description", ""),
        "price": detail.get("price"),
        "original_price": detail.get("original_price"),
        "plus_discount_price": detail.get("plus_discount_price"),
        "product_logo": detail.get("product_logo"),
        "featured_image_url": detail.get("featured_image_url"),
        "deal_review": detail.get("deal_review", {}),
        "taxonomy": detail.get("taxonomy", {}),
        "attributes": detail.get("attributes", {}),
        "dates": detail.get("dates", {}),
        "story_details": detail.get("story_details", {}),
        "story_highlights": detail.get("story_highlights", []),
        "unique_plan_types": detail.get("unique_plan_types", []),
        "listing_type": detail.get("listing_type", ""),
        "browse_deal_status": detail.get("browse_deal_status", ""),
        "is_free": detail.get("is_free", False),
        "is_marketplace": detail.get("is_marketplace", False),
        "total_votes_count": detail.get("total_votes_count", 0),
    }
    return _parse_deal_summary(browse_deal)


def _merge_detail(deal: dict, detail: dict) -> dict:
    """Merge detail data using the scraper's helper."""
    from scraper import _merge_deal_detail
    return _merge_deal_detail(deal, detail)


async def _push_reviews(client: AppSumoClient, deal_id: int, max_reviews: int):
    """Fetch and push reviews for a deal."""
    reviews = await client.fetch_reviews(deal_id, max_reviews=max_reviews)
    for review in reviews:
        review["_type"] = "review"
        await Actor.push_data(_clean_none(review))
