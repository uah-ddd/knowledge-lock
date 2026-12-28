# GOAL
A product card for a small outdoor shop. At a glance: what it is, what it costs now, whether it can be had. Calm, well-made, a little rugged. The card is the only thing styled here.

# FACTS
The markup is fixed, one card is:
`<article class="card"><img class="card-image" alt=""><h3 class="card-name">Trail lamp</h3><p class="card-price"><s>€ 48.00</s> <b>€ 36.00</b></p><p class="card-stock">3 left</p><button class="card-buy">Add to cart</button></article>`
Widths from 220 to 360 px. Images are 4:3 on a very light ground (#f7f7f5). The page behind is #e9e6df.
Names can be long, also one word of 45 letters. Sold out: `card-stock` says "Sold out" and the button has `disabled`.
Plain CSS in current browsers. No fonts are loaded.

# DONE WHEN
Nothing overflows or is cut at 220 px; keyboard focus is visible; text contrast is at least 4.5:1.

# ANSWER
What was decided and why, briefly.
