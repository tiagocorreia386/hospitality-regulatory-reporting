# Hospitality financial and regulatory reporting

I developed these scripts to prepare recurring reports from reservation and platform fee data for a short-term rental business in Madeira. The tools aggregate monthly fees, organise VAT details and summaries, prepare balanced accounting rows and create historical XML-format examples for tax and statistics reporting.

```text
Reservation and invoice exports -> period filters and reference mapping
                                -> fee / VAT / accounting workbooks
                                -> local XML report examples
```

## Try it locally

```sh
python -m pip install -r requirements.txt
python demo.py --output example_run
python -m unittest discover -s tests -v
```

The fictional example totals two Airbnb fees for one host in January (€12), adds a second platform total (€3), and produces a VAT workbook with a detail and summary sheet.

| VAT rate in sample | Taxable amount (€) | VAT (€) |
|---|---:|---:|
| 0% | 30 | 0 |
| 5% | 120 | 6 |
| 20% | 50 | 10 |

The percentages are sample input values, not a statement of the applicable rates for Madeira or any taxpayer.

## Reporting tools

- `host_fee_totals.py`, `platform_fee_xml.py`: aggregate platform fees by booking month, respect exclusions and create historical Modelo 30 format examples.
- `vat_summary.py`: summarise invoice VAT, including recognised exemption descriptions with zero VAT.
- `py_toc_online.py`: create balanced debit and credit rows with placeholder account codes.
- `statistics_xml_v2.py`: historical INE survey example, including country aggregation and no-stay properties. Supply property-specific `BC105`, `BC151` and `BC158` responses in the reference sheet; the remaining historic revenue fields assume no restaurant activity.
- `tourist_tax_xml.py`: `Valor TMT mensal` is an amount in euros. Supply the applicable nightly rate (`--nightly-rate`); the script checks that amounts correspond to whole taxable nights and reconciles the total. The input must use one rate consistently; mixed-rate periods or partial charges need separate preparation.

## About this version

Reports fail when required host mappings or statistics input values are missing, rather than silently dropping totals. References and account numbers are fictional placeholders. The original survey format and booking-date basis are retained as historical examples, not current official reporting advice. No portal acceptance or schema compliance has been verified, and nothing is submitted. Live tax-portal access and client credentials are not included.

This public version includes offline adaptations, fictional examples, tests and review corrections. The original aggregation and report generation code remains the basis of these tools.
