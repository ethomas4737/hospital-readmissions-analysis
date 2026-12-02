# Building the Power BI dashboard

A step-by-step build of a three-page Power BI report on the HRRP data, using the
star schema produced by `src/export_powerbi.py`.

Budget about 1½–2 hours the first time.

**Two ways to build it.** Power BI Desktop (free, Windows only — from the Microsoft
Store or [powerbi.microsoft.com/desktop](https://powerbi.microsoft.com/desktop/)), or
the Power BI service in a browser, which works on any OS including macOS. The steps
below are written for Desktop; the next section maps them onto the browser.

**Before you start**

```bash
python src/download_data.py
python src/clean.py
python src/export_powerbi.py      # -> data/powerbi/*.csv + hrrp_powerbi.xlsx
```

That last command writes three files:

| File | Grain | Role |
|---|---|---|
| `dim_hospital.csv` | one row per hospital | the "who" — ownership, type, star rating, state |
| `dim_condition.csv` | one row per condition | the "what" — six HRRP conditions |
| `fact_readmissions.csv` | one row per hospital × condition | the numbers — ERR, counts, dollars |

…plus `hrrp_powerbi.xlsx`, the same three tables as three sheets in one workbook. The
CSVs suit Desktop; the workbook is one upload instead of three in the browser.

---

## Building in the browser instead (macOS, or no Windows machine)

Power BI Desktop has no Mac version, but web modelling in the Power BI service now
covers relationships, DAX measures and Power Query, so this guide works online with a
handful of changes.

Sign in at [app.powerbi.com](https://app.powerbi.com) with a **work or school account** —
a personal Gmail or Outlook address can't register for Power BI, but a university
address can.

| Step below | What to do in the browser |
|---|---|
| Step 1, load the data | **My workspace → Upload / Get data**, and upload `hrrp_powerbi.xlsx`. Each sheet becomes a table. |
| Step 2, the model | Open the semantic model → **Open data model** for the same drag-to-join relationship view |
| Step 3, measures | Same DAX, typed into the model editor's formula bar |
| Steps 4–6, the pages | Same report editor, same visuals, same field wells |
| Step 8, shipping | The report lives in My workspace. Screenshots are the deliverable for the repo; grab a `.pbix` from the report's File menu if the option is there. |

Four differences worth knowing before you start:

- **Relationship autodetect doesn't run in the web model editor.** You create both
  relationships by hand — which is what Step 2 tells you to do anyway.
- **Sort-by-column and data category may not be exposed in the web editor.** If you
  can't find them: put `rating_band_sort` on the axis instead of `rating_band` to get
  the star bands in order, and use a bar chart by state instead of the filled map.
- **A free licence gives you My workspace only.** That's enough to build everything
  here and view it yourself. You can't share a workspace, and **Publish to web** — the
  route to a public portfolio link — can be switched off by your organisation's Power
  BI admin, so check before you count on it.
- **Model editing can sit behind a tenant setting** ("Users can edit data models in the
  Power BI service"). If **Open data model** isn't there, that's why, and your admin
  controls it.

Everything else — the measures, the page layouts, the judgement calls — is identical.

---

## Step 1 — Load the three tables

1. Open Power BI Desktop → **Blank report**.
2. **Home → Get data → Text/CSV**. Select `data/powerbi/dim_hospital.csv` → **Transform Data**
   (not Load — you want to check the types first).
3. In Power Query, check the column type icons in each header. Fix these if they're wrong:
   - `facility_id` → **Text** (it has leading zeros in the real CMS data; if Power BI
     guessed Whole Number you will lose them and your joins will silently break)
   - `overall_rating` → Whole Number
   - `rating_band_sort` → Whole Number
   - everything else → Text or True/False as appropriate
4. **Home → Close & Apply**.
5. Repeat for `dim_condition.csv` and `fact_readmissions.csv`. In the fact table set:
   - `facility_id` → **Text** (must match the dimension exactly)
   - `err`, `predicted_rate`, `expected_rate`, `*_readmissions`, `modeled_dollars` → Decimal Number
   - `is_scored`, `is_worse_than_expected`, `readmissions_to_avoid` → Decimal Number
     (not Whole Number — they contain blanks)
   - `period_start`, `period_end` → Date

> **Why `facility_id` as Text matters.** CMS provider IDs look numeric but aren't —
> `010001` is a real ID. Loaded as a number it becomes `10001`, which matches nothing
> in the other table, and your relationship quietly returns blanks. This is the most
> common way this particular build goes wrong.

---

## Step 2 — Build the model

Go to **Model view** (the third icon down the left rail).

Create two relationships by dragging:

| From | To | Cardinality | Direction |
|---|---|---|---|
| `fact_readmissions[facility_id]` | `dim_hospital[facility_id]` | Many to one (\*:1) | Single |
| `fact_readmissions[condition]` | `dim_condition[condition]` | Many to one (\*:1) | Single |

Both should show a `*` on the fact side and a `1` on the dimension side. If Power BI
proposes many-to-many, your key types don't match — go back to Step 1.

**Set sort orders.** Power BI sorts text alphabetically, which would put "1-2 stars"
after "3 stars" and scramble the clinical ordering of conditions.

1. Select `dim_hospital[rating_band]` → **Column tools → Sort by column → `rating_band_sort`**.
2. Select `dim_condition[condition]` → **Sort by column → `condition_sort`**.

**Tidy the field list** (optional but worth it):
- Select `facility_id` in both tables → **Column tools → Summarization → Don't summarize**.
  Otherwise Power BI will offer to sum provider IDs, which is meaningless.
- Same for `overall_rating`, `rating_band_sort`, `condition_sort`.
- Select `dim_hospital[state]` → **Column tools → Data category → State or Province**.
  The map visual needs this.

---

## Step 3 — Write the measures

Measures are the part a reviewer actually looks at, so write them as measures rather
than dragging raw columns onto visuals.

Select the `fact_readmissions` table → **Home → New measure**, and paste each of these
in turn (one measure per "New measure" click).

```dax
Scored Measures = SUM(fact_readmissions[is_scored])
```

```dax
Worse Than Expected = SUM(fact_readmissions[is_worse_than_expected])
```

```dax
% Worse Than Expected =
DIVIDE([Worse Than Expected], [Scored Measures])
```

```dax
Median ERR = MEDIAN(fact_readmissions[err])
```

```dax
Hospitals Scored =
CALCULATE(
    DISTINCTCOUNT(fact_readmissions[facility_id]),
    fact_readmissions[is_scored] = 1
)
```

```dax
Hospitals Penalized =
COUNTROWS(
    FILTER(
        VALUES(fact_readmissions[facility_id]),
        CALCULATE(SUM(fact_readmissions[is_worse_than_expected])) > 0
    )
)
```

```dax
% Hospitals Penalized =
DIVIDE([Hospitals Penalized], [Hospitals Scored])
```

```dax
Readmissions to Avoid = SUM(fact_readmissions[readmissions_to_avoid])
```

```dax
Modeled Exposure = SUM(fact_readmissions[modeled_dollars])
```

```dax
Median Readmissions to Avoid per Hospital =
MEDIANX(
    FILTER(
        VALUES(fact_readmissions[facility_id]),
        CALCULATE(SUM(fact_readmissions[readmissions_to_avoid])) > 0
    ),
    CALCULATE(SUM(fact_readmissions[readmissions_to_avoid]))
)
```

**Formatting.** With each measure selected, set its format in **Measure tools**:
- `% Worse Than Expected`, `% Hospitals Penalized` → Percentage, 1 decimal
- `Median ERR` → Decimal, 3 decimals
- `Modeled Exposure` → Currency ($ English (United States)), 0 decimals
- counts → Whole number, comma thousands separator

> **How `Hospitals Penalized` works, in case you're asked.** `VALUES()` returns the
> hospitals visible under the current filters. `FILTER` walks that list one hospital at
> a time; the `CALCULATE` inside promotes each row into a filter, so the SUM is
> evaluated *for that hospital only*. The result counts hospitals with at least one
> flagged measure — which is not the same as counting flagged rows, and is the number a
> quality director actually wants. Being able to explain this distinction is worth more
> in an interview than any visual on the page.

---

## Step 4 — Page 1: "Where does the problem sit?"

Rename the page tab to **Overview**.

**Four KPI cards** across the top. Insert → **Card** (×4), one measure each:
`Hospitals Scored` · `% Hospitals Penalized` · `Readmissions to Avoid` · `Modeled Exposure`.
Turn each card's category label on and retitle them in plain words — "Hospitals with a
scored measure", "Share penalized on ≥1 condition", "Readmissions to avoid for parity",
"Modeled Medicare exposure".

**Bar chart — worse-than-expected by condition**
- Visual: **Clustered bar chart**
- Y-axis: `dim_condition[condition]`
- X-axis: `% Worse Than Expected`
- Sort by X descending
- Title: "Share of hospitals worse than expected, by condition"

**Map — penalty rate by state**
- Visual: **Filled map**
- Location: `dim_hospital[state]`
- Tooltips: `% Worse Than Expected`, `Hospitals Scored`
- Colour saturation: `% Worse Than Expected`
- Format → Data colors → diverging, centred on the national average

**Slicer panel** down the left edge. Insert → **Slicer** (×4):
`dim_condition[condition]` · `dim_hospital[ownership_group]` · `dim_hospital[rating_band]`
· `dim_hospital[state]` (set this one to Dropdown; 50 tiles is unreadable).

Select all four slicers → **Format → Edit interactions**, and confirm they filter both
the bar chart and the map.

---

## Step 5 — Page 2: "Who performs worse?"

New page, rename to **Characteristics**.

**Column chart — median ERR by star rating**
- X-axis: `dim_hospital[rating_band]`
- Y-axis: `Median ERR`
- **Important:** Format → Y-axis → set **Start = 0.95, End = 1.05**. Left on auto-scale
  starting at zero, every bar looks identical, because ERR is centred near 1.0 by
  design. This single setting is the difference between a chart that shows the finding
  and one that hides it.
- Add a **constant line** at `1.0` (Format → Analytics → Constant line), labelled
  "expected". Everything above the line is worse than expected.

**Column chart — median ERR by ownership group**
- Same build with `dim_hospital[ownership_group]`, same axis range and constant line.

**Scatter — rating vs performance**
- X-axis: `dim_hospital[overall_rating]`
- Y-axis: `Median ERR`
- Size: `Hospitals Scored`
- Details: `dim_hospital[rating_band]`

**Matrix — the full breakdown**
- Rows: `dim_hospital[hospital_type]`, then `dim_hospital[ownership_group]` nested under it
- Values: `Hospitals Scored`, `% Worse Than Expected`, `Median ERR`
- Format → Cell elements → turn on **Data bars** for `% Worse Than Expected`

Add a text box under the two column charts stating the finding in one sentence, the way
you would in a deck: star rating separates performance; the for-profit vs non-profit gap
largely collapses once rating is accounted for.

---

## Step 6 — Page 3: "Escape the penalty"

New page, rename to **Hospital detail**. This is the page that makes the report feel
like a decision-support tool rather than a survey.

**Hospital slicer**
- Slicer on `dim_hospital[facility_name]`, set to **Dropdown**, with **Search** enabled
  (slicer header → … → Search).

**Three cards:** `Readmissions to Avoid`, `Modeled Exposure`, `% Worse Than Expected`.
With one hospital selected these become that hospital's numbers.

**Table — the per-condition detail**
- Columns: `dim_condition[condition]`, `fact_readmissions[err]`,
  `fact_readmissions[n_discharges]`, `Readmissions to Avoid`, `Modeled Exposure`
- Set `err` to **Average** (not Sum) and format to 3 decimals
- Format → Cell elements → **Background color** on `err`, diverging, centred at 1.0

**Bar chart — where the exposure sits**
- Y-axis: `dim_condition[condition]`, X-axis: `Modeled Exposure`

**A caveat text box, bottom of the page.** Keep it short and put it on the page itself,
not in a tooltip:

> Modeled, not actual. CMS publishes the realised payment adjustment in a separate
> supplemental file. Dollars here assume $15,200 per readmission and measure-level
> ERR > 1.0 as the penalty signal.

Shipping the caveat on the page is a deliberate choice, and worth saying out loud in an
interview: a dashboard that quietly implies these are real penalty dollars would get
someone in trouble.

---

## Step 7 — Polish

- **Consistent theme:** View → Themes → pick one and leave it alone. Matching the
  colours used in `reports/figures/` makes the repo feel like one project.
- **Titles that state findings, not contents.** "Star rating separates performance"
  beats "Median ERR by rating band".
- **Alignment:** select several visuals → Format → Align. Misaligned panels are the
  fastest way a dashboard reads as unfinished.
- **Page navigation:** Insert → Buttons → Navigator → Page navigator.
- **Tooltips:** add `Hospitals Scored` to every chart's tooltip so a reader can tell a
  5-hospital bar from a 500-hospital bar.

---

## Step 8 — Ship it

1. **Save** as `powerbi/hrrp_dashboard.pbix`.
2. **Screenshot each page** (Windows: `Win + Shift + S`) into `powerbi/screenshots/`
   as `01_overview.png`, `02_characteristics.png`, `03_hospital_detail.png`.
3. Add them to the repo README under a "Power BI dashboard" heading, since most people
   looking at your GitHub won't have Power BI installed — the screenshots *are* the
   deliverable for them.
4. Optional: **Publish to Power BI Service** (free account) and use
   **File → Embed report → Publish to web**. That gives you a live link for your resume.
   Only do this with public CMS data — never with anything confidential.

---

## Talking about it

Three things worth being ready to say, because they're what separates "I followed a
tutorial" from "I built this":

- **Why a star schema.** One fact table, dimensions joined one-to-many, filters flowing
  one direction. It's how the engine wants to work, and it's why the slicers filter
  every visual without extra wiring.
- **Why the y-axis starts at 0.95.** ERR is centred at 1.0 by construction, so a
  zero-based axis flattens the entire finding. Knowing when *not* to start at zero —
  and being able to defend it — is a real judgement call.
- **What the dashboard can't tell you.** Measure-level ERR isn't the realised penalty,
  the dollars are modeled, and CMS's own risk adjustment has already removed most of
  the systematic variation — which is why hospital-level residuals, not ownership type,
  are where the story actually is.
