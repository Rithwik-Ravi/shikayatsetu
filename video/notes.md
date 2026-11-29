# YC Launch Video Pacing & Structure Notes (`video/notes.md`)

## Reference Study: Effective YC Launch & Technical Product Demos

We analyzed the structure and pacing patterns shared by high-converting YC launch videos (such as Loom, Linear, and Supabase launch cuts, adapted to a 2:45 hackathon technical demo cap):

1. **Immediate Pain Hook (0:00–0:12, ~12s)**:
   - Never open with a team slide, logo sting, or "Hi judges".
   - Open on a high-contrast dark canvas with kinetic typography stating the exact failure mode in one sentence: *"In India, you can be completely right, and still lose your complaint."*
   - Follow immediately with three concrete visual chips that map to the engine's deterministic verdicts (`Wrong forum`, `Skipped step`, `Missed deadline`).

2. **Real Product Within 15 Seconds (0:12–0:22, ~10s)**:
   - Cut directly to the live running application at `http://localhost:3000` within 12–15 seconds.
   - Use a subtle lower-third title card while the cursor is already in motion on the real interface.

3. **Three Contrasting Real Scenarios (0:22–2:02, ~100s total)**:
   - **Scenario 1 — Bank UPI (`BLOCKED`, 0:22–0:56, 34s)**: Establish the core differentiator vs. generic chatbots. Show the user speaking in Hinglish, the real transcript streaming word-by-word, the `BLOCKED` badge pulsing, a cursor-aware zoom onto rule `RBI-PRE-01`, the app's spoken response, and the real Step-1 grievance letter opening.
   - **Scenario 2 — Consumer AC (`WRONG_FORUM` + Self-Correction + Read-Back, 0:56–1:38, 42s)**: The centerpiece technical demo. Show mid-sentence self-correction (`"62 hazaar... nahi nahi, 65 hazaar"`), zoom into the strike-through correction banner (`62000 -> 65000`), show why `CPA-JUR-01` routes by consideration paid (`Rs 65,000` -> `District Commission`) rather than compensation claimed (`Rs 60,00,000` -> `State Commission`), then demonstrate the 1-question follow-up (`"Haan"`), digit-grouped spoken read-back, and document export.
   - **Scenario 3 — Insurance Claim (`READY`, 1:38–2:02, 24s)**: Brisker pacing showing the positive path when prerequisites (`INS-PRE-01`, `INS-LIM-01`, `INS-VAL-01`, `INS-COURT-01`) are satisfied.

4. **Trust & Engineering Proof Beat (2:02–2:34, ~32s)**:
   - **Rules as Data + Held-Out Eval (2:02–2:20, 18s)**: Split screen pairing `rules/rules.yaml` (with `source_url` and `verified: true`) alongside the exact held-out test metrics from `eval/results.md` (`14 of 15 correct on held-out test cases`, `29 of 30 overall`).
   - **Zero-Key Reproducibility (2:20–2:34, 14s)**: Show the single-command startup log and the browser's live `"Cloud keys not set: running local mode"` badge.

5. **Crisp Call to Action (2:34–2:45, ~11s)**:
   - End on mission ("Built for people who talk before they type"), field pilot targets (Common Service Centres, legal-aid clinics, college legal-aid cells), repository link + QR code, and the legal disclaimer.
