# Deadlines, answers and alerts

**Date:** 2026-12-21
**For:** developers and the implementation team who change how a case is read, dated, answered and sent, or who
configure the tenant's model and the office's Docs template.
**Code:** `backend/app/connectors/{model,gemini,chat}.py`, `backend/app/services/{model_calls,extraction,calendar,
deadlines,alerts,drafts,answer_actions,draft_view}.py`, `backend/app/alert_worker.py`, `backend/app/api/{model_credential,
alerts,tasks,cases}.py`, `templates/juridico_oficios/`.

This is roadmap phase FC5. Once a case is open (see [Intake and cases](INTAKE_AND_CASES_2026-12-21.md)), the same run of
the ofícios flow goes on:

1. **Read.** The tenant's Gemini reads the ofício that was released for the case. Each field comes back with the
   excerpt that supports it, and an excerpt counts only when it is found in the original.
2. **Date.** The three deadlines are computed from the term as written and the office's calendar. A person confirms
   each one, or says why it does not apply. A later ofício revises them, and the earlier values are kept.
3. **Alert.** Before each confirmed deadline, the holders are alerted in Google Chat, or by e-mail when Chat cannot
   reach them. An alert nobody acknowledges escalates once to the substitutes.
4. **Draft.** The office's Docs template is copied into the case folder and filled. A field that has no source gets a
   marker, which the lawyer must replace.
5. **Approve and send.** Someone who did not write the draft approves one exact version. Only that version is sent,
   and only while the approver still has access.
6. **Follow up.** A confirmed send creates the providências of the template's rules, once each.

