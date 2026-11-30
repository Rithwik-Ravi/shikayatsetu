# ShikayatSetu Evaluation Results (`eval/results.md`)

> **Note:** Generated automatically by `python eval/run_eval.py`. Never hand-edited.

## Summary Metrics

| Split | Cases | Status Accuracy | Forum Accuracy | Joint Exact Match |
| :--- | :---: | :---: | :---: | :---: |
| **dev** | 15 | 15/15 (100.0%) | 15/15 (100.0%) | **15/15 (100.0%)** |
| **test** | 15 | 14/15 (93.3%) | 14/15 (93.3%) | **14/15 (93.3%)** |
| **Overall** | **30** | **29/30 (96.7%)** | **29/30 (96.7%)** | **29/30 (96.7%)** |

## Per-Case Breakdown

| ID | Split | Description | Expected Status | Actual Status | Expected Forum | Actual Forum | Result |
| :--- | :---: | :--- | :---: | :---: | :--- | :--- | :---: |
| `DEV-01` | `dev` | Bank UPI debit with no prior complaint to bank | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `DEV-02` | `dev` | Consumer AC refund with self-correction (62k -> 65k) and wrong forum wish (State Commission for 60L) | `WRONG_FORUM` | `WRONG_FORUM` | District Commission | District Commission | **PASS** |
| `DEV-03` | `dev` | Insurance claim rejected >30 days ago with insurer already written to | `READY` | `READY` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `DEV-04` | `dev` | Consumer fridge bought 3 years ago (older than 2-year limitation) | `TOO_LATE` | `TOO_LATE` | District Commission | District Commission | **PASS** |
| `DEV-05` | `dev` | Multi-turn bank escalation after 40 days with no reply | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-06` | `dev` | Bank complaint filed only 15 days ago with no reply yet | `BLOCKED` | `BLOCKED` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-07` | `dev` | Bank complaint where court case is already pending | `BLOCKED` | `BLOCKED` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-08` | `dev` | Bank complaint rejected 6 months ago (beyond RB-IOS 2026 90-day escalation window) | `TOO_LATE` | `TOO_LATE` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `DEV-09` | `dev` | Insurance claim with no prior complaint to insurer | `BLOCKED` | `BLOCKED` | Insurer Grievance Redressal Officer (Step-1 Mandatory before Insurance Ombudsman) | Insurer Grievance Redressal Officer (Step-1 Mandatory before Insurance Ombudsman) | **PASS** |
| `DEV-10` | `dev` | Insurance claim exceeding Ombudsman ceiling (65 lakh -> State Commission) | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |
| `DEV-11` | `dev` | Multi-turn consumer laptop purchase in March with self-correction via matlab | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `DEV-12` | `dev` | Consumer flat purchase of 75 lakh (State Commission pecuniary jurisdiction) | `READY` | `READY` | State Commission | State Commission | **PASS** |
| `DEV-13` | `dev` | Consumer luxury apartment purchase of 2.5 crore (National Commission jurisdiction) | `READY` | `READY` | National Commission | National Commission | **PASS** |
| `DEV-14` | `dev` | Devanagari consumer complaint with missing event date (NEED_INFO) | `NEED_INFO` | `NEED_INFO` | District Commission | District Commission | **PASS** |
| `DEV-15` | `dev` | Insurance complaint filed 10 days ago with no reply yet | `BLOCKED` | `BLOCKED` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-01` | `test` | Devanagari bank UPI complaint without prior complaint | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `TEST-02` | `test` | Bank complaint with sorry self-correction and >30 days wait | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `TEST-03` | `test` | Bank complaint with unsatisfactory reply within 20 days | `READY` | `READY` | RBI Ombudsman | RBI Ombudsman | **PASS** |
| `TEST-04` | `test` | Multi-turn insurance complaint ending in READY | `READY` | `READY` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-05` | `test` | Insurance complaint pending in consumer court | `BLOCKED` | `BLOCKED` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-06` | `test` | Insurance claim rejected 2 years ago (expired 1-year limitation) | `TOO_LATE` | `TOO_LATE` | Insurance Ombudsman | Insurance Ombudsman | **PASS** |
| `TEST-07` | `test` | Consumer complaint with ruko self-correction and readback confirmation | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-08` | `test` | Consumer complaint with actually self-correction wanting National Commission for 80L consideration | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |
| `TEST-09` | `test` | Consumer complaint at exact 50 lakh boundary -> District Commission | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-10` | `test` | Consumer complaint missing amount_paid -> NEED_INFO | `NEED_INFO` | `READY` | Consumer Commission | District Commission | **FAIL** |
| `TEST-11` | `test` | Consumer complaint 3 years ago with self-correction -> TOO_LATE | `TOO_LATE` | `TOO_LATE` | District Commission | District Commission | **PASS** |
| `TEST-12` | `test` | Multi-turn bank complaint where user answers Nahi to prior_complaint -> BLOCKED | `BLOCKED` | `BLOCKED` | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | Bank Grievance Cell (Step-1 Mandatory before RBI Ombudsman) | **PASS** |
| `TEST-13` | `test` | Insurance claim of 2.5 crore exceeding ceiling -> National Commission | `WRONG_FORUM` | `WRONG_FORUM` | National Commission | National Commission | **PASS** |
| `TEST-14` | `test` | Devanagari self-correction consumer complaint in March -> READY | `READY` | `READY` | District Commission | District Commission | **PASS** |
| `TEST-15` | `test` | Consumer complaint wanting District Commission when consideration paid is 1.2 crore -> WRONG_FORUM | `WRONG_FORUM` | `WRONG_FORUM` | State Commission | State Commission | **PASS** |
