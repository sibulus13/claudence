---
name: compare
description: Compare a set of things the owner is choosing between (products, tools, places, options) and deliver one page - a radar chart, a recommendation, a "for this choice" list per item, and any section the subject needs (for example colour against an existing wardrobe). Proposes the list and the dimensions first, then researches, then builds. Use for "/compare A vs B", "compare X with Y", "which of these should I keep/buy/pick", "head-to-head".
version: 1.0.0
---

# /compare <things>

```mermaid
flowchart TD
  A["1 List the things<br/>and propose dimensions<br/>and extra sections"] --> B{"Owner confirms"}
  B --> C["2 Research each thing<br/>on each dimension"]
  C --> D["3 Build the page<br/>chart, recommendation,<br/>for-lists, extra sections"]
  D --> E["4 One screenshot,<br/>publish"]
  E --> F{"Owner review"}
  F --> G["5 Propose: add to cart,<br/>and related picks"]
```

Proven once, 2026-12-15, on two riding shoes. Unproven: three or more things, things that are not physical products.

## Steps

1. **List and propose (owner gate).** In one message:
   - the things, each with its exact variant (model, colour, size or tier), whether the owner already has it, and the
     price paid or quoted. Ask only for what the request did not give;
   - 6 to 9 dimensions that separate these things, each with one line on why it matters here. Include any the owner
     named;
   - extra sections the subject calls for: what the thing must fit with (a wardrobe, a bike, a stack, a budget, a room).
   Wait for the owner to confirm or change the list before researching.
2. **Research.** Per thing, in parallel: an independent test or expert review, user reviews with their count, the spec
   sheet, the price. Tag every claim with its basis (test, user reviews, spec, owner's own finding, photo). For
   anything seen or worn, download a photo of the exact variant with `scripts/og_image.py` and look at it before any
   claim about colour or material.
3. **Build the page.** Start from the last comparison page (first one:
   `D:/repo/Life/Knowledge/Motorcycle/riding-shoe-tradeoffs.html`): replace the items array, the dimensions array, the
   title and the extra sections. Follow the `dataviz` skill and the artifacts `guide` tool. The page holds:
   - the title, with the recommended thing underlined and tagged; it follows the sliders;
   - a radar chart, one polygon per thing, 1 to 5 per dimension; hovering or tapping a dimension shows each thing's
     underlying data;
   - the weighted score per thing and one weight slider per dimension;
   - one list per thing with only the dimensions in its favour, written as its fact against the others'
     ("Value: $209 before tax vs $243 before tax"), heaviest weight first; level dimensions in one line below;
   - the extra sections from step 1, shown, not described (colour blocks side by side for a colour match).
4. **Check and publish.** One headless-Chrome screenshot of the local file, one pass of fixes, publish as an artifact,
   give the link.
5. **Owner review (owner gate).** Apply corrections to the page; add any rule they imply to the table below.
6. **Personal shopper (products only; propose, then act on a yes).** With the recommendation, propose:
   - putting the chosen item in the shop's cart, in the exact variant and size, through the browser, so the owner only
     reviews and pays at checkout. Never pay, never enter payment or sign-in details, and leave any item already in the
     cart alone;
   - one to three other items the owner would likely want, picked from the owner's profile pages (the context index,
     personal area: sizes, style profile, wishlist) and the trip or purpose at hand, each with its reason, price and
     size, and what it replaces or pairs with in what they own.
   The cart step follows the assisted checkout playbook (`D:/repo/Life/docs/playbooks/assisted-checkout/README.md`).
   After the order, update the owner's size and style pages with what was bought and learned.

## Rules

| Rule | Reason |
|---|---|
| Before using a review's claim, check it is about the same variant | A complaint from a sibling model was wrong for the owner's pair |
| The owner's hands-on finding beats any review | The owner has the thing; the reviewer may not have had that variant |
| Use the price paid, not the list price | List prices put value on the wrong side |
| Look at a photo of the exact variant before a claim about colour or material | A spec sheet said smooth leather; the photo showed nubuck |
| Lists state fact against fact, with no scores and no evidence table | The owner wants what is for each choice and why |
| Underlying data goes behind hover on the chart | Asked for in place of a table |
| Say that scores are a reading of the evidence and default weights a guess | The recommendation depends on both |
| A claim that sounds contradictory carries its mechanism in one line | "Waterproof membrane but needs proofing" was challenged |
| After adding a dimension, check the chart labels still fit | A ninth dimension clipped a label |
| When a page refuses the fetch (403, 410), take the rating and count from the search result and say the reviews were not read | Retrying the URL fails the same way |

## Limits

- The starting page takes two things. Three or more need the title, the for-lists and the colour assignment reworked.
- Weights do not persist across reloads.
- No blank template yet: extract one on the second run.
