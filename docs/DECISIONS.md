# Decision log

Each main choice, the strongest objection to it, and what was decided.

| Choice | Objection | Decision |
|---|---|---|
| Report the standard view → cart → checkout → purchase funnel | It is what everyone expects | **Replaced.** The cart event never fires on product pages, so the middle of that funnel can't be trusted. It is kept only as a comparison |
| Test the product page first, because it is the largest leak and quickest to test | This was the recommendation until the page check | **Withdrawn.** The leak was measured with an event that product pages don't send. Checkout goes first |
| Call checkout the biggest leak | More sessions are lost before it | **Not claimed.** It goes first because it can be measured and shows intent to buy |
| Say that mobile and desktop perform the same | The data shows no difference | **Withdrawn.** Browser, system and country show none either, which suggests that the fields are obscured, not that visitors are alike |
| Blame the January fall in cart rate on the season | Sales were falling too | **Replaced.** One product page explains it |
| Use gradient boosting for the model | It is more powerful | **Rejected.** It scored no better on later weeks, and is harder to explain |
| Include a predictive model at all | It is too weak to act on | **Kept.** It shows which differences survive once others are counted, and its limits are stated |
| Use the traffic source recorded in each session | It is closer to the purchase | **Rejected.** It is blank mostly for sessions that didn't get far, so it partly reflects the outcome |
| Use product price as a driver | Price should matter | **Not possible.** The price field is empty for every first product view |
| Size tests for a 10% improvement | It is an arbitrary number | **Kept as a scenario.** Other sizes are shown, and the dashboard has a slider |
| Store data inside the Power BI file | Linking to files is more usual | **Kept.** It opens on any computer without fixing paths. The data is a fixed sample, so it never needs updating |
| Use December–January for the funnel | Logging resumed on 26 November, so five good days are lost | **Kept.** "Begin checkout" still fires differently on 26–28 November, and rates change by less than one point |
| Use January as the sizing baseline | December sold more | **Kept.** Holiday sales would inflate the estimate |
| "Returning sessions matter most" | They may not be repeat buyers, and buyers may simply visit more | **Tested and reworded.** Only 14% of purchases in returning sessions follow an earlier purchase |
| Compare only Cookie Cats players who reached the gate | They are chosen by behaviour after assignment | **Moved to a side check.** The decision uses all players |
| "About 60% of the Cookie Cats gap isn't from the gate" | The 95% interval for that share is about 29% to 118% | **Removed** |
| Say "returning sessions finish checkout twice as often" | That used all dates and any order, unlike the main funnel | **Replaced.** On the same basis as the funnel, it is 62.6% against 42.4% |
| Count shared timestamps as "in order" | The true order is unknown | **Kept, after a check.** Each rate changes by no more than 1.3 points |
| Score ideas with ICE (impact, confidence, effort) | The scores would be invented | **Not used.** Options are compared on value, evidence and test time. Cost is marked unknown |
| Include Cookie Cats at all | It is a different product | **Kept, on its own page**, because the store has no real experiment |
