# Inside Airbnb source for São Paulo feasibility

Sources checked on **2026-12-14 in São Paulo** (2026-12-15 UTC). The main catalog displayed September 14, 2026 for São Paulo. The official beta catalog displayed December 2, 2026 and linked to a newer readable export. The geography is São Paulo city, Brazil. [Main catalog](https://insideairbnb.com/get-the-data/) · [Beta catalog](https://beta.insideairbnb.com/get-the-data/)

## Access and rights

| Topic | Evidence and decision |
| --- | --- |
| Access | Inside Airbnb offers recent city datasets as public direct downloads. The December São Paulo download required no account or payment. The publisher generally offers quarterly datasets for about a year. Older or unlisted data require an archive request, which may be declined or require a contribution. [Catalog](https://insideairbnb.com/get-the-data/) · [Data Policies](https://insideairbnb.com/data-policies/) · [Data Requests](https://insideairbnb.com/data-requests/) |
| Use | The public catalog and Data Policies identify CC BY 4.0 for publicly downloadable datasets. It permits use and adaptation, including commercial use, under its terms. The community guidelines ask users to take only what they need, download once for analysis, and avoid scraping. This feasibility check uses one directly linked detailed file. [Data Policies](https://insideairbnb.com/data-policies/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Attribution | Credit Inside Airbnb, identify the city and collection date, and link the source. Include a formal dataset reference where applicable. Suggested credit for this file is “Inside Airbnb. (2026). São Paulo, Brazil, detailed Airbnb listings, 2 December 2026 [Data set]. Housing Justice Data Lab.” [Data Policies](https://insideairbnb.com/data-policies/) · [Selected dataset](https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-12-02/data/listings.csv.gz) |
| Redistribution | CC BY 4.0 permits sharing licensed material with attribution, a license link, and an indication of changes where applicable. The publisher separately asks users to avoid republication. Independent analysis is not automatically CC BY, and privacy or other third-party rights may still apply to row-level material. This handoff contains provenance and verification commands, with the original payload held outside Git for local analysis. [Data Policies](https://insideairbnb.com/data-policies/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

## Snapshot and companion inventory

The beta catalog's Gatsby query metadata lists these three records for São Paulo in `data.allData.datasets`. These dates describe catalog records. Only the selected December listings file was fetched, so older file availability and schema remain unverified. [Catalog page metadata](https://beta.insideairbnb.com/page-data/get-the-data/page-data.json) · [Catalog dataset metadata](https://beta.insideairbnb.com/page-data/sq/d/2069616387.json)

| Catalog date (UTC) | Catalog scrape timestamp (UTC) | Scrape ID |
| --- | --- | --- |
| 2026-12-02 | 2026-12-02T01:14:17.254Z | `20261202011417` |
| 2026-09-14 | 2026-09-14T16:41:21.727Z | `20260914164121` |
| 2026-06-14 | 2026-06-14T07:25:45.299Z | `20260614072545` |

Both the December beta and September main catalog show the same file menu below, relative to the respective dated directory. June is recorded from catalog metadata only. [December catalog](https://beta.insideairbnb.com/get-the-data/) · [September catalog](https://insideairbnb.com/get-the-data/)

| Catalog path | Contents |
| --- | --- |
| `data/listings.csv.gz` | Detailed listings. Selected for the required capacity, identifiers, coordinates, and scrape dates. |
| `data/calendar.csv.gz` | Detailed calendar records |
| `data/reviews.csv.gz` | Detailed review records |
| `visualisations/listings.csv` | Summary listings and metrics |
| `visualisations/reviews.csv` | Summary review information keyed by listing |
| `visualisations/neighbourhoods.csv` | Neighborhood names for geographic filtering |
| `visualisations/neighbourhoods.geojson` | Neighborhood boundaries |

## Selected file manifest

| Item | Value |
| --- | --- |
| Selection | Newest São Paulo detailed snapshot shown in the official catalogs checked |
| Source URL | [December 2 detailed listings](https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-12-02/data/listings.csv.gz) |
| Retrieval completed | 2026-12-15T00:12:47Z (2026-12-14 21:12:47 in São Paulo) |
| Catalog snapshot date | 2026-12-02 |
| Compressed bytes | 32,417,763 |
| SHA256 of compressed bytes | `a8beca02282486a4294acc3412903de80de92b48489567636bdc009860c9705d` |
| Local copy | `/tmp/inside-airbnb-sp.5PvpCr/listings.csv.gz` (temporary, original gzip bytes) |
| Format and size | Gzip-compressed UTF-8 CSV with 90 columns and 46,621 data records. Gzip integrity and strict CSV parsing passed. |

## Field mappings and limits

The linked detailed-listings dictionary identifies itself as version 4.3, introduced August 2022. The manifest header below is the observed December schema. [Official data dictionary](https://docs.google.com/spreadsheets/d/1iWCNJcSutYqpULSQHlNyGInUvHg2BoUGoNRIGa6Szc4/edit?usp=sharing)

| Source field | Meaning and verification |
| --- | --- |
| `id` | Listing ID. 46,621 unique, populated values. Keep decimal text or a lossless integer type. 40,553 IDs exceed 2^53, and the longest have 19 digits. |
| `host_id` | Host ID. 16,640 distinct values with no blanks. Preserve the original identifier text. The file also contains `host_profile_id`, a separate field. |
| `room_type` | Observed categories are `Entire home/apt` (40,536), `Private room` (5,735), `Shared room` (274), and `Hotel room` (76). Keep labels as supplied. |
| `accommodates` | Maximum guest capacity. Observed integers 1–16 and 29, with no blanks. |
| `latitude`, `longitude` | Both populated for every row. WGS84 per the dictionary. Preserve the CSV precision. The provider describes coordinate displacement of up to about 150 m, so use these as approximate locations. [Data Assumptions](https://insideairbnb.com/data-assumptions/) |
| `scrape_id`, `last_scraped`, `calendar_last_scraped` | One scrape ID, `20261202011417`. Both date columns have 27,627 records dated 2026-12-02 and 18,994 dated 2026-12-03. Preserve row dates as supplied, alongside the separate catalog date. The listing-date values have day precision. |
| `neighbourhood_cleansed`, `neighbourhood_group_cleansed` | Provider-assigned geographic labels. Both populated, with 96 and 32 distinct values respectively. The companion boundaries were not inspected. |
| `source` | The file uses `city scrape` (45,068) and `previous scrape` (1,553). The dictionary's search label differs from the observed export. |
| `price` | Listing-level advertised daily price, interpreted as BRL per night. The dictionary says local currency and identifies the printed dollar sign as export formatting. Banco Central identifies Brazil's currency as BRL. The file has no dedicated currency column. Of 46,621 rows, 44,492 have formatted prices with two decimal places and 2,129 are blank. Keep blanks missing. Completed transaction prices and all-in charges are unverified. [Official data dictionary](https://docs.google.com/spreadsheets/d/1iWCNJcSutYqpULSQHlNyGInUvHg2BoUGoNRIGa6Szc4/edit?usp=sharing) · [Banco Central currency table](https://ptax.bcb.gov.br/ptax_internet/consultarTabelaMoedasIngles.do?method=consultaTabelaMoedas) |
| `price_quote_*` | Present in the observed header. The linked dictionary does not define these columns. Their currency, fee coverage, and comparability remain unverified, so the price interpretation above applies to `price` only. |

Observed header in source order:

```text
id,listing_url,scrape_id,last_scraped,source,name,description,neighborhood_overview,picture_url,host_id,host_url,host_profile_id,host_profile_url,host_name,host_since,hosts_time_as_user_years,hosts_time_as_user_months,hosts_time_as_host_years,hosts_time_as_host_months,host_location,host_about,host_response_time,host_response_rate,host_acceptance_rate,host_is_superhost,host_thumbnail_url,host_picture_url,host_neighbourhood,host_listings_count,host_total_listings_count,host_verifications,host_has_profile_pic,host_identity_verified,neighbourhood,neighbourhood_cleansed,neighbourhood_group_cleansed,latitude,longitude,property_type,room_type,accommodates,bathrooms,bathrooms_text,bedrooms,beds,amenities,price,price_quote_checkin_date,price_quote_checkout_date,price_quote_total_price,price_quote_price_per_night,price_quote_raw,minimum_nights,maximum_nights,minimum_minimum_nights,maximum_minimum_nights,minimum_maximum_nights,maximum_maximum_nights,minimum_nights_avg_ntm,maximum_nights_avg_ntm,calendar_updated,has_availability,availability_30,availability_60,availability_90,availability_365,calendar_last_scraped,number_of_reviews,number_of_reviews_ltm,number_of_reviews_l30d,availability_eoy,number_of_reviews_ly,estimated_occupancy_l365d,estimated_revenue_l365d,first_review,last_review,review_scores_rating,review_scores_accuracy,review_scores_cleanliness,review_scores_checkin,review_scores_communication,review_scores_location,review_scores_value,license,instant_bookable,calculated_host_listings_count,calculated_host_listings_count_entire_homes,calculated_host_listings_count_private_rooms,calculated_host_listings_count_shared_rooms,reviews_per_month
```

## Refetch and verify in another worktree

Run once from any worktree with HTTPS access if the temporary copy is unavailable. To verify the existing copy, set `file` to its manifest path and run from the byte-count check onward. Keep the gzip as the lossless local source.

```bash
set -eu
umask 077
dir=$(mktemp -d /tmp/inside-airbnb-sp-2026-12-02.XXXXXX)
file="$dir/listings.csv.gz"
curl --fail --location --silent --show-error \
  'https://data.insideairbnb.com/brazil/sp/s%C3%A3o-paulo/2026-12-02/data/listings.csv.gz' \
  --output "$file"
date -u +%FT%TZ
test "$(wc -c < "$file")" -eq 32417763
printf '%s  %s\n' a8beca02282486a4294acc3412903de80de92b48489567636bdc009860c9705d "$file" |
  sha256sum --check
gzip -t "$file"
python3 - "$file" <<'PY'
import csv
import gzip
import sys
from collections import Counter

required = {
    "id", "host_id", "room_type", "accommodates", "latitude", "longitude",
    "scrape_id", "last_scraped", "calendar_last_scraped",
}
with gzip.open(sys.argv[1], "rt", encoding="utf-8", newline="") as source:
    reader = csv.DictReader(source, strict=True)
    assert len(reader.fieldnames) == len(set(reader.fieldnames)) == 90
    assert required <= set(reader.fieldnames) and "price" in reader.fieldnames
    ids = set()
    scrape_dates = Counter()
    missing_prices = 0
    for row in reader:
        assert None not in row and None not in row.values()
        assert all(row[field] for field in required)
        assert row["id"] not in ids and row["scrape_id"] == "20261202011417"
        ids.add(row["id"])
        scrape_dates[row["last_scraped"]] += 1
        missing_prices += row["price"] == ""

assert len(ids) == 46_621
assert scrape_dates == {"2026-12-02": 27_627, "2026-12-03": 18_994}
assert missing_prices == 2_129
print(f"Verified {len(ids)} listings, 90 columns, and {missing_prices} blank prices.")
PY
```
