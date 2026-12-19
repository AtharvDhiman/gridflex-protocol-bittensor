# GridFlex Dispatch Room

[Open the demo](https://atharvdhiman-gridflex-dispatch.static.hf.space/) · [Agent manifest](https://atharvdhiman-gridflex-dispatch.static.hf.space/agent-manifest.json) · [Challenge rules](https://cognizant-agenticweb.devpost.com/rules)

Compare seven electricity scheduling strategies across 180 archived synthetic days. The browser runs the full comparison without an account or key. Once the page and trial archive load, local planning works offline in that tab.

## Try it

1. Click **Send** on the suggested campus peak question. The objective changes from balanced to peak, and RollingReserve leads. Remove the top strategy to see the fallback.
2. Ask “Find the cheapest industrial outage plan without LinearDispatch.” The verifier withholds cost differences because the baseline fails on those days.
3. Disable every strategy. The room withholds its recommendation. Download the decision to inspect the evidence, then reset.

The site planner maps English phrases to filters. The peak analyst compares only available strategies that pass every selected trial. Balanced maximizes mean recorded validator reward. Other objectives minimize average daily cost, peak import or emissions. The verifier checks recorded validity and permitted unserved load. Differences use only matched days with valid business-as-usual results. This is a replay of [existing benchmarks](../../docs/HELDOUT_DISPATCH.md), with no live meters, equipment control or blockchain operations.

## Run and reproduce

No build step is required. From the repository root, run `python -m http.server 8080 --bind 127.0.0.1 --directory editions/agentic`, then open [localhost](http://127.0.0.1:8080/). Use localhost or HTTPS so the browser can verify the trial archive.

For tests, use Node.js 22+ and the web workspace's Playwright installation. On a fresh checkout, run `npm ci --prefix apps/web` and `npm --prefix apps/web exec -- playwright install chromium` first.

```sh
node editions/agentic/agent-cases.mjs --check
node editions/agentic/spec-runtime.mjs
node editions/agentic/spec-room.mjs
```

The first command checks the generated projection against the [source trials](../../benchmarks/heldout/cases.jsonl) and their recorded digest. Omit `--check` to regenerate only the projection. Both browser suites intercept all requests locally. They cover the three agents, read-only actions, data integrity, desktop and mobile controls, consent, error recovery and download privacy.

For hosting, serve the HTML, CSS, JavaScript, fonts, SVG and JSON files together over HTTPS. Allow cross-origin reads of the public manifest, network and links files. The [pinned MVP profile](https://github.com/cognizant-ai-labs/agentic-web/blob/e4a8727d5c6807233b8976f28494bbdac7bc1c6e/docs/worldwide_agentic_web_mvp_spec.md) describes interoperability. The [official checker](https://github.com/cognizant-ai-labs/agentic-web/tree/b33d11b22326668f030ab7496083980b0b6fc5db/conformance) passed locally in scripted mode. That mode substitutes model responses and does not verify a live provider. To repeat the scripted check against the hosted page from the checker repository, run

```sh
node conformance/check_site.mjs https://atharvdhiman-gridflex-dispatch.static.hf.space/ --scripted-only
```

## Devpost disclosures

- **Prior work.** GridFlex, its branding, solvers, validator scores and benchmark archive predate this edition. The browser agent network, local actions, comparison interface, site illustration, decision export and browser tests were developed for this extension. AI coding assistance was used for implementation and testing.
- **Inference.** Local intent matching uses explicit rules. A visitor may supply a temporary key to [OpenRouter Free](https://openrouter.ai/openrouter/free) for one question. Up to two direct requests share the question, public filters and compact synthetic results. Providers may log prompts. Use synthetic inputs only. The key clears after sending. An optional model comment is unverified and excluded from downloads. The local verifier determines the recommendation.
- **Scope.** The runtime uses a bounded GridFlex network profile and a read-only in-page MCP adapter. The demo has no public MCP server or active third-party peer. Scripted conformance does not establish hackathon eligibility or submission.