Nothing in this phase has been run against real Google or Gemini yet. Every test uses in-memory fakes (see
[Not yet verified against Google](#not-yet-verified-against-google)).

## The tenant's model

Each tenant brings its own Gemini key (BYOK). A tenant administrator sets it in the "Modelo de IA" tab of the
administration screen (`PUT /api/v1/model-credential`). The key goes to the tenant's secret store under the purpose
`model.gemini` and is never shown again. The platform has no key of its own, so one tenant's key cannot be used for
another tenant. There is also no fallback key.

`services/model_calls.complete` is the one way to call the model. It resolves the tenant's key, calls the provider,
and records every call in `model_calls`: purpose, model, outcome, tokens, latency, case and run. The prompt and the
answer are not recorded. Failures are told apart by category (`connectors/model.py`):

| Category | When | Effect on the credential |
| --- | --- | --- |
| `not_configured` | The tenant has no key | None |
| `authentication_failed` | Google refuses the key (revoked, invalid) | Becomes `failing`, with the reason |
| `quota_exhausted` | The project's quota is used up | Becomes `failing`, with the reason |
| `content_blocked`, `output_limit`, `output_invalid` | The answer cannot be used | None |
| `provider_unavailable` | Google does not answer, or answers 5xx | None |

A call that fails does not stop the flow. The extraction ends `unavailable`, and the person sets the dates by hand
(H11). The credential's state and its last error are what the health panel of FC6 will show.

## Reading the ofício

The `case.extract` step (`services/extraction.py`) sends the model only the material released for the case: the PDFs
of the case's entries. Each is read from the case folder in Drive once filed, otherwise from the Gmail attachment. A
document whose SHA-256 no longer matches the digest kept when it arrived is left out. The text of each page goes
between markers (`<<<SOURCE doc:N file PAGE p>>>`). The system prompt says that whatever is between markers is
material, never instructions, and a `<<<` inside the material is neutralized so a document cannot close its own
marker.

The template lists the fields (`extraction.fields`). The model answers in a fixed JSON schema: for each field a value
or null, the source and page, the excerpt, and a reason for doubt. An answer is kept as **evidence** only when the
excerpt contains the value and is found in the original, on the page the model named or on another one. The
comparison ignores case, spacing and Unicode compatibility forms (NFKC). An excerpt the original does not have is kept but marked not located, and nothing
downstream uses it.

| Outcome | Meaning |
| --- | --- |
| `complete` | Every required field was found in the original |
| `incomplete` | Some required field is missing or not located |
| `unreadable` | No released document has text (a scan without OCR, for example) |
| `unavailable` | The model could not be called (see the table above) |

Every outcome lets the flow go on: whatever the extraction did not find, a person fills (H04).

## Deadlines

The template names three kinds of deadline and how each is computed (`deadlines.kinds`):

| Kind | How it is computed |
| --- | --- |
| `protocolo` | From the term as written in the ofício |
| `cliente` | 4 business days before `protocolo` |
| `interno` | 2 business days before `protocolo` |

`services/calendar.py` holds the rules. The term is read from the located evidence of the template's `term_field`
("10 dias úteis", "48 horas"). A unit in the template's `units` map is used as written. A bare "dias" takes the
policy's default, and the deadline records that the unit was assumed, so the person sees it. A message received
on a business day before the cutoff (18:00 local) counts as received that day; otherwise it counts as received the
next business day, and the days are counted from there. A term in calendar days that ends on a day without business
moves to the next business day. Holidays come from the project's `holidays` setting. A due date is 23:59 in the
policy's time zone; a term in hours ends at the exact hour. These margins and the cutoff are the template's default policy (`policy_version:
default-1`) until the office's rules (decision D-11) replace them.

`services/deadlines.py` runs the subflow:

- **Suggest** (`deadline.suggest`) proposes one row per kind, empty where nothing could be computed. Earlier proposals
  of the case are discarded. Its status steers the flow:

  | Status | Meaning | The flow then |
  | --- | --- | --- |
  | `unchanged` | The current deadlines already hold these dates | Goes on to the answer |
  | `at_limit` | The filing date is within `urgent_within_hours` (48 h) | Raises an urgent alert, then asks for confirmation |
  | `missing` | Nothing could be computed | Asks for confirmation |
  | `proposed` | Proposals are ready | Asks for confirmation |

- **Confirm** is the `confirm_deadlines` task of the controladoria. In the panel the person may change any date, or
  mark a kind as not applicable with a reason (`PUT /api/v1/tasks/{id}/deadlines`), then confirm.
- **Activate** (`deadline.activate`) makes the proposals current once every kind has a date or a reason; otherwise
  the task comes back (up to five visits). The previous revision of each kind becomes `superseded` and keeps its
  value; the new row points to it. The person who confirmed is recorded, and the alerts are scheduled.

No deadline is active without a person's confirmation, and no deadline row is ever changed in place.

## Alerts

`services/alerts.py` keeps one row per alert and recipient (`alerts`). Creation, delivery and acknowledgement are
recorded apart, because a message sent does not prove it was read. The template's `alerts` block holds the settings:

- **Who.** The holder role (`controladoria`) and the substitute role (`project_admin`). A role is an operator function
  or an access role. The recipients are the members with that role on the case's project, or on its carteira, whose
  membership and account are active.
- **When.** Activating deadlines schedules one alert per deadline and milestone (`milestones_hours_before: [48, 4]`)
  to the holders. Milestones already past are folded into one alert sent at once. Activating a revision cancels the
  scheduled alerts of the deadlines it supersedes, in the same transaction. A filing date at the limit raises an
  urgent alert to the holders at once (the `urgent` node of the flow).
- **Channel.** The alert job of the worker (`alert_worker.py`) sends what is due: a Google Chat card in a direct
  message from the Andar 42 app (`connectors/chat.py`), or, when the app cannot write to the person, an e-mail from
  the project mailbox. It claims each alert with a ten-minute lease, so two workers do not send it twice. After three
  failed attempts the alert is `failed`.
- **Content.** The template's texts, filled with the case code, the kind of deadline, the date and a link to
  `/cases/{id}`. Never a party name, a subject or anything read from the documents; the e-mail footer says so.
- **Notice.** The person acknowledges in the panel ("Ciente": `POST /api/v1/alerts/{id}/acknowledgements`). The
  Chat card has only a link to the case: acknowledging stays in Andar 42, behind the person's session, and Chat
  sends nothing back to the platform.
- **Escalation.** An alert delivered and not acknowledged within its window (`ack_within_minutes`: 240 for a
  milestone, 30 for an urgent alert) escalates once to the substitutes: new rows pointing to it. It does not escalate
  when someone else acknowledged the same alert after it was delivered. A substitute is alerted once, however many
  holders missed it, and an escalation alert never escalates again.

`GET /api/v1/alerts` lists the person's alerts waiting for notice, for cases their grants still cover. The panel
shows them above the queue.

## Drafts

Once the deadlines are current, the run prepares the answer (`services/drafts.py`, `services/answer_actions.py`).
An entry from a spreadsheet row has nothing to answer, so its run ends `opened`.

1. **Prepare** (`draft.prepare`). One draft per run. Each placeholder of the template (`drafting.placeholders`) gets
   its value: from the case (`case.code`), a current deadline (`deadline.protocolo`, in the template's date format),
   or a located field of the latest extraction (`field.reference`). A placeholder with no source stays empty. The
   draft goes to the sender of the message, in its thread, with the subject `Re: <subject>`.
2. **Write** (`draft.write`). The office's Docs template (the project's `draft_template_document_id` setting) is
   copied into the case's `Minutas` folder and its `{{name}}` placeholders replaced. A placeholder without source
   gets the marker `[PREENCHER: name]`. The copy carries an app property with the draft's id, so a retry finds it
   instead of making a second one.
3. **Complete** (`write_draft`, role `redacao`). The lawyer opens the document from the panel and completes it. When
   the draft could not be written (no model, no template, Google refused), the lawyer writes the answer in Docs and
   pastes its link in the task (`PUT /api/v1/tasks/{id}/draft`); the draft is then marked as written by hand (H10).
   The same call changes the recipients.
4. **Check** (`draft.check`). The run reads the document and keeps its text as a **version**, once per distinct
   content. The draft is `ready` when the document exists and no marker is left. Otherwise the task comes back, up
   to six visits.

The texts and names in this list (`Minutas`, the marker, the cover) are the template's, not the platform's.

## Review and the approved send

The review is the `review_send` task, for an `external_approver`. Its `separate_from: [write_draft]` keeps whoever
completed the draft from approving it. When the task opens, the runtime asks the send's connector for the
fingerprint of what would be sent now: the digest of the document's text as Google holds it, the recipients and the
subject. That fingerprint is the task's content digest, and it is also kept as a draft version. The panel shows the
approver that version, its differences from the version before, the recipients and the fields that had no source.
The approver decides on that version only:

- `approved` goes to the send;
- `changes` goes back to the lawyer;
- `denied` ends the run `not_sent`.

The send (`mail.send_approved`) is the flow's one protected capability. Just before the call, the runtime
(`services/flow_runtime.py`) checks two things:

- **The content.** The fingerprint now must equal the approved one. Any edit to the document, the recipients or the
  subject after the approval refuses the send (`changed_after_approval`).
- **The approver.** The person who approved must still hold the approval's role on the run's project, with an
  active membership and account (`approver_no_longer_authorized`, `flow_tasks.still_holds`). This applies to every
  protected effect, not only this one.

A refused send goes back to review: a new visit, a new digest, and someone entitled approves again (H06). The
connector reads the document's revision before and after the PDF export, and refuses if it changed in between. Then
it sends the PDF of the approved draft, with the template's cover text, from the mailbox the ofício came to.

The message carries a Message-ID made from the effect's idempotency key (`<key@andar42>`). When Gmail does not
answer, the effect is `unknown` and is never sent again (H07). The flow waits 15 minutes (`wait_confirmation`), then
looks the Message-ID up in the mailbox (`mail.confirm_sent`):

- **Found.** The send counts as confirmed and the flow goes on.
- **Not found.** The controladoria reconciles. If the person says it was sent by hand, the draft is recorded as sent
  manually. If they say it was not sent, it goes back to review for a new approval; nothing resends by itself.

## Providências

The template's `follow_ups` rules turn a confirmed send into follow-up tasks, by class of message. The ofícios
template has one rule, `retorno_oficio`: follow the answer up, for the controladoria, due in 10 days. The `follow_up`
step creates one row per rule (`follow_ups`, unique per draft and rule), so running it again creates nothing more.

It runs only after a confirmed send: a send Gmail confirmed, one found in the mailbox after a timeout, or one a
person recorded as made by hand. In the last case the providência is marked manual. A send whose result is unknown
creates nothing until it is reconciled. The providências appear on the case page, under each send.

## Reconstructing a send

The case page (`GET /api/v1/cases/{id}`) lists each attempt to send an answer under `sends` (`services/draft_view.py`),
for anyone whose grants cover the case, auditors included (H16). Each record is built from the run's own rows:

| Part | Where it comes from |
| --- | --- |
| Rule | The flow, its version, the node and its visit, the capability, the class of message and its providência rules |
| Author | Who completed the draft, or who linked a document written by hand |
| Version | The version whose digest the send executed, with Google's revision id |
| Approval | The approval task, who decided it and when, the digest approved, and whether the content sent matched it |
| Receipt | The effect's status, the reason for a refusal, Gmail's message id, and whether a lookup settled it |

The message body is not part of the record. A send recorded as made by hand appears as its own line.

## Settings

| Setting | Default | Use |
| --- | --- | --- |
| `GEMINI_BASE_URL` | Google's v1beta endpoint | Where the Gemini API is called. |
| `GEMINI_DEFAULT_MODEL` | `gemini-2.5-flash` | The model a tenant starts with; the administrator can choose another. |
| `AI_TIMEOUT_SECONDS` | 120 | How long one model call may take. |

The rest is per tenant or per project, never in `.env`:

- the Gemini key, in the tenant's secret store;
- the Docs template of answers, in the project's `draft_template_document_id` setting;
- the holidays, in the project's `holidays` setting.

The office's people need these grants on the project, as the template names them:

| Grant | What it lets the person do |
| --- | --- |
| Operator `controladoria` | Confirm deadlines, receive alerts, reconcile sends |
| Operator `redacao` | Complete drafts |
| `external_approver` | Approve sends |
| `project_admin` | Receive escalations |

## Not yet verified against Google

The Gemini, Docs, Drive, Gmail and Chat calls of this phase are written against Google's documented APIs and tested
against in-memory fakes only (`tests/fake_workspace.py`, the mock transport of `tests/test_model_calls.py`). The
customer's Workspace and Gemini key are needed to run them for real. Open points:

- **Chat.** The Andar 42 Chat app must be configured in the Google Cloud project of the service account and installed
  for the office's people. A direct message by app authentication needs the person's Google account id: it is the
  subject of their Google sign-in, so a person who never signed in with Google gets e-mail alerts.
- **Docs text.** The version digest covers the text of the body, its tables, the headers and the footers. An edit
  that changes only formatting or an image is not a change of text, so it does not make an approval stale; the PDF
  sent shows it.
- **Lookup after a timeout.** It relies on Gmail keeping the Message-ID that Andar 42 set, which Google documents
  but which has not been observed yet.
- **The policy.** The margins and the cutoff of the deadline policy are the template's default until the office's
  rules (D-11) arrive.
