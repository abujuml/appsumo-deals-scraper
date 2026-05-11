# 🛒 Awesome AppSumo Deals Scraper

Scrape deals, pricing plans, reviews, and detailed product information from [AppSumo](https://appsumo.com) — the largest lifetime deal marketplace for SaaS software.

## ✨ What You Get

- **Deal listings** — name, price, original price, discount %, rating, review count, category
- **Pricing plans** — all tiers with terms and features for each plan
- **Reviews** — ratings, comments, upvotes, purchase verification, user details
- **Product details** — features, FAQs, alternatives, integrations, trending score, money-back guarantee period
- **Categories** — full taxonomy (group → category → subcategory)

## 📋 Input Options

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| **startUrls** | Array | — | AppSumo URLs to scrape (deal pages, category pages, browse pages) |
| **searchQuery** | String | — | Search deals by keyword |
| **category** | Select | All | Filter by category (Marketing & Sales, Development & IT, Design, etc.) |
| **sort** | Select | Recommended | Sort order: Recommended, Popular, or New |
| **fetchDealDetails** | Boolean | true | Fetch full details (plans, features, FAQs) for each deal |
| **maxReviews** | Integer | 0 | Max reviews per deal (0 = skip reviews) |
| **maxItems** | Integer | 100 | Max deals to scrape (0 = all) |

## 📊 Output Fields

Each deal contains:

| Field | Description |
|-------|-------------|
| `name` | Product name |
| `price` | Current deal price (USD) |
| `originalPrice` | Original price before discount |
| `discountPercent` | Percentage savings |
| `averageRating` | Average review rating (1-5) |
| `reviewCount` | Total number of reviews |
| `category` / `subcategory` | Product taxonomy |
| `alternativeTo` | Competitors this product replaces |
| `integrations` | Supported integrations |
| `planType` | Deal type (e.g. "Lifetime Deal") |
| `plans` | Full pricing tiers with features (when details enabled) |
| `faqs` | Frequently asked questions (when details enabled) |
| `coreFeatures` | Key product features (when details enabled) |
| `reviewsSummary` | AI-generated review summary (when details enabled) |
| `reviewBreakdown` | Star rating distribution (when details enabled) |

## 💡 Use Cases

- **Market research** — Track lifetime deal pricing and trends across SaaS categories
- **Competitive analysis** — Monitor alternatives, pricing tiers, and customer sentiment
- **Lead generation** — Find SaaS products by category with contact details
- **Price monitoring** — Track deal prices, discounts, and availability changes
- **Review analysis** — Extract customer feedback for sentiment analysis

## 🔧 Tips

- Use `searchQuery` for targeted searches (e.g. "email marketing", "CRM", "AI writing")
- Set `fetchDealDetails: false` for faster bulk scraping (listing data only)
- Enable `maxReviews` when you need customer feedback data
- Use `startUrls` to scrape specific deals or categories
- Filter by `category` to focus on a specific niche

## 📝 Example Output

```json
{
  "name": "Acumbamail",
  "price": 99,
  "originalPrice": 839,
  "discountPercent": 88,
  "averageRating": 4.48,
  "reviewCount": 781,
  "category": "Marketing & Sales",
  "subcategory": "Email Marketing",
  "planType": "Lifetime Deal",
  "alternativeTo": ["ActiveCampaign", "Mailchimp"],
  "plans": [
    {"tier": 1, "price": 99, "originalPrice": 839, "features": ["20,000 email sends/month"]},
    {"tier": 2, "price": 199, "originalPrice": 1222}
  ],
  "reviewBreakdown": {"1_star": 66, "2_star": 17, "3_star": 25, "4_star": 39, "5_star": 634}
}
```
