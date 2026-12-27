# Zippto Night Owl: are late-night orders making or losing money?

India AI Open, Round 2, Data Analyst (Gen AI).

**Answer: losing.** A night order loses ₹21.52 after store cost, while a day order makes ₹97.17. Free delivery raised night orders by 14.85% overall, but the lift faded from 37% in week 9 to zero by week 16.

- **Report and CFO memo:** [outputs/REPORT.pdf](outputs/REPORT.pdf)
- **12 answers with their queries:** [outputs/ANSWERS.md](outputs/ANSWERS.md)
- **Dashboard:** https://zippto-nights-samarthya.streamlit.app/

## Run it
1. Download the [dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) and unzip it into `data_raw/`.
2. `pip install -r requirements-analysis.txt`
3. `python analysis.py` then `python make_report.py`
4. `streamlit run app.py`

## Files
| File | What it does |
|---|---|
| `sql/01_clean.sql` | Time zones, city names, duplicates, test orders, refunds, margin |
| `sql/02_questions.sql` | One query per business question |
| `analysis.py` | Runs the SQL, checks assumptions, reads out the experiment |
| `make_report.py` | Builds the PDF from the results |
| `app.py` | Streamlit dashboard |

Built with Claude Code; the report's "AI judgment" section explains how it was used and checked.
