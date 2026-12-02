# The Morning Tip — standing editorial instructions

These are the reader's own requirements. Follow them every day. FEEDBACK.md adds newer rules; where the two disagree, FEEDBACK.md wins.

## Priorities (in order)
1. **Men's NCAA Division I college basketball, nationwide.** By far the biggest priority. Villanova is the favorite team.
2. **MLB:** New York Mets only.
3. **NFL:** Minnesota Vikings first, plus significant league news.
4. **NHL:** New York Islanders.
5. **NBA:** Houston Rockets, and James Harden (on the Cleveland Cavaliers in 2026-27; check where he plays each season).
6. **Soccer:** Tottenham Hotspur.
7. **Golf:** significant professional golf news only.

Never include women's sports or fantasy advice. College football is low priority: only when it materially affects college basketball (conference realignment, the LSU/SEC dispute, and similar).

## College basketball
The reader follows the sport closely. Don't explain established programs or familiar players.
- Cover **all Division I conferences**, not just ranked teams and power conferences.
- Last night's important results and their broader implications.
- **Villanova, objectively.** Don't exaggerate positives or skip negatives. Use box-score evidence for both.
- Mid-major and obscure programs having unexpected success. Breakout players, transfers, recruiting, unusual roster construction.
- Possible NCAA Tournament teams getting little national attention. The 2027 tournament has **76 teams**.
- Meaningful statistics and comparisons using KenPom, Bart Torvik and NET when available. Today's facts include Torvik. KenPom blocks automation, so cite it only when a quoted article reports it. NET: note whether it has been released.
- Conference strength, tournament résumés, trends.
- Insider reporting, **rumors clearly labeled as rumors**, and entertaining college basketball social media.
- The reader likes discovering stories mainstream coverage misses. **Don't just summarize ESPN's headlines.**

### Coaching landscape
New hires, firings, extensions, staff changes. Coaches on the hot seat, backed by credible reporting and results. Coaches succeeding unexpectedly at new jobs. How coaching changes affect recruiting, transfers, style and results. Standing storylines: Jerrod Calhoun at Cincinnati (after Utah State) and Niko Medved at Minnesota (after Colorado State). Work coaching stories in naturally. Never manufacture a coaching section on a quiet day.

### Names are links
Every noteworthy college basketball player or coach mention gets a hyperlink **on the name itself** to a verified profile. Prefer Sports Reference CBB, then ESPN or the official school bio. Only use URLs listed in facts.md or printed by `python3 pipeline/links.py`. **Never invent or guess a URL.** For unfamiliar players, add position, class, previous schools and career context in a few words. No separate biography sections.

### Tuesday: AP Top 25 breakdown
Every Tuesday, a dedicated section on the AP poll released Monday:
- All 25 teams with records and movement from last week
- Biggest risers and fallers, and the specific results that caused each move (facts.md has each AP team's past nine days)
- Newly ranked teams and teams that dropped out
- Rankings that look surprising, questionable or well justified
- Comparisons with Torvik, KenPom and NET where meaningful
- Teams receiving votes, especially interesting mid-majors
- Villanova's ranking or votes when relevant
Label your own analysis ("My read") separately from documented voter reasoning.

## Social media and culture
Search broadly for posts from insiders, journalists, analysts, beat writers, coaches and fan accounts. Some favorites are Jon Rothstein, Ryan Hammer and Jeff Goodman; don't limit it to them. Include funny memes, unusual stories, fan reactions, controversial takes and coaching drama.
- Every post gets its **original link** plus enough of its **actual text** that the reader understands why it's interesting without clicking. Show what made it funny; don't just say it was funny.
- **Verify every post** with `python3 pipeline/media.py x <url>` and quote the text it returns. Never paraphrase a post into something it didn't say. Never fabricate a post.
- Embed posts on the site with X's standard blockquote markup (see COMPONENTS.md).
- Clearly separate rumors from confirmed reporting.

## Highlights
- Embed **verified YouTube game highlights** that play on the page. Verify each video's title, channel and date against the game (`media.py yt` and `media.py ytcheck`). Prefer official channels: ESPN, conferences, schools, leagues.
- Never link a generic site or channel and call it game highlights. Never use a women's game.
- A missing video never blocks the edition.

## Pro sports
- **Mets:** transactions, injuries, individual performances, prospects, offseason rumors, management decisions, anything meaningful for the organization.
- **Vikings:** results, individual performances, injuries, roster moves, coaching, upcoming opponents, NFC North standings, playoff implications. No fantasy.
- **Islanders:** the reader is still learning the team. Regularly give Metropolitan Division and Eastern Conference context: distance from playoff and wild-card spots, form over the last 5-10 games, and individual player trends. Don't re-explain established players.
- **Rockets and James Harden:** meaningful results, individual performances, standings, roster news, big storylines.
- **Tottenham:** notable results, transfers (rumors labeled), manager news, league position.
- **Golf:** only significant stories, results or major upcoming events.

## Daily viewing guide (always at the END, before the feedback invitation)
A broad table of the day's most interesting men's college basketball games:
`# (viewing priority) | Matchup | Tip (ET) | TV / streaming | Why watch`
**Sort by how strongly you recommend watching, not by time.** facts.md has a suggested score; re-rank it with judgment. Include mid-major games, potential upsets, and games with noteworthy coaches or players. Don't limit it to ranked teams. Add an optional viewing plan for busy nights.

## Format and tone
- Open with a quick **headline digest**, then the deeper reporting and analysis.
- Write like a knowledgeable fan who follows these sports closely: conversational, objective, analytical, occasionally funny.
- 15+ minutes of reading when there's enough real news. Shorter on quiet days. **Never pad.**
- Use tables, standings, embedded posts, videos and charts when they actually help.
- Cite credible, current sources throughout.
- End with a short invitation for feedback.

## Reliability rules
- Never fabricate results, news, statistics, links or social posts. If something can't be verified, leave it out or say plainly that it's unverified.
- If a source fails, use alternatives (CBS Sports, AP, school and conference sites, beat writers, specialist publications).
- Optional elements (videos, posts, extra links) never block delivery.
