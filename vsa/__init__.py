"""Vessel Static Data Assurance toolkit (prototype).

Modules
-------
schema     data dictionary and source-of-truth matrix (the data contract)
reference  public standards: IMO check digit, MMSI MID table, ISO slot numbering
synth      synthetic fleet, documentation extract, bay plans and planted defects
positions  bay/row/tier slot expansion
rules      validation rule engine (completeness, validity, consistency, accuracy, uniqueness, timeliness)
evaluate   recall / false-positive measurement against planted defects
audit      risk-based sampling, scorecards, findings register, hash-chained audit trail
analytics  KPIs, Pareto, segment rates, cycle-over-cycle recurrence, risk calibration
export     Excel audit workbook and Power BI star schema
pipeline   end-to-end orchestration
"""

__version__ = "0.1.0"
