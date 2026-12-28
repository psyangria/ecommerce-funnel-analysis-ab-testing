# Power BI dashboard

`Store Growth.pbip` is a Power BI project: a data model and a six-page report, saved as text files so every change can be reviewed.

| Page | Question it answers |
|---|---|
| 1 Overview | Where are shoppers lost, and what should happen next? |
| 2 Data checks | Which parts of the data can be trusted? |
| 3 Funnel | How much does the counting method change the answer? |
| 4 Customers | Who reaches checkout, and can it be predicted? |
| 5 Products | What sells, and which listing pages lead to checkout? |
| 6 Decision | What is a better checkout worth, and how long is the test? Pick an improvement and compare |

![Overview](screenshots/1-overview.png)

![Data checks](screenshots/2-data-checks.png)

![Funnel](screenshots/3-funnel.png)

![Customers](screenshots/4-customers.png)

![Products](screenshots/5-products.png)

![Decision](screenshots/6-decision.png)

## Open it

**In a browser, from GitHub.** This needs a work or school account, and a workspace on a Microsoft Fabric capacity (a trial is enough).

1. In [Fabric](https://app.fabric.microsoft.com), create a workspace and assign it to the capacity.
2. Go to **Workspace settings → Git integration → GitHub**, and connect this repository, branch `main`, folder `powerbi`.
3. Select **Connect and sync**.
4. Refresh the **Store Growth** semantic model once, then open the report.

An administrator must allow GitHub sync in the tenant settings.

**On Windows.** Open `Store Growth.pbip` in Power BI Desktop and press **Refresh**.

The data is stored inside the project, so there are no file paths or passwords to set.

## Model

Three dimension tables (Date, Visitor, Source) filter the daily **Funnel** table. Date also filters Tracking, Order values and Session starts. The other tables hold finished results, such as model output, and stand alone. All 34 measures are in the **Key measures** table, in folders by page topic.

## Check it

[`expected_values.csv`](expected_values.csv) lists what the main figures should show when the dashboard first opens. They are worked out separately in Python. If a figure differs, the dashboard is wrong.

To rebuild the project after changing the data, run `python -m src.powerbi`.
