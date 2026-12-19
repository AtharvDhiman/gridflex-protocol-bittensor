# A first commercial trial for GridFlex

**Start with one facilities manager who can export demand readings and already has battery storage.** A useful first site has a repeatable time-of-use tariff, one calendar-month demand charge and a fixed interval meter. The buyer is the person responsible for electricity costs. An energy services firm or building integrator can introduce multiple sites and help reconcile bills.

GridFlex would deliver a daily battery recommendation, a record of feasibility checks and a monthly comparison with the site's existing schedule. The first trial stays read-only and free. Sites requiring control integration, complex tariffs, or joint solar and EV accounting wait until their actual constraints are modeled.

## What the evidence says

The [three-month replay](../docs/SITE_ECONOMICS.md) used 131,040 real historical household readings with hypothetical battery and tariff settings. The selector saved €7.31 versus idle after wear and peak charges, then lost €7.69 after the proposed monthly fees. The strongest fixed strategy was €0.63 cheaper before fees. These results rule out a savings pitch for this example. A buyer may value continuity if a solver fails, but the avoided cost needs to be measured. No commercial customer, willingness to pay, live installation or partner agreement has been verified.

## Recruitment and conversion targets

These are proposed targets, with no completed conversions assumed.

| Stage | Target and channel | Evidence required to advance |
| --- | --- | --- |
| First two weeks | Five facilities interviews and two building integrator conversations through the [open invitation](https://github.com/AtharvDhiman/gridflex-protocol-bittensor/issues/2) and opt-in referrals | A decision owner, eligible tariff, export access, cost of the current process and one written trial authorization |
| Next two billing cycles | One site runs the [local comparison](../docs/SITE_ECONOMICS.md) in parallel with its current process | Full coverage, independent bill reconciliation, recorded operator effort and pre-agreed service limits |
| Review | Buyer and integrator assess both cycles including missed plans and downtime | Recorded price feedback, an agreed reason to proceed or stop and a decision on one further site |
| Expansion | Test a second facility with a distinct demand profile | Repeated positive net value and independently operated solvers under the same reporting standard |

Estimate reachable sites from a partner's documented eligible buildings, consent rate and pilot conversion rate. Until interviews supply those counts, the [20-site model](../docs/ECONOMIC_MODEL.md) is a cost scenario only. With 30 plans per site, a €5 monthly fee would need 15 paying sites to cover the illustrative costs. The alternative €0.20 per recommendation would need 12. Track acquisition cost and expected support time for each channel. Stop expansion if the measured contribution cannot cover acquisition and ongoing operations without token emissions.

## Buyer interview and decision record

Keep a private record under the operator's control. Use a pseudonymous site code and retain only information approved for the trial. Leave unknown answers blank.

| Ask the operator | Record |
| --- | --- |
| Which demand interval drives the invoice? What operating limits cannot be crossed? | Billing method, battery specifications, service limits and tariff effective dates |
| How did you schedule storage during the last peak? What happened when a recommendation was late? | Incumbent schedule, actual bill, response time, failures and staff effort |
| Who can approve a trial, data use and retention? | Authorized scope, approved aggregates, deletion date and review owner |
| Which alternative would you buy, if either? What would justify that spend? | Monthly, per-plan or neither, proposed price, budget owner and reason |
| Would you approve a second billing cycle at that price? | Written decision, blockers, next review and permission to share results |

Before running, agree on the comparison windows and the same tariff, battery and service constraints for every plan. Use [local capture](../docs/METER_PILOT.md) and match the operator's own invoice components before evaluating alternatives. Compare the portfolio with the incumbent, idle storage and each standalone solver. Keep an unseen billing period for confirmation. Count lost service, manual intervention, peak charges, wear and the proposed fee. Do not bill a pilot participant.

Advance only if both months have complete data, no service or equipment limit breaches, no increase in the charged peak, and positive value after fees versus both the incumbent and the best fixed alternative. Require buyer confirmation of that value and a positive provider contribution at the chosen price. Publish only approved aggregates. Keep mainnet evaluation separate until independent miners and validators demonstrate sustained service and the economics hold without token income.
