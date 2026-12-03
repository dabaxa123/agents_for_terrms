# TikTok: labeling sheet

Policy id `tiktok` in eval/labels.yaml, privacy, 52,571 chars, sha256 c646cefff5cd. Rubric v3.

Tick `[x] confirmed` only if the quote really meets the rubric definition, then copy the confirmed ids into `expected_flags` for `tiktok`. Use `[]` if nothing applies.

| Model | Verdict | Score | Flags | Dropped quotes |
|---|---|---|---|---|
| nemotron-3.5-super-vl-120b-a12b | review | 16.5 | 9 | 1 |
| nemotron-3-ultra-550b-a55b | review | 15 | 7 | 2 |
| step-5-preview | review | 19 | 9 | 0 |

## Raised by at least one model

### RF02 [high] Shares data with advertisers or partners for targeted ads

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, step-5-preview (2/3)

> We share information with advertisers, advertising partners, publishers, and third-party measurement companies to show how many and which users of the Platform have viewed or clicked on an advertisement; to help advertisers understand their audience and customer feedback about their products and services; and to help publishers understand the types of ads served, so that they can measure the effectiveness and value of our advertising network services; and, to enable certain advertisers and advertising partners to bid on ad opportunities where permitted under applicable law.

  found by: nemotron-3-ultra-550b-a55b, step-5-preview

### RF03 [high] Cross-site/cross-device tracking or data broker enrichment

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> Where you log-in from multiple devices, we use your information such as your device IDs and user ID to identify your activity across devices. We may also associate you with information collected from devices other than those you use to log-in to the Platform.

  found by: nemotron-3.5-super-vl-120b-a12b, step-5-preview

> Advertisers, publishers, and measurement and other partners share information with us about you and the actions you have taken outside of the Platform, such as your activities on other websites and apps or in stores, including the products or services you purchased, online or in person. These partners also share information with us, such as mobile identifiers for advertising, device information, hashed email addresses and phone numbers, cookie identifiers, information regarding your interaction with ads and conversion events, and inferences related to preferences and characteristics, which we use to help match you and your actions outside of the Platform with your TikTok account and to personalise the ads you see on and off the Platform.

  found by: nemotron-3-ultra-550b-a55b, step-5-preview

### RF04 [high] Indefinite retention or keeps data after account deletion

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> We retain information for as long as necessary to provide the Platform and for the other purposes set out in this Privacy Policy. We also retain information when necessary to comply with contractual and legal obligations, when we have a legitimate business interest to do so (such as improving and developing the Platform, and enhancing its safety, security and stability), and for the exercise or defence of legal claims.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF05 [high] Forced arbitration or class action waiver

- [ ] confirmed
- raised by: nemotron-3.5-super-vl-120b-a12b, step-5-preview (2/3)

> If the dispute is not settled by mediation within 30 days of the commencement of the mediation, or such further period as the parties shall agree in writing, the dispute shall be referred to and finally resolved by arbitration under the Arbitration Rules of the DIFC-LCIA Arbitration Centre, which Rules are deemed to be incorporated by reference to this clause.

  found by: nemotron-3.5-super-vl-120b-a12b, step-5-preview

### RF07 [high] The company itself collects sensitive data

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> With your permission, we may also collect precise location data (such as GPS).

  found by: nemotron-3.5-super-vl-120b-a12b, step-5-preview

> We may collect information about the videos, images and audio that are a part of your User Content, such as identifying the objects and scenery that appear, the existence and location within an image of face and body features and attributes, the nature of the audio, and the text of the words spoken in your User Content.

  found by: nemotron-3-ultra-550b-a55b

> we collect information about the purchase or payment transaction, such as payment card information, billing, delivery, and contact information, and items you purchased.

  found by: step-5-preview

### RF08 [medium] Trains AI on user data without opt-out

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> To train and improve our technology, such as our machine learning models and algorithms.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF09 [medium] Changes terms without notice; continued use means acceptance

- [ ] confirmed
- raised by: nemotron-3.5-super-vl-120b-a12b, step-5-preview (2/3)

> Your continued access to or use of the Platform after the date of the updated policy constitutes your acceptance of the updated policy.

  found by: nemotron-3.5-super-vl-120b-a12b, step-5-preview

### RF11 [medium] International transfer without stated safeguards

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> Your information may be stored on servers located outside the country where you live, such as in Singapore, Malaysia, Ireland and the United States.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF14 [medium] Disclaims liability for data breaches

- [ ] confirmed
- raised by: nemotron-3-ultra-550b-a55b, nemotron-3.5-super-vl-120b-a12b, step-5-preview (3/3)

> Unfortunately, the transmission of information via the internet is not completely secure. Although we will use reasonable measures to protect your personal data, for example, by encryption, we cannot guarantee the security of your information transmitted via the Platform; any transmission is at your own risk.

  found by: nemotron-3.5-super-vl-120b-a12b, nemotron-3-ultra-550b-a55b, step-5-preview

### RF15 [low] Vague disclosure to authorities without user notice

- [ ] confirmed
- raised by: nemotron-3.5-super-vl-120b-a12b (1/3)

> We will share your information with law enforcement agencies, public authorities or other organisations if legally required to do so, or if such use is reasonably necessary to:

  found by: nemotron-3.5-super-vl-120b-a12b

## Not raised by any model: check manually

- [ ] present in text: RF01 [high] Sells or shares data for value with third parties. Search: `sell`, `sale of personal`, `valuable consideration`, `share for`, `monetize`
- [ ] present in text: RF06 [high] Perpetual, irrevocable, worldwide license to user content. Search: `license`, `perpetual`, `irrevocable`, `sublicens`, `royalty-free`
- [ ] present in text: RF10 [medium] No clear deletion/objection process or no privacy contact. Search: `delete your`, `access your`, `object`, `privacy@`, `data protection officer`
- [ ] present in text: RF12 [medium] Termination without reason and loss of paid content or balance. Search: `terminate`, `suspend`, `sole discretion`, `refund`, `forfeit`
- [ ] present in text: RF13 [medium] Auto-renewal with hard cancellation. Search: `auto-renew`, `automatically renew`, `cancel`, `subscription`, `non-refundable`
