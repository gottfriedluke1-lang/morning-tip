# HTML components for data/<date>/body.html

`render.py` wraps the body in `site_template/page.html` (masthead, fonts, stylesheet, X embed script). Write **only the body**. Use these blocks and classes; don't add new CSS or `<style>`/`<script>` tags. `examples/2026-12-02-body.html` is a complete reference edition.

The body is a sequence of `<div class="wrap">…</div>` reading columns. Close the column before a full-width band (`<section class="band">`), then open a new `wrap` after it.

```html
<div class="wrap">
  <h2><span class="tag">The 90-second version</span>Headline digest</h2>
  <ul class="digest">
    <li><span class="lg cbb">CBB</span><span><b>Lead fact.</b> Why it matters.</span></li>
    <li><span class="lg">NFL</span><span>…</span></li>
  </ul>

  <h2><span class="tag">College basketball · last night</span>Section title</h2>
  <h3>Sub-story headline</h3>
  <p>Text with a linked name: <a href="https://www.sports-reference.com/cbb/players/luigi-suigo-1.html">Luigi Suigo</a>.</p>
  <p><span class="chip mine">My read</span>Your own analysis, kept separate from reporting.</p>
  <p><span class="chip rumor">Rumor</span>Unconfirmed report, with its source named.</p>

  <div class="tbl"><table>
    <thead><tr><th>Team</th><th class="num">Torvik</th><th>Note</th></tr></thead>
    <tbody><tr class="hl"><td>Highlighted row</td><td class="num">54</td><td>…</td></tr></tbody>
  </table></div>

  <div class="statline">
    <div><span class="k">Suigo</span>   32 pts · 12-14 FG · 9 reb</div>
  </div>

  <div class="ledger">
    <div class="plus"><h4>What was good</h4><ul><li>…</li></ul></div>
    <div class="minus"><h4>What wasn't</h4><ul><li>…</li></ul></div>
  </div>

  <div class="callout"><h4>Label</h4><p style="margin:0">Boxed aside.</p></div>

  <!-- Playable YouTube highlight (verified with media.py). Use for the 2-4 best videos. -->
  <div class="video"><iframe src="https://www.youtube-nocookie.com/embed/VIDEO_ID" title="Villanova vs. Temple highlights" loading="lazy" allow="encrypted-media; picture-in-picture" allowfullscreen></iframe></div>
  <p class="video-cap">Villanova vs. Temple Highlights · BIG EAST Conference · 10:00</p>

  <!-- Thumbnail grid for additional videos -->
  <div class="reels">
    <a class="reel" href="https://www.youtube.com/watch?v=VIDEO_ID"><div class="th"><img src="https://i.ytimg.com/vi/VIDEO_ID/mqdefault.jpg" alt="Duke vs Florida highlights" loading="lazy"><span class="play">▶ 11:52</span></div><span class="cap">Duke vs. Florida full game highlights</span><span class="src">ESPN · YouTube</span></a>
  </div>

  <!-- X post: quote the verified text (media.py x), say why it's interesting, then the embed. -->
  <div class="post">
    <div><span class="who">Jon Rothstein</span> <span class="handle">@JonRothstein · Dec 2</span></div>
    <blockquote class="twitter-tweet" data-dnt="true"><p lang="en" dir="ltr">EXACT TEXT FROM media.py</p>&mdash; Jon Rothstein (@JonRothstein) <a href="https://twitter.com/JonRothstein/status/2128149120611406248">December 2, 2026</a></blockquote>
    <p class="why">Why it matters or why it's funny. <a href="https://x.com/JonRothstein/status/2128149120611406248">Original post</a></p>
  </div>
</div>

<section class="band">
  <div class="wrap wide">
    <h2><span class="tag">Tonight · Wednesday, Dec. 2 · All times ET</span>What to watch</h2>
    <div class="tbl"><table>
      <thead><tr><th>#</th><th>Matchup</th><th>Tip</th><th>TV</th><th>Why watch</th></tr></thead>
      <tbody><tr><td class="rank">1</td><td>Minnesota (7-1) @ No. 8 Michigan State (6-1)</td><td class="num">6:30 PM</td><td>BTN</td><td>…</td></tr></tbody>
    </table></div>
    <h3>A viewing plan for a busy night</h3>
    <ul class="plan"><li><span class="t">6:30</span><span>Start with …</span></li></ul>
  </div>
</section>

<div class="wrap">
  <h2><span class="tag">Your turn</span>How did this edition land?</h2>
  <p>Feedback invitation.</p>
  <h3>Sources</h3>
  <div class="sources"><p>…</p></div>
</div>
```

Links open in an in-page panel (`site_template/peek.js`), and linked player and coach names get a quick-look card (`pipeline/profiles.py`), so the reader never leaves the page. Just write normal `<a href>` links. Add `class="no-peek"` only to a link that must open in a new tab.

Other classes: `.w` / `.l` color win/loss cells, `.note` is small muted text, `.lede` is a slightly larger opening paragraph, and `<hr>` separates college coverage from the pros.
