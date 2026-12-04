# TikTok: labeling sheet

Policy id `tiktok` in eval/labels.yaml, privacy, 52,571 chars, sha256 c646cefff5cd. Rubric v4.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `tiktok`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | review | 16 | 8 | 1 |
| nemotron-3-ultra-550b-a55b | review | 16 | 8 | 2 |

## Raised by at least one model

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> We share information with advertisers, advertising partners, publishers, and third-party measurement companies to show how many and which users of the Platform have viewed or clicked on an advertisement;

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF03 [high] Cross-site/cross-device tracking or data broker enrichment

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Where you log-in from multiple devices, we use your information such as your device IDs and user ID to identify your activity across devices. We may also associate you with information collected from devices other than those you use to log-in to the Platform.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF04 [high] Indefinite retention or keeps data after account deletion

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> We retain information for as long as necessary to provide the Platform and for the other purposes set out in this Privacy Policy. We also retain information when necessary to comply with contractual and legal obligations, when we have a legitimate business interest to do so

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF07b [high] Sensitive data for other purposes, without explicit consent, or with no stated purpose

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> we collect information about the purchase or payment transaction, such as payment card information, billing, delivery, and contact information, and items you purchased.

  found by: nemotron-3.5-super-vl-120b-a12b

> With your permission, we may also collect precise location data (such as GPS).

  found by: nemotron-3.5-super-vl-120b-a12b

> We may collect information about the videos, images and audio that are a part of your User Content, such as identifying the objects and scenery that appear, the existence and location within an image of face and body features and attributes, the nature of the audio, and the text of the words spoken in your User Content.

  found by: nemotron-3.5-super-vl-120b-a12b

> Image and Audio Information. We may collect information about the videos, images and audio that are a part of your User Content, such as identifying the objects and scenery that appear, the existence and location within an image of face and body features and attributes

  found by: nemotron-3-ultra-550b-a55b

### RF08 [medium] Trains AI on user data without opt-out

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> To train and improve our technology, such as our machine learning models and algorithms.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF09 [medium] Changes terms without notice; continued use means acceptance

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Your continued access to or use of the Platform after the date of the updated policy constitutes your acceptance of the updated policy.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF11 [medium] International transfer without stated safeguards

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Your information may be stored on servers located outside the country where you live, such as in Singapore, Malaysia, Ireland and the United States.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

### RF14 [medium] Disclaims liability for data breaches

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b (2/2)

> Although we will use reasonable measures to protect your personal data, for example, by encryption, we cannot guarantee the security of your information transmitted via the Platform; any transmission is at your own risk.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b

## Not raised by any model: check manually

- [ ] present in text: RF01 [high] Sells or shares data for value with third parties. Search: `sell`, `sale of personal`, `valuable consideration`, `share for`, `monetize`
- [ ] present in text: RF05 [high] Forced arbitration or class action waiver. Search: `arbitration`, `class action`, `jury`, `waive`
- [ ] present in text: RF06 [high] Perpetual, irrevocable, worldwide license to user content. Search: `license`, `perpetual`, `irrevocable`, `sublicens`, `royalty-free`
- [ ] present in text: RF07a [low] Sensitive data only for authentication, security or fraud prevention, with explicit consent. Search: `biometric`, `verification`, `fraud`, `explicit consent`, `authenticat`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
- [ ] present in text: RF15 [low] Vague disclosure to authorities without user notice. Search: `law enforcement`, `government`, `legal process`, `subpoena`, `authorities`
