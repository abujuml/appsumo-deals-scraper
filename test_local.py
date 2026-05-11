"""Local test — runs scraper against live AppSumo APIs (no Apify SDK needed)."""

import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from scraper import AppSumoClient


async def test_browse():
    """Test browse API — fetch first page of deals."""
    print("=" * 60)
    print("TEST 1: Browse API (first page)")
    print("=" * 60)

    client = AppSumoClient()
    try:
        deals, meta = await client.browse_deals(sort="popular", per_page=5)
        print(f"\nTotal results: {meta.get('total_results')}")
        print(f"Total pages: {meta.get('total_pages')}")
        print(f"Deals on this page: {len(deals)}")

        for i, raw in enumerate(deals[:3], 1):
            from scraper import _parse_deal_summary
            deal = _parse_deal_summary(raw)
            print(f"\n--- Deal {i} ---")
            print(f"  Name: {deal['name']}")
            print(f"  Slug: {deal['slug']}")
            print(f"  Price: ${deal['price']} (was ${deal['originalPrice']}, {deal['discountPercent']}% off)")
            print(f"  Rating: {deal['averageRating']} ({deal['reviewCount']} reviews)")
            print(f"  Category: {deal['category']} > {deal['subcategory']}")
            print(f"  Plan Type: {deal['planType']}")
            print(f"  Status: {deal['status']}")
            print(f"  Alt To: {deal['alternativeTo']}")
            print(f"  URL: {deal['url']}")

        return deals[0]["slug"] if deals else None
    finally:
        await client.close()


async def test_detail(slug: str):
    """Test detail fetch for a specific deal."""
    print("\n" + "=" * 60)
    print(f"TEST 2: Deal Detail ({slug})")
    print("=" * 60)

    client = AppSumoClient()
    try:
        detail = await client.fetch_deal_detail(slug)
        if not detail:
            print("  No detail found!")
            return None

        print(f"  Name: {detail.get('public_name')}")
        print(f"  Product URL: {detail.get('product_url')}")
        print(f"  Trending Score: {detail.get('trending_score')}")
        print(f"  Refundable Days: {detail.get('refundable_days')}")
        print(f"  Plans count: {len(detail.get('plans', []))}")

        review = detail.get("deal_review", {})
        print(f"  Rating: {review.get('average_rating')} ({review.get('review_count')} reviews)")
        if review.get("review_count_1_tacos") is not None:
            print(f"  Star breakdown: 1★={review['review_count_1_tacos']} 2★={review['review_count_2_tacos']} "
                  f"3★={review['review_count_3_tacos']} 4★={review['review_count_4_tacos']} "
                  f"5★={review['review_count_5_tacos']}")

        faqs = detail.get("faqs", [])
        print(f"  FAQs: {len(faqs)}")
        if faqs:
            print(f"    Q: {faqs[0].get('question', '')[:80]}...")

        summary = detail.get("reviews_summary", "")
        if summary:
            print(f"  Reviews Summary: {summary[:100]}...")

        plans = detail.get("plans", [])
        if plans:
            for p in plans[:3]:
                print(f"  Plan: {p.get('public_name')} — ${p.get('price')} (was ${p.get('original_price')})")

        core_feats = detail.get("core_features", [])
        print(f"  Core Features: {len(core_feats)}")
        if core_feats:
            print(f"    {', '.join(f.get('feature', '') for f in core_feats[:5])}")

        return detail.get("id")
    finally:
        await client.close()


async def test_reviews(deal_id: int):
    """Test reviews API."""
    print("\n" + "=" * 60)
    print(f"TEST 3: Reviews API (deal_id={deal_id})")
    print("=" * 60)

    client = AppSumoClient()
    try:
        reviews = await client.fetch_reviews(deal_id, max_reviews=5)
        print(f"  Fetched {len(reviews)} reviews")

        for r in reviews[:3]:
            print(f"\n  Review by {r['username']} ({r['rating']}★)")
            print(f"    Title: {r['title'][:60]}")
            print(f"    Comment: {r['comment'][:80]}...")
            print(f"    Upvotes: {r['upVotes']} | Purchased: {r['purchased']}")
    finally:
        await client.close()


async def test_search():
    """Test search functionality."""
    print("\n" + "=" * 60)
    print("TEST 4: Search (email marketing)")
    print("=" * 60)

    client = AppSumoClient()
    try:
        count = 0
        async for deal in client.iter_all_deals(search="email marketing", max_items=3):
            count += 1
            print(f"  {count}. {deal['name']} — ${deal['price']} ({deal['averageRating']}★)")
        print(f"  Total found: {count}")
    finally:
        await client.close()


async def test_category():
    """Test category filter."""
    print("\n" + "=" * 60)
    print("TEST 5: Category Filter (marketing-sales)")
    print("=" * 60)

    client = AppSumoClient()
    try:
        deals, meta = await client.browse_deals(category="marketing-sales", per_page=3)
        print(f"  Total in category: {meta.get('total_results')}")
        for raw in deals[:3]:
            from scraper import _parse_deal_summary
            deal = _parse_deal_summary(raw)
            print(f"  - {deal['name']} (${deal['price']}, {deal['averageRating']}★)")
    finally:
        await client.close()


async def test_url_parsing():
    """Test URL parsing."""
    print("\n" + "=" * 60)
    print("TEST 6: URL Parsing")
    print("=" * 60)

    urls = [
        "https://appsumo.com/products/notte/",
        "https://appsumo.com/software/marketing-sales/",
        "https://appsumo.com/software/marketing-sales/email-marketing/",
        "https://appsumo.com/software/",
        "https://appsumo.com",
    ]
    for url in urls:
        parsed = AppSumoClient.parse_url(url)
        print(f"  {url}")
        print(f"    → {parsed}")


async def main():
    print("AppSumo Deals Scraper — Local Test Suite\n")

    slug = await test_browse()
    if not slug:
        print("ERROR: No deals found in browse!")
        return

    deal_id = await test_detail(slug)

    if deal_id:
        await test_reviews(deal_id)

    await test_search()
    await test_category()
    await test_url_parsing()

    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETE ✅")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
