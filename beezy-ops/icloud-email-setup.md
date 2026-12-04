# beezy.fyi email on iCloud+ — setup plan, Nov 2, 2026
Decision: Luc already pays for iCloud+ (confirmed Nov 2, 2026), so Custom Email Domain is $0 extra. This replaces the Google Workspace / Zoho choice. Workspace is NOT being set up.
Status Nov 3, 2026 ~00:10 CT: Luc completed the iPhone flow himself. Apple's setup signed into Vercel and preloaded ALL required DNS records automatically. Verified live on public DNS by Iggy: MX mx01/mx02 priority 10 TTL 3600, TXT apple-domain=GxzxwARgUmUtqYQQ, SPF v=spf1 include:icloud.com ~all, DKIM CNAME sig1._domainkey -> sig1.dkim.beezy.fyi.at.icloudmailadmin.com, and the GSC verification TXT untouched. DMARC (the one record Apple never adds) was added in Vercel DNS Nov 3, 2026 and verified live on public DNS: TXT _dmarc "v=DMARC1; p=none; rua=mailto:luc@beezy.fyi" TTL 3600, with every other record confirmed unchanged. DNS setup is now complete. Nov 3, 2026 ~00:15 CT: Luc reported "Emails done," closing the phone side (Apple verification, addresses, default). Setup is complete per Luc. Addresses Luc created Nov 3, 2026 (confirmed by him): luc@, support@, hello@. partnerships@ was the only planned address not created; it can be added any time (3 of the 10 per-person addresses used).

## Current DNS state (verified Nov 2, 2026 via public DNS)
- Nameservers: ns1/ns2.vercel-dns.com (DNS edits happen in Vercel, Luc's "Continue with Google" login).
- MX: none. Root TXT: only the Google Search Console verification. DMARC: none. sig1._domainkey: does not exist.
- Clean slate, nothing to delete, no existing mail to break. Existing Clerk records (clk/clk2._domainkey, clkmail) are on subdomains and do not conflict.

## Step 1 — Luc on iPhone (about 2 minutes, only he can do this)
Step 0 first (confirmed from Luc's screenshot Nov 3, 2026): turning on iCloud Mail requires creating a primary @icloud.com address before any custom domain work. Apple states this prerequisite directly. On the "Choose Your Email Address" screen, pick lmaynor21@icloud.com (first suggestion, matches his Gmail handle; NOT the lmaymor21 typo suggestion). The primary address is effectively permanent, so choose deliberately.
Then: Settings → [his name] → iCloud → Mail → make sure "Use on this iPhone" is on → Custom Email Domain → "Use a Domain You Own" → beezy.fyi → Only You → create the address luc@beezy.fyi.
Apple then shows a personal verification TXT value (apple-domain=...). Send that value to Iggy. It is a public DNS value like the GSC token, not a password or credential.
Prereqs Apple requires: iCloud+ (have it), two-factor authentication on his Apple Account, and a primary iCloud Mail address created.

## Step 2 — Iggy in Vercel DNS (TTL 3600 on all)
| Type | Name | Value |
| --- | --- | --- |
| TXT | @ (root) | apple-domain=<token from Step 1> |
| MX | @ (root), priority 10 | mx01.mail.icloud.com |
| MX | @ (root), priority 10 | mx02.mail.icloud.com |
| TXT | @ (root) | v=spf1 include:icloud.com ~all |
| CNAME | sig1._domainkey | sig1.dkim.beezy.fyi.at.icloudmailadmin.com |
| TXT | _dmarc | v=DMARC1; p=none; rua=mailto:luc@beezy.fyi |

Notes: the GSC verification TXT at root stays, multiple TXT records at root are fine. Only one SPF record may exist, and none does today. Apple does not supply a DMARC record, the one above is added on our side, starting in monitor-only (p=none).

## Step 3 — Verify and test
- Iggy confirms all records resolve on public DNS, then Luc taps Verify/Finish in the iCloud setup flow.
- Test: send from luc@beezy.fyi to his Gmail, reply back, confirm DKIM/SPF pass in the received headers.

## Address strategy (limit corrected Nov 3, 2026: 10 addresses per person per domain, not 3)
CORRECTION: Apple's current support pages allow up to ten personalized email addresses per custom domain, after Apple raised the limit from three. The 3-slot scarcity in the first draft of this plan is outdated. The send-from principle still applies as hygiene (do not create addresses with no job), but hello@ vs partnerships@ is no longer an either/or choice.
Principle: create an address when it has a real send or receive job. Everything else rides the catch-all (Allow All Incoming Messages, turned on by the domain owner), and replies to those go out from luc@ or support@.

Active (send + receive):
1. luc@beezy.fyi — founder identity. Partner outreach and replies (Gambly, ParlayAPI/Jacob, Unabated), anything where a named person matters. This is the address the Overbrand signature goes on.
2. support@beezy.fyi — confirmed by Luc Nov 2, 2026. The public user-facing address: site, Discord, product help, billing questions (Stripe receipts themselves still come from Stripe).
3. hello@beezy.fyi — the general public contact printed everywhere (site footer, X bio, directory listings from the P2 CLAIM work).
4. partnerships@beezy.fyi — can now also be active for inbound partner programs and listing applications that require a partnerships contact; day-to-day partner negotiation still runs from luc@ because a named founder is stronger than a department address.

Receive-only via catch-all (no slot spent): partnerships@ (inbound partner inquiries, answered from luc@), press@, privacy@ (privacy policy contact), legal@, admin@, postmaster@, abuse@, dmarc@ (DMARC reports rua points at luc@ until volume justifies its own handling).

Never on iCloud: transactional/product mail. No no-reply@, no alerts@. Clerk already sends beezy's auth mail from its own subdomain setup, Stripe sends receipts, and iCloud has no API and personal sending limits. If beezy later needs product email, that is a separate sender (Resend/Postmark/SES) on a subdomain, decided then.

Guardrails: luc@ and support@ do not get used as throwaway service signups (burn/reputation risk). Service and API signups use Luc's Gmail, or a future agent inbox. If the 3-slot limit ever binds, the escape hatch is migrating the domain's mail to Google Workspace, addresses unchanged.

## Family domain idea (raised by Luc Nov 3, 2026, PARKED by Luc Nov 3, 2026)
Status: parked. Do not act, check availability again, or follow up unless Luc resurfaces it.
- Luc asked whether to make the primary iCloud address family-themed ("Maynor.fam") so Henry's mail routes there. Answer: no. The primary @icloud.com address belongs to Luc's Apple Account alone, Kat cannot see that inbox, and it is effectively permanent, so keep lmaynor21@icloud.com (matches his Gmail handle).
- If the family wants Henry routing, the right tool is a SECOND custom domain in iCloud+ (up to 5 allowed) shared with Kat through Family Sharing, with luc@, kat@ and henry@ addresses and Allow All on. Caveat: iCloud has no true shared mailbox, henry@ mail lands in whichever parent's mailbox owns that address.
- Naming check Nov 3, 2026: ".fam" is not a real TLD. ".family" is. maynor.family and maynorfam.com both look unregistered (RDAP/DNS NXDOMAIN, indicative only); maynorfamily.com is taken.

## Known tradeoffs accepted with this choice
- Mail lives in Apple Mail / iCloud.com, not Gmail. Iggy's Gmail access does not cover this mailbox, so Luc reads and sends beezy mail himself.
- Macro cannot connect iCloud mail (Google accounts only). Overbrand signatures do install in Apple Mail.
- If beezy later outgrows this (team inboxes, admin console), migrating to Google Workspace means replacing the MX/SPF/DKIM set, the addresses stay the same.
