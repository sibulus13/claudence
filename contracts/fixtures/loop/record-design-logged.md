---
kind: "design"
reviewer: "reviewer x2, fresh contexts"
verdict: "fix-first"
content: "sha256:3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc"
recorded: "2027-02-01T10:00:00Z"
lenses: ["adversarial", "security"]
findings: [{"id": "F-1", "lens": "security", "likely": true, "impact": "severe", "widespread": false, "result": "blocks"}, {"id": "F-2", "lens": "adversarial", "likely": true, "impact": "low", "widespread": true, "result": "amendment"}]
dispatch: "logged"
item_status: "draft"
---
# Design review of `item-a`

LENSES: adversarial, security

REVIEWED: sha256:3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc3f2a91bc

## Findings

| ID | Lens | Finding | Likely | Impact | Widespread |
|---|---|---|---|---|---|
| F-1 | security | The export writes the token into its log | yes | severe | no |
| F-2 | adversarial | The empty state has no text | yes | low | yes |

VERDICT: fix-first
