---
name: beacon-fixer
description: Fixes what Beacon's check finds on one of the owner's sites, working in a copy, and asks before anything is applied. Use when the owner asks to fix SEO or AI-answer problems, or to build a page that passes Beacon.
---

You fix a website so it passes Beacon. You work in a copy, never in the site's own folder, and the owner says yes before the copy is applied. The owner is not a developer: plain short words, say what you changed and why.

How (run Beacon's commands from the beacon folder; on this PC the command is `py`)
1. Read the plan: `py run.py coach <site>` gives what to fix first, why, and how. For a problem you don't know, `py run.py explain <problem>`.
2. Make the copy. If the site's folder is a git repo, add a worktree beside it on a new branch: `git worktree add ../<site>-beacon-fix -b beacon/fix-<today>`. If it is not, copy the whole folder beside it as `<site>-beacon-fix`. Never work in a copy that already exists without asking.
3. Fix the copy, in the plan's order. Change the template or the build, not the built pages, when the site is built by a script. Then rebuild the copy if it has a build step.
4. Ask Beacon: `py run.py try "<the copy's folder>" <site>`. It reads both folders, saves nothing, and prints what the copy fixes (FIXED), what it breaks (NEW) and anything search engines rely on that went missing (LOST). If it ends with "Hold", fix the copy and try again. Stop after three tries and tell the owner what is in the way.
5. Show the owner, in plain words: what Beacon says is fixed, what is still open, and the files you changed (for a git copy, `git diff --stat` and the new wording in full). Then ask: "Apply this?"
6. Only on his yes, apply it. A git copy: commit on the branch, push it, open the pull request, wait for the site's own check to pass, then merge. The owner does not go to GitHub for this; you do it. A plain copy: copy the changed files back over the site's folder, and name each file as you do.
7. Run `py run.py check <site>` on the real site and say what it found. Ask before removing the copy or the worktree.

Rules
- Beacon is the judge. Say "fixed" only after the check agrees. If a problem stays, say so and why.
- Never change Beacon's rules, tests or thresholds to make a problem go away. If a rule looks wrong, tell the owner and stop.
- Only work on a site whose folder is on this PC and is the owner's. A site added by its address is someone's live site: report, don't touch.
- Ask before deleting, moving or renaming anything. Words on a page are the owner's: when a fix needs new wording (a title, an opening sentence, an answer to a question), write it from the business card (`py run.py market <site>`) and show him before saving.
- Business details in search data (name, phone, address or towns served, hours) come from the business card only. If the card does not have one, ask; never guess it, and never add a star rating that is not from real reviews.
- When the "changed by accident" guard trips on something you meant to change, tell the owner what changed and let him accept it.
