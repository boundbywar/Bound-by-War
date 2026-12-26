# Bound by War 40K meta site

A public team site rebuilt by GitHub Actions and hosted on GitHub Pages. No billing details needed.

## Pages
- **Meta** (`index.html`): winning lists, faction and detachment charts, win rates, "What the pros say".
- **History**: faction win rates week by week (grows every Wednesday).
- **Matchups**: each army's win rate into every faction, with your team's armies first.
- **Team**: practice games, tournament results and the army list library, added through GitHub forms.
- **Events**: upcoming 40k events from Listhammer, with who on the team is going.

## When it updates
- **Every Wednesday 18:00 UTC**: everything from Listhammer, the rules update check, the "Latest from the pros" feed and the Discord post.
- **Within a couple of minutes of any form being submitted, edited or closed**: Team and Events pages.
- **Any time**: Actions → Weekly meta rebuild → Run workflow.

## Settings
- `team.json`: members and their armies (first names or tags only), extra factions, event regions for the Events dropdown (England, Scotland, Wales, Northern Ireland and US GTs by default), and `allow_anyone` (leave `false` so only collaborators' forms count).
- Optional secrets (Settings → Secrets and variables → Actions):
  - `DISCORD_WEBHOOK`: post the weekly summary to a Discord channel.
  - `GEMINI_API_KEY`: a free Google AI Studio key, to add a short AI summary above the pro links. Optional variable `GEMINI_MODEL` changes the model.
- Optional variable `SITE_URL` if you use a custom domain.

## Mathhammer unit library
Type a unit or target name on the Mathhammer tab and pick it from the suggestions. Saved units stay in each person's browser. To share one with the team, click **Copy for team library** and paste it into the `attackers` or `targets` list in `data/units.json` (edit it on GitHub with the pencil icon). It appears for everyone after the next rebuild.

## Removing an entry
Close its issue as **not planned**.

Data: listhammer.info (credited on every page). Pro links: Art of War, Vanguard Tactics, Glasshammer, UKTC and Spikey Bits feeds.
