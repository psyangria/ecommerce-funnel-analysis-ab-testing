# Test designs

These are plans for the store. Neither test has been run, and no result is claimed.

| Test | Main measure | Rate today | Users per group | Weeks to recruit | Weeks in total |
|---|---|---:|---:|---:|---:|
| **1. Checkout** | Purchase | 51.7% | 1,459 | 6.7 | 8 |
| 2. Listing pages | Begin checkout | 9.7% | 21,807 | 9.7 | 11 |

The total rounds recruiting up to whole weeks and adds one, because every user is followed for seven days.

# Before either test: fix the tracking

1. Send add-to-cart from single product pages, with the product added and nothing else.
2. Use separate events for a list of products and for one product.
3. Send the value and transaction ID with every purchase.
4. Alert when an event falls below half its usual daily share, or when more than 10% of purchases have no value.
5. Show both groups the same page for a week and confirm that there is no difference.

# Test 1: the checkout

**Hypothesis:** showing the full cost and delivery date at the start of checkout will lead more shoppers to finish, because nothing later comes as a surprise.

The data shows where people leave, not why. First check this reason with a short exit survey. If another reason comes out ahead, test that instead. The rest of the plan stays the same.

| | |
|---|---|
| Who | Users who begin checkout, from their first time during the test |
| Control | The current checkout |
| Variant | Full cost and delivery date on the first checkout page |
| Split | 50/50, by user, so nobody sees both versions |
| Main measure | Share of users who purchase within 7 days of entering |
| Must not get worse | Average order value, refunds, checkout errors, page load time |
| Size | 1,459 users per group: recruit for 7 weeks, read after week 8 |

The main measure is the outcome the store wants, so there is no need for a second stage to check that purchases weren't harmed.

**How long for other sizes of improvement?**

| Improvement | Users per group | Weeks to recruit |
|---|---:|---:|
| 5% | 5,859 | 26.8 |
| 10% | 1,459 | 6.7 |
| 15% | 645 | 3.0 |
| 20% | 360 | 1.6 |

At this store's traffic, a 5% improvement can't be tested in a reasonable time. So the variant should be a bold change, not a small one.

**Decision rules, agreed in advance**

| Result | Action |
|---|---|
| Purchases are significantly up, and nothing on the "must not get worse" list is | Launch |
| No significant difference | Keep the current checkout. This isn't proof that the change does nothing: a smaller effect would be missed |
| Purchases are significantly down | Stop, and keep the current checkout |
| The split is uneven (p below 0.001) | Discard the result, fix the fault, start again |

While it runs, check the split every day, and don't stop early because the result looks good.

# Test 2: the listing pages

Run this after Test 1, and only once the tracking is fixed.

**Hypothesis:** showing sizes in stock and the delivery date on listing pages will lead more shoppers to begin checkout, because they can rule products in or out sooner.

| | |
|---|---|
| Who | Users who view products, from their first view during the test |
| Control | The current listing pages |
| Variant | Sizes in stock and delivery date shown with each product |
| Split | 50/50, by user |
| Main measure | Share of users who begin checkout within 7 days |
| Must not get worse | Share of users who purchase within 7 days |
| Size | 21,807 users per group: recruit for 10 weeks, read after week 11 |

Detecting a 10% rise in checkout starts needs 15,191 users per group. Ruling out a 10% drop in purchases needs 21,807, so the larger number is used and the test is read once. Launch only if checkout starts are significantly up **and** the lower limit for purchases (one-sided 95%) is above a 10% relative drop.

The 10% margin is a judgement that the business should set.

# Assumptions behind the numbers

- **Checkout:** January's completion rate and 437 users a week. The rate is counted per session. The user count comes from sessions, at 0.896 users per session, the ratio among sessions that reach checkout in order. The rate per user over seven days is probably a little higher, which would make the test shorter.
- **Listing pages:** 13,511 users who entered on 4–24 January, each followed for exactly seven days. The purchase rate is 5.4%.
- **Statistics:** 5% two-sided significance and 80% power for a rise; 5% one-sided and 80% power for ruling out a drop.
- New users keep arriving at the January rate. A longer test may find fewer each week, because some have already entered.
