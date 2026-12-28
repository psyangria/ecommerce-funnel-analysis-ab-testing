# Methods and limits

## Choices that change the answer

**The cart step is left out of the main funnel.** The event isn't sent from single product pages, so a cart rate mostly measures where people browse. It is still shown when comparing counting methods, and in the January analysis, where the tracking is the same in both periods.

**How single product pages are recognised.** Product-view events with no products attached come from them: every such event on a commonly seen page has a product name as its page title. Events with products attached come from pages that list products, including the home page and search results. These are 38% of the views with no products attached. The rest are on less common pages, whose titles were grouped in the export, so they can't be checked this way. At most 236 cart events could come from those pages, out of 50,869.

**Main funnel: any order, within a session.** It has no cart step, so order matters less. The standard funnel, with each step at or after the one before, is reported beside it.

**December and January only.** Add-to-cart logging becomes continuous on 26 November, but "begin checkout" still matches "add shipping info" exactly on 26–28 November and never from December. The choice was made after seeing the daily event counts, not planned in advance.

**Purchases are counted as sessions.** Of 5,692 purchase events, 906 have no transaction ID and 335 repeat one.

**Traffic source is the first one that brought the user**, not the last click. That is how GA4 defines `traffic_source`. The source recorded inside each session is not used: it is mostly blank for sessions that didn't get far, so it partly reflects the outcome.

**Retention from each user's own first day.** Week 1 means days 7 to 13. A figure appears only if everyone in the cohort could have been observed for the whole week.

## Statistics

- **Splitting the January fall:** each group's change is divided into a mix part (its share moved) and a rate part (its behaviour moved), using the average of both periods as weights. The parts add up exactly.
- **Field checks:** a chi-square test per field on cart rates. Groups under 100 sessions are left out of browser and operating system. No difference found is not proof that there is none. But with 51,074 sessions, a gap of normal size would show.
- **Model:** logistic regression with 11 factors, week controls and standard errors grouped by user. p-values are corrected for 11 tests (Holm). Prediction is scored on later weeks than the training data, without the week controls.
- **What the model can't see:** checkouts with no earlier cart event. Its outcome is a checkout that follows a cart event, on sessions starting on a listing page.
- **First and returning sessions:** 10,000 bootstrap samples of whole users. Of 41,557 users, 3,844 had both a first and a returning session with a product view.
- **Traffic source:** Wilson 95% intervals, which treat sessions as independent. Repeat visits make the true intervals slightly wider.
- **Test sizes:** listed with their assumptions in [TEST_DESIGN.md](TEST_DESIGN.md).
- The store comparisons are exploratory. No recommendation rests on one p-value.

## How the work was checked

- Every query runs in the tests against hand-made sessions with known answers. They cover repeated events, wrong order, shared timestamps, missing session IDs, sessions that cross midnight, and purchases with no checkout. That data is used only for testing.
- The tests show that the queries do what they say. They can't show that the store's tracking is right, which is why the event checks come first.
- The tables were exported from BigQuery twice, on 24 and 28 December 2026. The 13 tables in both exports came out identical.
- Separate exports agree with each other: the session table gives the same carts, checkouts and purchases as the funnel query.
- A test confirms that the figures quoted in the documents match the computed results.
- The Power BI files are checked for missing references, overlapping visuals and stored data. The main measures are repeated in Python from the rows inside the model.

## Limits

- Google's sample is obfuscated, contains placeholder values and [has limited internal consistency](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset).
- Three months, including Black Friday and Christmas, is too short to separate season from trend.
- Users are browsers, not people. One person on two devices counts twice.
- There is no data on why shoppers leave.
