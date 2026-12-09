# UCL-Legal-Tech-Hackathon

## CampusPlus Billing Auditor

An offline consumer-evidence tool for student advisers investigating subscription payments after cancellation. It combines explainable billing checks with customer timelines and source-record links.

**Demo:** download this repository, then open [`index.html`](index.html) in a browser. No server, installation or API key is needed. GitHub's file viewer displays HTML source; download the file to run it locally.

[![Guided walkthrough of CampusPlus Billing Auditor (1:45)](docs/demo.gif)](docs/demo.mp4)

**[Watch the full guided demo (MP4, 1:45, subtitled)](docs/demo.mp4)** — top-to-bottom walkthrough covering the hero, investigation scope, dataset reconciliation, `CUS0010` walkthrough, interactive evidence workbench, `CUS0138` resolved-complaint caution, event-ID search, adviser checklist, Checkout A/B cohorts, statutory legal scope, and SHA-256 manifest.

**Proposal:** [evidence, legal reasoning and three-minute presentation plan](docs/CampusPlus_Proposal.pdf).

**Slides:** [CampusPlus Billing Auditor presentation deck (PPTX, 8 slides)](docs/CampusPlus_Billing_Auditor_Slides.pptx).

### Findings from the fictional supplied dataset

- 300 customers and 919 recorded payments reviewed.
- Five renewal payments across five customers occurred after their recorded effective cancellation dates, totalling **£49.95**.
- 119 cancellation attempts involved 100 customers. There were 22 failed or pending attempts across 19 customers; 16 of those customers later succeeded.
- No amount or schedule-date mismatches were detected in this extract. All 614 scheduled renewals before effective cancellation and within the cutoff have recorded payments.

These are discrepancies against the supplied Data Dictionary, not established breaches, losses or refund entitlements. All data concern the fictional CampusPlus hackathon case.

### Use the demo

1. Open `index.html` and select a customer in the review queue.
2. Try **CUS0010**: the August payment followed a pending request but preceded effective cancellation; the September payment followed effective cancellation and is flagged.
3. Select **All customers** to search every customer or event ID.
4. Export the selected case as JSON or use **Print / PDF** to save its timeline.

The report separates recorded payments, cancellation outcomes and unverified complaint accounts. A resolved complaint does not prove reimbursement. A paid-through date is an inference from conforming payments, not an access log.

### Rebuild the report

Requires Python 3.10 or newer:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python audit.py --input-dir data --output-dir results
```

Open `results/CampusPlus_Report.html`. The generated `results/evidence.json` contains the findings and source SHA-256 hashes. The bundled `index.html` is a prebuilt snapshot; rebuilding does not replace it automatically.

```sh
python -m unittest discover -s tests -v
```

Tests cover billing boundaries and regression results for the supplied dataset. They do not establish legal precision or recall. See [validation notes](docs/validation.txt) for the prior browser and independent reconciliation checks.

### Method

Validate record identifiers, customer references, complaint links and cancellation/status consistency. Process customers individually to avoid multiplying payment rows through many-to-many joins. Compare amounts in integer pennies. First renewal is signup plus the introductory period; later renewals advance by `billing_period_days`. Stop scheduled renewals on or after successful cancellation's effective date.

Check payment amounts, schedule dates, duplicate same-type/day payments, missing scheduled renewals and post-effective-cancellation renewals. Failed/pending attempts remain contextual review prompts. Review groups are navigation categories, not risk scores or probabilities.

The reporting window is fixed at **1 May–31 October 2026** in `audit.py`. This prototype expects the supplied schema and successful-payment extract. Adapt and revalidate it before using another schema or reporting window.

### Legal scope and limitations

- CRA 2015 sections 62, 64, 68 and 69 frame questions of fairness, transparency and interpretation.
- CCR 2013 checkout information and statutory cooling-off requirements are separate from ordinary cancellation of future renewals. No automatic refund calculation is made.
- DMCCA Part 4 Chapter 1 is distinct from the separate subscription-contract chapter, which is not applied to this observation period.
- Terms T1, checkout screens A/B, support procedures, original cancellation communications, refunds, settlement timestamps and access logs were not supplied. Obtain these before drawing conclusions about liability or remedies.

Authorities: [CRA 2015](https://www.legislation.gov.uk/ukpga/2015/15/contents), [CCR 2013](https://www.legislation.gov.uk/uksi/2013/3134/contents), [DMCCA Part 4 Chapter 1](https://www.legislation.gov.uk/ukpga/2024/13/part/4/chapter/1).

This is a single-user proof of concept without authentication, live billing integration or measured user-outcome improvements. It performs no network calls and does not modify input workbooks.

### Sources and acknowledgement

Created for the UCL Data Science Society × UCL LegalTech Society CampusPlus investigation. Inputs: the supplied Challenge Brief, Legal Reference Guide, Data Dictionary and four fictional Excel workbooks. The approach adapts the earlier LexRisk and EvidenceIQ ideas. Implementation and supporting materials were prepared with AI assistance and checked through automated tests, data reconciliation and browser inspection. Team members should review and be able to explain the work.

The accompanying proposal describes suggested team roles, not completed contributions. No public site deployment or hackathon submission is performed by this repository.
