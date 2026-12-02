# 10 · Knowledge carried over from the Voyage Emissions Estimator

The Voyage Emissions Estimator (a Streamlit app built earlier: sea-route distance, cube-law fuel burn, IMO CO₂
factors, cost) was reviewed before this project. What was reused, and what was done differently.

## Reused

| From the voyage app | Used here as |
|---|---|
| Streamlit + pandas + Altair stack | Same stack for the dashboard: no new tools for the reviewer to learn |
| `.streamlit/config.toml` theme (navy/teal, Inter/Manrope) and design tokens | Copied unchanged, so the two tools read as one suite |
| KPI cards, hero banner, Lucide icons, `html()` helper | Same components in `app.py` |
| Vessel class presets (Feeder ~1,700 TEU, Panamax ~4,500, ULCV ~20,000) | TEU size bands in `vsa/reference.py` (adds Neo-Panamax) |
| "Show the formula" expander | "How the scores are calculated" expander; every rule's logic is written out |
| Always-works fallback (offline values when APIs fail) | Always has data: synthetic fleet by default, uploaded CSV optional |
| Status labelled with text + colour, never colour alone | RAG badges and severity labels |
| CSV report download | CSV downloads of findings; Excel workbook; Power BI tables |
| Maritime domain grounding (IMO CO₂ factors, MEPC references) | Public standards: IMO number check digit, ITU MMSI MIDs, ISO 9711 slot numbering |

## Done differently (lessons applied)

| Voyage app | This project | Why |
|---|---|---|
| Single 600-line `app.py` with logic inside the UI | Package `vsa/` with separate modules; UI only renders | Logic can be tested, reused in the CLI and notebooks, handed over |
| No tests | 32 pytest tests + multi-seed robustness script | Data assurance work must be able to prove its own correctness |
| Inputs trusted (indicative presets) | Every input validated; ground truth measures the validator | The project *is* validation |
| Results not reproducible across runs (live APIs) | Seeded generation; deterministic finding IDs | Audit evidence must be reproducible |
| Documentation in README only | Charter, method docs, flaw log; tables generated from code | Others must be able to continue the work |
