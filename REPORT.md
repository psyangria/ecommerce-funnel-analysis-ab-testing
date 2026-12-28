# Report: where the store loses shoppers, and what to fix first

Google Merchandise Store, 1 November 2020 to 31 January 2021

## Recommendations

| Order | Action | Why |
|---|---|---|
| 1 | Fix the cart, product view and order value tracking, and alert on every funnel event | Any of the faults below could ruin a test |
| 2 | [Test the checkout](docs/TEST_DESIGN.md) | Half of started checkouts aren't finished, and both ends of the step are tracked |
| 3 | [Test the listing pages](docs/TEST_DESIGN.md#test-2-the-listing-pages) | 72% of product-viewing sessions start there. Wait for the tracking fix |
| No | Redesign product pages because "75% don't add to cart" | That figure comes from faulty tracking |
| No | Decide anything about mobile from this sample | The device field shows no signal |

# Problem

1.28% of sessions end in a purchase in December and January, and 1.35% over all three months.

| Step, December and January | Sessions | Share of the step before |
|---|---:|---:|
| Visited | 251,728 | |
| Saw products | 51,074 | 20.3% |
| Began checkout | 6,520 | 12.8% |
| Purchased | 3,230 | 49.5% |

More sessions are lost earlier, but many of those visitors may never have meant to buy. Someone who begins checkout has shown they do.

These steps are counted in any order. All but 1 of the purchases also logged a checkout.

# Path

## Can the data be trusted?

**1. The cart event was missing for most of November.** It is zero on 18 of 25 days before 26 November. In the same period the store logged 3,674 sessions with a checkout. From 26 November there are at least 59 a day.

**2. The cart event misses product pages.** On the 33 most-viewed single product pages there are 29,220 product views and no add-to-cart events in December and January. 96% of cart events instead carry six or more products and come from pages that list products. As a result, 30% of the sessions that reach checkout have no earlier cart event.

It also isn't certain what the event means where it does fire. It could be a real add to cart, or a click on a product in a list. The data can't settle that.

**3. A "product view" is usually a list.** 65% of these events carry six or more products. 72% of product-viewing sessions start on a listing page and 28% on a single product's page.

**4. Order values go missing from 26 January.** 232 of 282 purchase events (82%) have zero revenue, against 4% before. On 80 of the 81 days since 12 November, the number of purchases with no revenue equals the number with no transaction ID, so the order details weren't sent.

**"Begin checkout" also changed.** On 16 days in November it has exactly the same count as "add shipping info", and from December it never does. That is why the main results start on 1 December.

**What probably happened.** Another event, "select item", first appears on 23 November. Together, these point to a change in the store's tracking setup. Google also processed this sample, and that can't be ruled out as the cause.

**Some visitor fields carry no signal.** Real stores nearly always differ by device and country. Here they don't:

| Field | Lowest to highest cart rate between groups | Difference beyond chance? |
|---|---|---|
| Device | 24.2% to 25.8% | No |
| Browser | 24.7% to 27.3% | No |
| Operating system | 25.1% to 26.1% | No |
| Country is the US | 25.3% to 25.5% | No |
| First source | 23.0% to 34.3% | Yes |
| First or returning visit | 21.3% to 34.3% | Yes |

The likely reason is that Google obscured these fields to protect privacy. The first four are not used for any conclusion.

## Does the counting method matter?

| Counting method | View → cart | Cart → checkout | Checkout → purchase |
|---|---:|---:|---:|
| Users, any order, all dates | 20.5% | 77.4% | 45.5% |
| Sessions, any order, all dates | 19.7% | 73.1% | 43.7% |
| Sessions, any order, Dec–Jan | 25.4% | 50.2% | 49.5% |
| Sessions, in order, all dates | 19.7% | 35.7% | 52.3% |
| Sessions, in order, Dec–Jan | 25.4% | 35.1% | 52.9% |

Cart → checkout runs from 35% to 77% depending on the method, because so many checkouts have no cart event. Checkout → purchase stays between 44% and 53%.

## Why did the cart rate fall in January?

It dropped from 22.0% (4–17 January) to 18.1% (18–31 January). Splitting the change by where sessions first saw products:

| | Points |
|---|---:|
| Total change | −3.9 |
| From a different mix of starting pages | −4.2 |
| From behaviour on the same pages | +0.3 |

One page is responsible. Sessions starting on the Google Dino Game Tee rose from 15 to 1,934. Only 3 sessions starting there added to cart in the whole two months. Leaving that page out, the rate went from 22.1% to 21.3%. The data doesn't say where that traffic came from.

A team watching only the headline rate could have blamed the site.

## Where in checkout do people stop?

December and January, counted as events. One session can send the same event several times, so these are a clue and not a funnel.

| Event | Count |
|---|---:|
| Begin checkout | 29,211 |
| Add shipping info | 12,230 |
| Add payment info | 8,774 |
| Purchase | 3,638 |

Among sessions that finish, half take under 3.3 minutes from beginning checkout to purchase, and three in four take under 6.2.

## What goes with reaching checkout?

A logistic regression on the 36,663 sessions that start on a listing page, where the cart event does fire. It uses only what is known when the visitor first sees products, controls for the week, and allows for repeat visits by the same user.

| Factor | Odds ratio | 95% CI | Clear after correcting for 11 tests? |
|---|---:|---:|---|
| Returning visitor | 2.13 | 1.99 to 2.28 | Yes |
| 4+ pages before first products | 1.32 | 1.23 to 1.41 | Yes |
| First came from a referral | 0.96 | 0.88 to 1.04 | No |
| First came from paid search | 1.04 | 0.87 to 1.24 | No |

The other seven factors are on page 4 of the dashboard. None is clear after correction. These are associations: people who already plan to buy are more likely to return.

**Can it predict?** Each model was trained up to 10 January and tested on the following three weeks:

| Model | AUC | Checkout rate in the top-scored tenth, against average |
|---|---:|---:|
| Returning or not | 0.611 | 1.6× |
| Logistic regression | 0.641 | 1.7× |
| Gradient boosting | 0.634 | 1.8× |

An AUC of 0.5 is a coin toss. These are too weak to target individual shoppers, and extra complexity doesn't clearly help. All three also predicted too many checkouts (13% against 10%), because December was busier.

## What is a better checkout worth?

Based on January 2021: 2,158 checkout sessions, 1,115 purchases, and $64 per purchase on 1–25 January.

| Improvement in completion | Extra purchases a month | Recorded revenue | If the extra shoppers are worth half |
|---|---:|---:|---:|
| 5% | 56 | $3,600 | $1,800 |
| 10% (51.7% to 56.8%) | 112 | $7,100 | $3,600 |
| 20% | 223 | $14,300 | $7,100 |

These are **scenarios, not forecasts**. Revenue is not profit, and the cost of the change isn't known.

# Solution

**Why checkout goes first.** The same relative improvement at any step is worth about the same, so value can't decide the order. Measurement can:

| Option | Can it be measured today? | Weeks in total | Verdict |
|---|---|---:|---|
| **Checkout** | Yes. The result is a purchase | 8 | First |
| Listing pages | Partly, using checkout starts in place of carts | 11 | Second |
| Product pages | No. The cart event never fires there | – | After the tracking fix |

Why shoppers leave checkout is not known. These are possible reasons to check first:

| Possible reason | How to check |
|---|---|
| Delivery cost or date is a surprise | One-question exit survey; exits after delivery costs appear |
| Forced sign-in | Compare guest and signed-in paths |
| Technical errors | Error logs, session recordings |
| Comparing prices, not ready to buy | Survey; purchases by the same user within 7 days |

# Other findings

## Visitors

| | Sessions | Reach checkout | Finish checkout |
|---|---:|---:|---:|
| First session | 188,200 | 1.7% | 36.7% |
| Returning session | 63,528 | 5.2% | 61.9% |

Counting steps in order and resampling whole users, the gap in finishing checkout is +20.2 points (95% CI +17.4 to +23.0).

**Returning is not the same as repeat buying.** Of 4,419 buyers, 362 (8.2%) bought in more than one session. Only 14% of purchases in returning sessions came after an earlier purchase in the data. Purchases before November can't be seen.

**Few new visitors return.** 2.1% of confirmed new users are active again on days 7–13.

## First traffic source

| First source | Sessions | Share of purchases | Purchase rate | 95% CI |
|---|---:|---:|---:|---:|
| Organic search | 86,783 | 28% | 1.06% | 0.99% to 1.13% |
| Direct | 58,409 | 23% | 1.25% | 1.16% to 1.34% |
| Referral | 43,729 | 21% | 1.58% | 1.47% to 1.70% |
| Deleted by Google | 14,551 | 14% | 3.17% | 2.90% to 3.47% |
| Other (masked) | 37,087 | 10% | 0.89% | 0.80% to 0.99% |
| Paid search | 11,169 | 3% | 0.90% | 0.74% to 1.10% |

Referral looks better than search. But the store's own web address is the largest named referral source, and the difference disappears in the model once returning visitors are counted. It is not a reason to spend more on referrals. Costs aren't in the data, so paid search can't be judged either.

## Products

December and January. Apparel brings in $96,657 of $217,797 in item revenue (44%), followed by Bags ($16,563) and New ($16,483). The top 50 of 385 products bring in 58%.

Categories are the labels recorded on the order. Some products are filed under a collection such as "New", so categories overlap.

# Limits

- Google says the sample is obfuscated and its internal consistency is limited.
- Three months including the holidays is too short to separate season from trend.
- Everything about the store is an observed pattern, not proof of cause.

More detail: [methods](docs/METHODS.md), [definitions](docs/DEFINITIONS.md), [decision log](docs/DECISIONS.md).
