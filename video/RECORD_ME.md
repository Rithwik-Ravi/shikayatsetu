# ShikayatSetu Voice Recording Teleprompter (`video/RECORD_ME.md`)

You can record any (or all) of the numbered narration lines below in your own voice and drop the files into `video/voice/` as `line_01.m4a` (or `.wav` / `.mp3`). When you run:

```bash
bash video/build.sh --voice auto
```

the pipeline automatically uses your human recording for every `line_NN` file present in `video/voice/`, and seamlessly fills any remaining lines with the processed Indian-English neural voice (`en-IN-NeerjaExpressiveNeural` / Sarvam Bulbul).

> **Which lines matter most to record yourself?**  
> **Lines `line_07` through `line_10` (Beat 3 — Our Story, ~0:38–1:05).** Recording just those four personal founder-story lines in your own voice gives the video immediate human warmth and authenticity.

---

## Five Quick Recording Tips

1. **Quiet room:** Sit away from ceiling fans, AC vents, or bare echoey walls (a bedroom with curtains or a closet nearby works great).
2. **Phone voice recorder is fine:** Standard iOS Voice Memos or Android Recorder (`m4a` or `wav`) has plenty of clarity; our pipeline automatically applies an 80 Hz high-pass filter, gentle 2:1 leveling, and -16 LUFS loudness matching.
3. **Mouth about 20 cm from the mic:** Hold the phone slightly off-axis (at a 30-degree angle from your mouth) so plosives ("p", "b") do not pop.
4. **Read each line twice:** Pause for one second, read the line at a natural conversational pace (~145 words per minute), and trim or keep the cleaner take.
5. **Name files `line_NN.m4a` (or `.wav` / `.mp3`):** Place them inside `video/voice/` (for example, `video/voice/line_07.m4a`, `video/voice/line_08.m4a`). You can also optionally record user demo utterances as `video/voice/user_demo_a.m4a`, `user_demo_b.m4a`, or `user_demo_c.m4a` (when human `user_*.wav/m4a/mp3` files exist, the synthetic-voice honesty badge is automatically dropped).

---

## Numbered Teleprompter Script (`line_01` – `line_24`)

### Beat 1 · Cold-Open Hook (`0:00 – 0:09`)
- **`line_01`** *(~2.9s)*:  
  "You can be completely right, and still lose."
- **`line_02`** *(~5.5s)*:  
  "Not because of the facts. Because you went to the wrong place, or skipped one step."

### Beat 2 · It Really Happens — In the News & Courts (`0:09 – 0:38`)
- **`line_03`** *(~6.1s)*:  
  "Across India, State Consumer Commissions dismiss valid complaints over pecuniary jurisdiction."
- **`line_04`** *(~5.7s)*:  
  "People pick a higher forum by what they claim, when the law fixes it strictly by what they paid."
- **`line_05`** *(~5.3s)*:  
  "And banking complaints get closed because the customer hadn't written to the bank first."
- **`line_06`** *(~5.4s)*:  
  "The rules are public, but written for lawyers. People find out after they're rejected."

### Beat 3 · Why We Built It — Our Story (`0:38 – 1:05`) ⭐ **[Most Important to Record Yourself]**
- **`line_07`** *(~6.9s)*:  
  "When Anuroop and I studied bank debits, rejected mediclaims, and faulty purchases, we saw the same trap."
- **`line_08`** *(~6.4s)*:  
  "People had real proof. Yet they lost over the forum, a skipped thirty-day step, or a deadline."
- **`line_09`** *(~5.5s)*:  
  "Each rejection cost months of waiting, and often the entire claim when time ran out."
- **`line_10`** *(~4.4s)*:  
  "When you've lost money, speaking in your own language should be enough."

### Beat 4 · Product Reveal (`1:05 – 1:15`)
- **`line_11`** *(~1.8s)*:  
  "So we built ShikayatSetu."
- **`line_12`** *(~5.8s)*:  
  "You talk, in Hindi, English, or Hinglish. It checks the rules first."

### Beat 5 · Demo A: Refund, Wrong Forum & Self-Correction (`1:15 – 1:50`)
- **`line_13`** *(~5.8s)*:  
  "A messy sentence. He corrects himself, and wants the State Commission because the claim is big."
- *`[User Voice — user_demo_a]` (~11.8s)*:  
  *"Maine Voltas ka AC 62 hazaar... nahi nahi, 65 hazaar mein pichle mahine kharida tha, woh kharab nikla aur mujhe 60 lakh compensation ke liye State Commission jaana hai."*
- **`line_14`** *(~4.7s)*:  
  "Sixty-two thousand is struck through. Sixty-five thousand is kept."
- **`line_15`** *(~6.9s)*:  
  "The forum depends on what he paid. ShikayatSetu catches it, asks one question, and reads the amount back."
- *`[App Voice — app_demo_a_readback]` (~7.4s)*:  
  *"Kripya mukhya jaankari confirm karein — Amount: sixty-five thousand rupees; Party: Voltas Limited."*

### Beat 6 · Demo B: Bank Case, Blocked (`1:50 – 2:10`)
- **`line_16`** *(~3.6s)*:  
  "A bank case. Money was debited by U P I."
- *`[User Voice — user_demo_b]` (~8.1s)*:  
  *"Mere SBI account se kal 25 hazaar rupaye UPI se kat gaye, maine abhi tak bank mein koi complaint nahi ki hai."*
- **`line_17`** *(~8.1s)*:  
  "He never wrote to the bank. Most tools would let him file. This stops him, says why, and drafts the first letter."

### Beat 7 · Demo C: Insurance Claim, Ready (`2:10 – 2:22`)
- **`line_18`** *(~2.6s)*:  
  "And when everything is in order, it says so."
- *`[User Voice — user_demo_c]` (~7.4s)*:  
  *"Star Health rejected my mediclaim of five lakh rupees, forty-five days after my written complaint to the insurer."*
- **`line_19`** *(~4.4s)*:  
  "Ready for the Insurance Ombudsman, with the complete filing packet."

### Beat 8 · Trust and Proof (`2:22 – 2:38`)
- **`line_20`** *(~5.5s)*:  
  "The A I never decides. Every verdict comes from a rules file with its source."
- **`line_21`** *(~5.7s)*:  
  "It's tested: 14 of 15 exact matches on our held-out evaluation cases."
- **`line_22`** *(~3.3s)*:  
  "And it runs with one command and no keys."

### Beat 9 · The Ask (`2:38 – 2:50`)
- **`line_23`** *(~4.4s)*:  
  "We want to start with Common Service Centres and legal-aid clinics."
- **`line_24`** *(~2.4s)*:  
  "Try it. The link is below."
