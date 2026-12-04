# Duolingo: labeling sheet

Policy id `duolingo` in eval/labels.yaml, privacy, 30,535 chars, sha256 fe84ad4aff26. Rubric v4.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `duolingo`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | review | 10.5 | 5 | 0 |
| nemotron-3-ultra-550b-a55b | review | 13.5 | 6 | 0 |

## Raised by at least one model

### RF01 [high] Sells or shares data for value with third parties

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> If you redeem a promotion code to gain a Duolingo subscription, we may share data regarding your usage of Duolingo with the organization that provided the promotion code to you.

  found by: nemotron-3-ultra-550b-a55b

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Duolingo may process and share your personal information for the purpose of providing you with personalized advertising. To provide personalized advertising, we may work with a variety of marketing analytics service providers, website analysis firms, and third-party advertising networks, such as Unity, Meta, LiftOff, Pangle, Moloco, and Google.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF03 [high] Cross-site/cross-device tracking or data broker enrichment

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Please note that our cookies include Targeting Cookies from Google, Meta, Amazon, and other companies, which these companies may use to track your activities across multiple websites to deliver personalized advertising to you.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF04 [high] Indefinite retention or keeps data after account deletion

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> Duolingo will generally retain your personal information until your account is deleted. However, Duolingo may retain certain information longer if necessary to provide our Service, defend our legitimate interests or those of third parties, comply with legal requirements, resolve or defend ourselves in disputes, investigate misuse or disruption of the Service, or perform agreements. [...]

  found by: nemotron-3-ultra-550b-a55b

### RF07b [high] Sensitive data for other purposes, without explicit consent, or with no stated purpose

- [ ] confirmed
- raised by: nemotron-3.5-super-vl-120b-a12b (1/2)

> Duolingo collects personal information from children under the age of 13 for the sole purpose of performing internal operations of the Service.

  found by: nemotron-3.5-super-vl-120b-a12b

### RF08 [medium] Trains AI on user data without opt-out

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Duolingo may generate, record, and store audio recordings or transcripts of the text and audio you submit, and use these recordings or transcripts for product improvement and personalization purposes, including training and running Duolingo’s own artificial intelligence models.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF15 [low] Vague disclosure to authorities without user notice

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Duolingo may share personal information when we believe it is necessary to comply with law, to protect our interests or property, to prevent fraud or other illegal activity, to assist law enforcement, or to prevent imminent harm.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

## Not raised by any model: check manually

- [ ] present in text: RF05 [high] Forced arbitration or class action waiver. Search: `arbitration`, `class action`, `jury`, `waive`
- [ ] present in text: RF06 [high] Perpetual, irrevocable, worldwide license to user content. Search: `license`, `perpetual`, `irrevocable`, `sublicens`, `royalty-free`
- [ ] present in text: RF07a [low] Sensitive data only for authentication, security or fraud prevention, with explicit consent. Search: `biometric`, `verification`, `fraud`, `explicit consent`, `authenticat`
- [ ] present in text: RF09 [medium] Changes terms without notice; continued use means acceptance. Search: `changes to this`, `continued use`, `update this policy`, `notify you`, `revised`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF11 [medium] International transfer without stated safeguards. Search: `transfer`, `outside`, `Standard Contractual Clauses`, `adequacy`, `Data Privacy Framework`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
- [ ] present in text: RF14 [medium] Disclaims liability for data breaches. Search: `unauthorized access`, `breach`, `not responsible`, `security`, `hack`
