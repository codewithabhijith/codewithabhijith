# Profile cards — setup and push

This bundle is intended for the `codewithabhijith/codewithabhijith` profile repository.

## Files

- `README.md` — the profile page, assembled from the generated cards.
- `profile/render.py` — the single Python renderer; creates all SVG cards and refreshes the README.
- `profile/icons.json` — Simple Icons SVG path data used by the technology orbit.
- `profile/cards/` — the 14 generated SVG cards.
- `.github/workflows/profile-cards.yml` — daily, manual, and `profile/**` push workflow.

## Install / run locally

```powershell
py -3.12 -m pip install -r requirements.txt
$env:GITHUB_TOKEN = "YOUR_GITHUB_TOKEN"
python profile/render.py
```

The token is used only at runtime for GitHub GraphQL data. Do not commit it. A fine-grained token with public profile/repository read access is sufficient locally. GitHub Actions uses its built-in `secrets.GITHUB_TOKEN` and the workflow grants `contents: write`.

For a still preview (final animation frame):

```powershell
$env:STATIC = "1"
python profile/render.py
Remove-Item Env:STATIC
```

Without `GITHUB_TOKEN`, the renderer deliberately uses labelled sample data. The sample values are not claims about the account. The daily workflow refreshes live profile data, achievements, avatar, fonts and generated SVGs when run in GitHub Actions.

## Push

Copy the bundle contents into the root of `codewithabhijith/codewithabhijith`, preserving the `.github` folder, then commit and push. The action commits **only** `profile/cards/` when the generated SVGs change; the README and renderer are part of your initial push.

## Important data notes

- GitHub contribution totals and language bytes come from the GraphQL API. Language totals cover the owner repositories returned in the query (up to 100 repositories).
- Pull-request and issue contribution figures are GitHub contribution totals, not a count of all private activity.
- Achievement labels are best-effort parsed from the public achievements page; GitHub may change that page's markup.
- Project cards use matching public repository URLs when the live repository names match the project keywords. Otherwise they link to your GitHub profile rather than inventing a repository URL.
- The competitive-programming cards are marked “tracking soon” because no platform handles or verified counts were supplied.
- Komarev's profile-view badge is loaded by the README as an external image.

The seven-link strip currently uses the supplied GitHub, email and LinkedIn destinations plus service/homepage destinations for Portfolio, LeetCode, CodeChef and HackerRank. Replace those four with your exact deployed portfolio and coding-profile URLs when you have them.
