# Mozilla: labeling sheet

Policy id `mozilla-firefox` in eval/labels.yaml, privacy, 35,829 chars, sha256 c75915689db1. Rubric v4.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `mozilla-firefox`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | ok | 0 | 0 | 0 |
| nemotron-3-ultra-550b-a55b | caution | 3 | 1 | 0 |

## Raised by at least one model

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> To support this, we may share limited, non-identifying information — such as device type, IP-derived location information, and category of content viewed — to help determine which ads to display.

  found by: nemotron-3-ultra-550b-a55b

## Not raised by any model: check manually

- [ ] present in text: RF01 [high] Sells or shares data for value with third parties. Search: `sell`, `sale of personal`, `valuable consideration`, `share for`, `monetize`
- [ ] present in text: RF03 [high] Cross-site/cross-device tracking or data broker enrichment. Search: `across devices`, `pixel`, `SDK`, `data broker`, `third-party sources`
- [ ] present in text: RF04 [high] Indefinite retention or keeps data after account deletion. Search: `retain`, `retention`, `as long as necessary`, `after you delete`, `backup`
- [ ] present in text: RF05 [high] Forced arbitration or class action waiver. Search: `arbitration`, `class action`, `jury`, `waive`
- [ ] present in text: RF06 [high] Perpetual, irrevocable, worldwide license to user content. Search: `license`, `perpetual`, `irrevocable`, `sublicens`, `royalty-free`
- [ ] present in text: RF07a [low] Sensitive data only for authentication, security or fraud prevention, with explicit consent. Search: `biometric`, `verification`, `fraud`, `explicit consent`, `authenticat`
- [ ] present in text: RF07b [high] Sensitive data for other purposes, without explicit consent, or with no stated purpose. Search: `biometric`, `precise location`, `health`, `government ID`, `children`
- [ ] present in text: RF08 [medium] Trains AI on user data without opt-out. Search: `train`, `machine learning`, `artificial intelligence`, `model`, `opt out`
- [ ] present in text: RF09 [medium] Changes terms without notice; continued use means acceptance. Search: `changes to this`, `continued use`, `update this policy`, `notify you`, `revised`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF11 [medium] International transfer without stated safeguards. Search: `transfer`, `outside`, `Standard Contractual Clauses`, `adequacy`, `Data Privacy Framework`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
- [ ] present in text: RF14 [medium] Disclaims liability for data breaches. Search: `unauthorized access`, `breach`, `not responsible`, `security`, `hack`
- [ ] present in text: RF15 [low] Vague disclosure to authorities without user notice. Search: `law enforcement`, `government`, `legal process`, `subpoena`, `authorities`
