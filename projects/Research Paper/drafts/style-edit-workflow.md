# Adversarial Style Revision Loop

You are orchestrating an iterative prose revision loop. Your task is to take a piece of philosophical writing and improve it through adversarial rounds of drafting, critique, and mechanical scoring.

## Reference
Style guide: `projects/Research Paper/drafts/styleguide-prompt.md`
Arbiter script: `projects/Research Paper/drafts/style_arbiter.py`

---

## Setup

First, ask the user for:
1. **Source text** — the passage to revise (can be a file path or pasted text)
2. **Max rounds** — how many revision rounds to run (default: 3)
3. **Stop condition** — "auto" (stop when 2 consecutive rounds show no mechanical improvement) or "ask" (ask user after each round)

Write the source text to a temp file: `/tmp/style-draft-r0.md`
Note its path as `$DRAFT`.

---

## Round Loop

For each round N (1, 2, 3...):

### Step 1: Read the style guide
Read `projects/Research Paper/drafts/styleguide-prompt.md` to arm yourself with the constraints and good examples.

### Step 2: Launch the Writer subagent
Use the Task tool with `subagent_type: "general"`. The prompt must contain:

```
You are a continental philosophy prose stylist. Follow these instructions exactly.

## Style Constraints (non-negotiable)
[COPY THE FULL STYLE GUIDE CONTENT HERE, especially the Negative Constraints and the <example_good> examples]

## Source Text
[PASTE THE CURRENT DRAFT FROM $DRAFT]

## Criticisms from Previous Round
[PASTE THE PREVIOUS CRITIQUE, or "None (first round)"]

## Instructions
1. First output a [DRAFT] section with your revision.
2. Then output a [SELF-CRITIQUE] section identifying:
   - Every banned word used
   - Every paragraph ending that sounds like a conclusion
   - Where prose diverges from the good examples
   - Where sentence/paragraph lengths are too uniform
   - Where the dialectical movement stalls
Do NOT rewrite in the critique section. Only identify problems.
```

Save the Writer's output to `/tmp/style-writer-r{N}.md`

### Step 3: Launch the Critic subagent
Use the Task tool with `subagent_type: "general"`. The prompt must contain:

```
You are an adversarial prose critic. 

## Style Guide
[COPY THE FULL STYLE GUIDE CONTENT HERE]

## Draft to Critique
[PASTE THE [DRAFT] SECTION FROM STEP 2]

## Author's Self-Critique
[PASTE THE [SELF-CRITIQUE] SECTION FROM STEP 2]

## Previous Critiques
[PASTE ALL PRIOR CRITIQUES, or "None (first round)"]

## Instructions
Write a surgical critique covering:
1. Banned vocabulary — list every banned word with quotes
2. Banned structures — quote every conclusion-flavored paragraph ending
3. Rhythm & asymmetry — where sentence/paragraph lengths fail to vary; where a complex thought lacks a following short sentence
4. Dead sentences — quote them, explain why they fail
5. Dialectical structure — where transitions fail, where the argument stalls
6. What the self-critique missed

Be specific. Quote the text. Name the problem.
```

Save the Critic's output to `/tmp/style-critic-r{N}.md`

### Step 4: Run the Arbiter
Extract just the [DRAFT] section from the Writer's output and save it as `/tmp/style-draft-r{N}.md`.

Run the mechanical metrics:
```bash
python projects/Research Paper/drafts/style_arbiter.py /tmp/style-draft-r{N}.md
```

If N > 1, also run the comparison:
```bash
python projects/Research Paper/drafts/style_arbiter.py /tmp/style-draft-r{N}.md --compare /tmp/style-metrics-r{N-1}.json
```

Save the JSON output to `/tmp/style-metrics-r{N}.json`

### Step 5: Report to User
Output a clean status report:

```
# Round {N} Complete

## Metrics Comparison
[PASTE THE ARBITER OUTPUT, INCLUDING DELTA FROM PREVIOUS IF APPLICABLE]

## Writer's Self-Critique Summary
[2-3 sentence summary of what the writer identified]

## Critic's Key Points
[3-5 most important criticisms, quoted]

## Decision
```

If stop condition is "ask": ask "Continue to round {N+1}? (y/n)"
If stop condition is "auto":
- If `banned_total` and `conclusion_total` are both 0 AND the metrics delta shows no improvement from N-1 to N: "Style has converged. Stopping."
- If N >= max rounds: "Max rounds reached. Stopping."
- Otherwise: continue automatically.

If continuing, set `$DRAFT = /tmp/style-draft-r{N}.md` and go to Step 2.

### Step 6: On Completion
When the loop stops, present the final draft and a summary of improvements across all rounds:

```
# Final Draft

[FULL TEXT OF FINAL DRAFT]

# Improvement Summary

| Metric | Round 1 | Round 2 | ... | Final |
|--------|---------|---------|-----|-------|
| Banned words | X | Y | ... | 0 |
| Conclusion endings | X | Y | ... | 0 |
| Very short sentences | X | Y | ... | Z |
| Very long sentences | X | Y | ... | Z |
| Sent length σ | X | Y | ... | Z |

The final draft is saved at `/tmp/style-draft-r{N}.md`.
```
