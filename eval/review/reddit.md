# Reddit: labeling sheet

Policy id `reddit` in eval/labels.yaml, privacy, 52,233 chars, sha256 f3f9ac176548. Rubric v3.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `reddit`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | review | 10 | 4 | 0 |
| nemotron-3-ultra-550b-a55b | review | 16 | 6 | 0 |
| step-5-preview | review | 13 | 5 | 0 |

## Raised by at least one model

### RF01 [high] Sells or shares data for value with third parties

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/3)

> third-party ad serving and measurement providers who help us and advertisers serve relevant ads and measure the performance of ads (by disclosing information such as cookie IDs, your IP address, and/or a hashed version of your email; these third parties may combine that information with other information they already have about you to provide services to Reddit)

  found by: nemotron-3-ultra-550b-a55b

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> third-party ad serving and measurement providers who help us and advertisers serve relevant ads and measure the performance of ads (by disclosing information such as cookie IDs, your IP address, and/or a hashed version of your email; these third parties may combine that information with other information they already have about you to provide services to Reddit)

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF03 [high] Cross-site/cross-device tracking or data broker enrichment

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> We also may receive information about you, including log and usage data and cookie information, from third-party sites that integrate our Services, including our embeds and advertising technology or app store APIs.

  found by: nemotron-3.5-super-vl-120b-a12b

> Similarly, if an advertiser incorporates Reddit’s ad technology, Reddit may receive limited information about your activity on the advertiser’s site or app, such as whether you bought something from the advertiser.

  found by: nemotron-3-ultra-550b-a55b

> we may receive demographic or interest information about you from third parties, including advertisers (such as the fact that an advertiser is interested in showing you an ad), and combine it with data you have provided to Reddit, using a common account identifier such as a hash of an email address or a mobile-device ID

  found by: step-5-preview

### RF04 [high] Indefinite retention or keeps data after account deletion

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, step-5-preview (2/3)

> We may also retain certain information about you for legitimate business purposes and/or if we believe doing so is in accordance with, or as required by, any applicable law.

  found by: nemotron-3-ultra-550b-a55b, step-5-preview

### RF07 [high] The company itself collects sensitive data

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> If you sign up to participate in a Reddit Program (for example, our Contributor Program), we collect, directly or indirectly through our providers, some additional information from you (such as your name, date of birth, address, email, tax, government ID, and payment information).

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF09 [medium] Changes terms without notice; continued use means acceptance

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> By continuing to use our Services after Privacy Policy changes go into effect, you agree to be bound by the revised policy.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

## Not raised by any model: check manually

- [ ] present in text: RF05 [high] Forced arbitration or class action waiver. Search: `arbitration`, `class action`, `jury`, `waive`
- [ ] present in text: RF06 [high] Perpetual, irrevocable, worldwide license to user content. Search: `license`, `perpetual`, `irrevocable`, `sublicens`, `royalty-free`
- [ ] present in text: RF08 [medium] Trains AI on user data without opt-out. Search: `train`, `machine learning`, `artificial intelligence`, `model`, `opt out`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF11 [medium] International transfer without stated safeguards. Search: `transfer`, `outside`, `Standard Contractual Clauses`, `adequacy`, `Data Privacy Framework`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
- [ ] present in text: RF14 [medium] Disclaims liability for data breaches. Search: `unauthorized access`, `breach`, `not responsible`, `security`, `hack`
- [ ] present in text: RF15 [low] Vague disclosure to authorities without user notice. Search: `law enforcement`, `government`, `legal process`, `subpoena`, `authorities`
