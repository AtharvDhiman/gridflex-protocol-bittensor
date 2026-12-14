# GridFlex Dispatch Audit

GridFlex evaluates competing energy schedules against battery physics, EV deadlines and grid limits. Its Gno.land realm gives operators a public way to commit to a specific evaluation. Reviewers compare the published digest with the original evidence file.

## Walkthrough script

1. Open GridFlex and run a campus simulation. Show the selected schedule and verified constraints.
2. Open the Validator Center and label the Bittensor localnet evidence. Show a rejected schedule in Attack Lab.
3. Hash the evaluated localnet JSON with the digest tool. Open the Onyx realm once enabled and compare its source, NetUID, block and digest with the file.
4. Explain how the Gno realm records the commitment and how Bittensor validators determine quality and propose weights.

## Screening checklist

- [x] Gno source, tests and local VM rendering.
- [x] Deploy estimator, code-only package and deployment runbook.
- [x] Public Render demo and walkthrough script for the Gno integration.
- [ ] Owner-controlled, faucet-funded Onyx address and signing wallet.
- [ ] Onyx add-package hash, GPAS enablement and verified realm read.
- [ ] Owner-approved public source and short final video showing the realm.
- [ ] Latest build submitted through the owner's DoraHacks account.
- [ ] Organizer transfer and unlocked mainnet balance verified.
- [ ] Mainnet deployment, package enablement and updated DoraHacks build.

See [Gno deployment and evidence](../docs/GNO_DEPLOYMENT.md).
