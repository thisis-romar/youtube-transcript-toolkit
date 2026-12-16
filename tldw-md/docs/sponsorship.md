# Funding TL;DW.md

Start with one clear offer. Support the maintainer who keeps video capture, caption timing, redaction and readable exports working. Keep the core CLI and synthetic examples available to everyone. Offer an editorial service separately to teams that need a finished guide from their own recordings.

## Who receives a sponsorship?

GitHub Sponsors is the platform. A sponsorship is a one-time or recurring contribution to a selected account. A repository points to a funding profile. Choosing a code host and choosing who receives support are separate decisions.

| Recipient | Good fit | How to configure the repository |
| --- | --- | --- |
| Individual maintainer | Support the person maintaining the workflow across projects | `github: thisis-romar` |
| Organization | Support an EMBLEM-NLP program with an organization-managed profile and payout arrangements | `github: EMBLEM-NLP` |
| Both | Let a supporter choose which profile to fund | `github: [EMBLEM-NLP, thisis-romar]` |

The two accounts have separate profiles, approval and payout arrangements. Listing both creates choices. It does not divide a payment between them. See the [personal setup](https://docs.github.com/en/sponsors/receiving-sponsorships-through-github-sponsors/setting-up-github-sponsors-for-your-personal-account), [organization setup](https://docs.github.com/en/sponsors/receiving-sponsorships-through-github-sponsors/setting-up-github-sponsors-for-your-organization) and [funding file format](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/displaying-a-sponsor-button-in-your-repository).

GitHub distinguishes who pays from who receives. GitHub lists no fee for sponsorships **from** personal accounts and up to 6% for those **from** organizations. That distinction applies to the payer. [GitHub Sponsors overview](https://docs.github.com/en/sponsors/getting-started-with-github-sponsors/about-github-sponsors).

## Proposed launch

The local file names the individual maintainer as a draft. Use the organization option if the funding should belong to the EMBLEM-NLP program. Pick one primary recipient initially so supporters have one clear destination.

1. Choose the recipient and complete that account’s [Sponsors onboarding](https://github.com/sponsors). An organization owner handles an organization application. Confirm eligibility, payout details, tax information, two-factor authentication and approval with GitHub. Keep account documents outside the project.
2. Describe the open source work and decide which tiers to publish. GitHub supports [one-time and monthly tiers](https://docs.github.com/en/sponsors/receiving-sponsorships-through-github-sponsors/managing-your-sponsorship-tiers). Confirm prices before publishing them.
3. Verify the selected public profile displays a sponsorship checkout while signed out. A redirect to an ordinary profile is insufficient.
4. Publish the code under a license approved by its owner. Put [FUNDING.yml](../.github/FUNDING.yml) on the chosen repository’s default branch and enable **Settings → General → Features → Sponsorships**. Check the button resolves to the intended recipient. Keep video guides private by default.
5. A public `.github` repository can supply [owner-wide defaults](https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file). Use a project-level file for the first release. One owner’s default does not propagate to another owner.

## Draft profile copy

> I maintain TL;DW.md, a local tool that turns recorded walkthroughs into illustrated notes you can verify. Sponsorship pays for caption fixes, cross-platform testing and better review tools. The next milestone is a faster way to check every frame and caption before sharing a guide.

| Suggested tier | Proposed use |
| --- | --- |
| $10 once · Thank you | Support a fix that saved you time |
| $5 monthly · Reader | Maintain caption cleanup and timestamp links |
| $20 monthly · Builder | Fund new test recordings and compatibility checks |
| $100 monthly · Team | Help maintain the release and receive optional public recognition with consent |

These are suggested USD amounts. No tier has been created. Keep contracted work, private recording access and support commitments separate from these contributions.

## Alternatives

| Option | Best use | Main tradeoff |
| --- | --- | --- |
| [Ko-fi](https://ko-fi.com/) | Tips and memberships from viewers outside GitHub | A second profile and checkout to maintain |
| [Open Collective](https://opencollective.com/) | A shared budget with visible contributions and expenses | Requires more administration and a decision on financial hosting |
| [Polar](https://polar.sh/) | Selling a hosted conversion service or paid workflow add-ons | Requires product delivery, support and billing operations |
| [Patreon](https://www.patreon.com/) | A recurring series of original workshops or creator notes | Requires a sustainable publishing cadence |
| Direct client work | Quote a fixed fee for turning an authorized internal training recording into a reviewed guide | Revenue depends on review capacity and turnaround |

For a free local developer tool, start with GitHub Sponsors. For an audience of viewers, add Ko-fi only if there is demand. For a team that needs a deliverable, pilot one paid conversion using its own recording before building hosting infrastructure. GitHub lists the supported external keys in its [funding documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/displaying-a-sponsor-button-in-your-repository).
