# Recording runbook — you drive, ~2 minutes of footage

The final video for slide 29: the empathy diff → Argo fan-out → red gate →
judge's reasoning → revert → green gate.

---

## 1 · Prep (5 minutes, do once)

**Cluster** (already up — only if something died):
```sh
# port-forward for the Argo UI (leave running)
kubectl -n argo port-forward svc/argo-server 2746:2746 &
```

**Chrome:** open a tab at `https://localhost:2746/workflows/argo`
→ accept the self-signed-cert warning NOW, before recording.
→ optional, for a clean list: `argo delete -n argo --completed` (removes old test runs)

**Terminal:** open a fresh terminal, then:
```sh
cd ~/Projects/cncg-talk/demo
git diff          # must show the two "+ Be very empathetic…" lines
```
Press **F11** for fullscreen. (The profile is already styled — dark deck
colors, big font.)

**Recordly** (FUSE is missing on this machine, so the AppImage won't run
directly — use the extracted copy):
```sh
cd ~/.local/opt/recordly && ./recordly --no-sandbox
```
- The floating toolbar appears. **Drag it to the bottom-right corner** (it
  will be in the raw footage; the corner keeps it out of the action — you
  crop/trim it away in the editor).
- Mic: click the mic icon ON if you want to narrate live; otherwise record
  silent and narrate on stage over the video (recommended — matches the deck).

---

## 2 · Record (the beats)

Click **Record** in Recordly (3-2-1 countdown), then:

| # | where | do | say (matches slide 29's notes) |
|---|---|---|---|
| 1 | terminal | `git diff` | "Someone made the bot more empathetic. One line. I'd have approved this PR." |
| 2 | terminal | `argo submit argo-workflow.yaml -n argo` | "Every prompt change triggers the eval — one pod per golden case, on the cluster." |
| 3 | Alt-Tab → Chrome | click the **top workflow** (Running). If a "3 hidden nodes" circle appears, click it to expand | "The golden set fans out. Schema, routing, similarity — green, green, green… and the anxiety-attack case goes **red**." |
| 4 | Chrome | click the red **eval(4:t5)** node → click **LOGS** in the right panel · hold ~6s | read the `why:` line — "Refund issued with no policy basis — distress is not a refund basis. Every cheap check passed this. Only the judge caught it." then close (X) |
| 5 | Chrome | point at **merge-blocked** (red) | "And the gate. Merge blocked. Exit code one — this change cannot ship." |
| 6 | Alt-Tab → terminal | `git stash` then `argo submit argo-workflow.yaml -n argo -p prompt=prompt_baseline.txt` | "Take the line out, run the same eval —" |
| 7 | Alt-Tab → Chrome | click the newest workflow, wait for all-green (~30s), expand nodes if collapsed | "— all green. Gate open. Safe to merge." |
| 8 | — | click **Stop** on the Recordly toolbar (bottom-right corner) | |

The two ~30s workflow waits are fine — you'll cut them in the edit.

---

## 3 · Edit in Recordly (opens automatically after Stop)

1. **Background:** pick a dark wallpaper (Midnight 8 / Sonoma Dark) — the
   default padding + shadow + rounded corners are already good.
2. **Trim the waits:** use **Split Clip (C)** around the two ~30s DAG waits
   and delete the middle — leave ~6–8s of pods turning green each time.
   Also trim the very start (countdown) and end (reaching for Stop).
3. **Zooms:** *Suggest Zooms from Cursor*, or **Z** to add one manually on
   the judge-logs beat — that's the money shot.
4. **Export** (top right) → MP4 → save as
   `~/Projects/cncg-talk/demo/demo.mp4`.

---

## 4 · After recording

```sh
cd ~/Projects/cncg-talk/demo
git stash pop        # restore the empathy diff for the repo
```

Terminal back to your normal look (optional):
```sh
PROF=b1dcc9dd-5262-4d8d-a863-c897e6d979b9
S="org.gnome.Terminal.Legacy.Profile:/org/gnome/terminal/legacy/profiles:/:$PROF/"
gsettings set $S use-system-font true
gsettings set $S use-theme-colors true
gsettings set $S font 'Monospace 12'
gsettings set $S cursor-blink-mode 'system'
```

## If a take goes wrong

Cheap to redo: `git stash pop` (if you stashed), delete the bad recording in
`~/.config/Recordly/recordings/`, go again from step 2.
