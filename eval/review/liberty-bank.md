# Liberty Bank: labeling sheet

Policy id `liberty-bank` in eval/labels.yaml, privacy, 61,942 chars, sha256 8a4f63f8c263. Rubric v4.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `liberty-bank`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | caution | 4 | 2 | 0 |
| nemotron-3-ultra-550b-a55b | review | 11 | 5 | 0 |

## Raised by at least one model

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> Professional organizations providing services to the Bank, such as external financial and legal advisors, solicitors, technical support providers, real estate appraisers, auditing firms, research and advertising companies, etc., for the purpose of delivering consulting, research, marketing, and other related services;

  found by: nemotron-3-ultra-550b-a55b

### RF06 [high] Perpetual, irrevocable, worldwide license to user content

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> Any data related to you (including print, audio, and/or visual) published on the Bank’s website, digital banking platforms, mobile applications, or other electronic means shall be considered the Bank’s property. The Bank will hold the copyright over such data immediately upon publication, unless it is classified as your Personal Data.

  found by: nemotron-3-ultra-550b-a55b

### RF07b [high] Sensitive data for other purposes, without explicit consent, or with no stated purpose

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Special categories of Personal Data – for instance, it may include information regarding your criminal record, health, biometric Data, such as facial image, etc. We will seek your explicit consent to collect such Personal Data unless the law permits us to process this type of Data without your consent.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF11 [medium] International transfer without stated safeguards

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> your Personal Data may be transferred and stored outside of Georgia, including in the organizations operating in a country with no adequate safeguards for Personal Data protection as defined by the relevant normative act of the head of the personal data protection service of Georgia/its successor.

  found by: nemotron-3.5-super-vl-120b-a12b

> In such a case, the Bank ensures the agreement on the Personal Data transfer is at place, which defines the obligations of the Data receiving party to ensure the protection your Personal Data in accordance with the requirements stipulated by the Legislation.

  found by: nemotron-3-ultra-550b-a55b

### RF14 [medium] Disclaims liability for data breaches

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b (1/2)

> The protection of the confidentiality of Personal Data is the responsibility of the third-party recipient. Therefore, the Bank is not liable for any breach of confidentiality by the receiving party, unless otherwise required by law.

  found by: nemotron-3-ultra-550b-a55b

## Not raised by any model: check manually

- [ ] present in text: RF01 [high] Sells or shares data for value with third parties. Search: `sell`, `sale of personal`, `valuable consideration`, `share for`, `monetize`
- [ ] present in text: RF03 [high] Cross-site/cross-device tracking or data broker enrichment. Search: `across devices`, `pixel`, `SDK`, `data broker`, `third-party sources`
- [ ] present in text: RF04 [high] Indefinite retention or keeps data after account deletion. Search: `retain`, `retention`, `as long as necessary`, `after you delete`, `backup`
- [ ] present in text: RF05 [high] Forced arbitration or class action waiver. Search: `arbitration`, `class action`, `jury`, `waive`
- [ ] present in text: RF07a [low] Sensitive data only for authentication, security or fraud prevention, with explicit consent. Search: `biometric`, `verification`, `fraud`, `explicit consent`, `authenticat`
- [ ] present in text: RF08 [medium] Trains AI on user data without opt-out. Search: `train`, `machine learning`, `artificial intelligence`, `model`, `opt out`
- [ ] present in text: RF09 [medium] Changes terms without notice; continued use means acceptance. Search: `changes to this`, `continued use`, `update this policy`, `notify you`, `revised`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
- [ ] present in text: RF15 [low] Vague disclosure to authorities without user notice. Search: `law enforcement`, `government`, `legal process`, `subpoena`, `authorities`
