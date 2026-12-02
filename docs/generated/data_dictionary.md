# Data dictionary and source-of-truth matrix (generated from `vsa/schema.py`)

Do not edit by hand: run `python scripts/build_doc_tables.py`.

| Field | Label | Type | Unit | Mandatory | Plausible range | Authoritative source | Planning use | Cross-reference |
|---|---|---|---|---|---|---|---|---|
| vessel_id | Vessel record ID | str |  | Yes |  | Internal key | Primary key for the vessel profile | not cross-referenced |
| imo_no | IMO number | str |  | Yes |  | Certificate of Registry | Unique hull identifier; joins schedules, BAPLIE and documents | exact |
| vessel_name | Vessel name | str |  | Yes |  | Certificate of Registry | Berth schedule and EDI matching | exact |
| call_sign | Call sign | str |  | Yes |  | Certificate of Registry / Ship Station Licence | Identifier used in EDI messages (e.g. BAPLIE) | exact |
| mmsi | MMSI | str |  | Yes |  | Ship Station (Radio) Licence | AIS tracking of arrival and berthing | exact |
| flag | Flag state | str |  | Yes |  | Certificate of Registry | Regulatory and port-state requirements | exact |
| operator | Operator / line | str |  | No |  | Line notification | Liaison for clarifications | not cross-referenced |
| year_built | Year built | int | year | Yes | 1970 – 2027 | Certificate of Registry / Class certificate | Age-related checks | exact |
| loa_m | Length overall | float | m | Yes | 80 – 420 | General Arrangement plan / Class register | Berth allocation and quay crane coverage | ±0.2% |
| lbp_m | Length between perpendiculars | float | m | Yes | 75 – 410 | Stability booklet / GA plan | Stability and draft survey calculations | ±0.2% |
| beam_m | Beam (moulded breadth) | float | m | Yes | 15 – 65 | General Arrangement plan | Quay crane outreach and row coverage | ±0.2% |
| depth_m | Moulded depth | float | m | Yes | 8 – 35 | General Arrangement plan | Plausibility of hold tier count | not cross-referenced |
| summer_draft_m | Summer draft | float | m | Yes | 5 – 17 | International Load Line Certificate | Berth depth and under-keel clearance | ±0.2% |
| dwt_t | Deadweight | float | t | Yes | 3000 – 260000 | Loading manual / Stability booklet | Total loadable weight (cargo, fuel, stores) | ±0.5% |
| gt | Gross tonnage | float |  | Yes | 3000 – 240000 | International Tonnage Certificate (ITC 69) | Port dues and regulatory thresholds | ±0.5% |
| nt | Net tonnage | float |  | Yes | 1500 – 120000 | International Tonnage Certificate (ITC 69) | Port dues | ±0.5% |
| teu_capacity | Nominal TEU capacity | int | TEU | Yes | 300 – 25000 | Bay plan / Capacity plan | Upper bound for stowage planning | exact |
| reefer_plugs | Reefer plugs | int | plugs | Yes | 0 – 2500 | Bay plan / Electrical plan | Reefer allocation and monitoring | exact |
| deck_rows_max | Max rows on deck | int | rows | Yes | 4 – 26 | Bay plan | Crane outreach and lashing | not cross-referenced |
| hold_rows_max | Max rows in hold | int | rows | Yes | 3 – 24 | Bay plan | Hold stowage limits | not cross-referenced |
| deck_tiers_max | Max tiers on deck | int | tiers | Yes | 2 – 12 | Bay plan / Cargo Securing Manual | Stack height, visibility and lashing limits | not cross-referenced |
| hold_tiers_max | Max tiers in hold | int | tiers | Yes | 2 – 13 | Bay plan | Hold stack height | not cross-referenced |
| deck_stack_wt20_t | Deck stack weight limit, 20 ft | float | t | Yes | 30 – 130 | Cargo Securing Manual | Maximum weight per 20 ft deck stack | not cross-referenced |
| deck_stack_wt40_t | Deck stack weight limit, 40 ft | float | t | Yes | 40 – 170 | Cargo Securing Manual | Maximum weight per 40 ft deck stack | not cross-referenced |
| hold_stack_wt20_t | Hold stack weight limit, 20 ft | float | t | Yes | 60 – 320 | Loading manual (tank-top strength) | Maximum weight per 20 ft hold stack | not cross-referenced |
| hold_stack_wt40_t | Hold stack weight limit, 40 ft | float | t | Yes | 80 – 420 | Loading manual (tank-top strength) | Maximum weight per 40 ft hold stack | not cross-referenced |
| hatch_cover_type | Hatch cover type | str |  | Yes |  | General Arrangement plan | Lid handling sequence at the quay | not cross-referenced |
| source_channel | Source channel | str |  | No |  | Coding record | How the source information arrived (for root-cause analysis) | not cross-referenced |
| last_coded_date | Last coded | date |  | Yes |  | Coding record | Change history | not cross-referenced |
| last_verified_date | Last verified | date |  | Yes |  | Audit record | Timeliness of verification | not cross-referenced |
